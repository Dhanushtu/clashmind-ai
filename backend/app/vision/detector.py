"""Modular Scout Agent computer vision detector abstraction and OpenCV preprocessing."""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import cv2
import numpy as np

from app.core.config import Settings, get_settings
from app.domain.coc_mechanics import SUPPORTED_BUILDING_CLASSES


@dataclass(frozen=True)
class DetectorCapabilities:
    detector_mode: str
    automatic_model_available: bool
    model_name: str
    model_source: str
    model_license: str
    supported_classes: list[str]
    limitations: list[str]


@dataclass(frozen=True)
class RawDetectionCandidate:
    building_class: str
    label: str
    bbox_x: float
    bbox_y: float
    bbox_w: float
    bbox_h: float
    center_x: float
    center_y: float
    confidence: float
    detection_source: str
    verification_status: str
    observation_status: str = "UNCERTAIN"
    estimated_level: int | None = None
    threat_category: str | None = None
    notes: str | None = None


def compute_iou(a: RawDetectionCandidate, b: RawDetectionCandidate) -> float:
    """Compute Intersection-over-Union (IoU) on normalized [0, 1] bounding boxes."""
    ax1, ay1, ax2, ay2 = a.bbox_x, a.bbox_y, a.bbox_x + a.bbox_w, a.bbox_y + a.bbox_h
    bx1, by1, bx2, by2 = b.bbox_x, b.bbox_y, b.bbox_x + b.bbox_w, b.bbox_y + b.bbox_h

    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    if inter <= 0.0:
        return 0.0
    union = (a.bbox_w * a.bbox_h) + (b.bbox_w * b.bbox_h) - inter
    return inter / union if union > 0.0 else 0.0


def suppress_duplicate_detections(
    candidates: Sequence[RawDetectionCandidate],
    *,
    iou_threshold: float = 0.45,
    center_distance_threshold: float = 0.035,
) -> list[RawDetectionCandidate]:
    """Non-maximum & center-proximity suppression to consolidate duplicate detections."""
    ordered = sorted(candidates, key=lambda c: c.confidence, reverse=True)
    kept: list[RawDetectionCandidate] = []
    for cand in ordered:
        duplicate = False
        for existing in kept:
            if compute_iou(cand, existing) >= iou_threshold:
                duplicate = True
                break
            dist = float(
                np.hypot(cand.center_x - existing.center_x, cand.center_y - existing.center_y)
            )
            same_or_unclassified = (
                cand.building_class == existing.building_class
                or cand.building_class == "unclassified_structure"
                or existing.building_class == "unclassified_structure"
            )
            if same_or_unclassified and dist <= center_distance_threshold:
                duplicate = True
                break
        if not duplicate:
            kept.append(cand)
    return kept


class BaseBuildingDetector(ABC):
    """Replaceable interface for trained Clash of Clans detectors or honest OpenCV proposals."""

    @abstractmethod
    def get_capabilities(self) -> DetectorCapabilities:
        """Describe honest model provenance, license, and supported classes."""

    @abstractmethod
    def detect(
        self,
        bgr_image: np.ndarray,
        *,
        include_unclassified_proposals: bool = True,
        max_proposals: int = 16,
    ) -> list[RawDetectionCandidate]:
        """Run preprocessing + detection/proposal extraction returning normalized coordinates."""


class HonestOpenCVScoutDetector(BaseBuildingDetector):
    """Honest non-hallucinating OpenCV structural proposal detector when no trained CoC weights exist.

    External CoC models audited during engineering:
    - keremberke/yolov5s-clash-of-clans: 16 TH13-era classes via YOLOv5 PyTorch/AGPL-3.0 wrapper;
      not bundled and missing TH14-17 structures, Archer Towers, Teslas, Walls, and Storages.
    - nihatxp/clash-of-clans-vision: restrictive custom license with full weights gated commercially.
    Therefore no external weights are fabricated or packaged. OpenCV extracts unlabeled salient
    structural ROI proposals explicitly marked `unclassified_structure` / `needs_classification`
    so the user confirms and labels buildings honestly on Screen 2.
    """

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    def get_capabilities(self) -> DetectorCapabilities:
        return DetectorCapabilities(
            detector_mode="human_assisted_cv_pipeline",
            automatic_model_available=False,
            model_name="None (Honest OpenCV ROI Proposer + Human Verification)",
            model_source=(
                "Built-in OpenCV structural preprocessing; audited external CoC models "
                "(keremberke/yolov5s-clash-of-clans, nihatxp/clash-of-clans-vision) not bundled."
            ),
            model_license="Project-native OpenCV pipeline (Apache-2.0/3-Clause BSD OpenCV)",
            supported_classes=list(SUPPORTED_BUILDING_CLASSES),
            limitations=[
                "No validated Clash of Clans multi-TH object classifier weights are bundled in this workspace.",
                "Automatic proposals represent structural regions of interest (`unclassified_structure`) rather than guaranteed building classes.",
                "Hidden traps (Giant Bombs, Seeking Air Mines, Tornado Trap, Spring Traps) cannot be seen in standard pre-attack screenshots.",
                "Users must verify/label key defenses on Screen 2 before generating a grounded Threat Map.",
            ],
        )

    def detect(
        self,
        bgr_image: np.ndarray,
        *,
        include_unclassified_proposals: bool = True,
        max_proposals: int = 16,
    ) -> list[RawDetectionCandidate]:
        if not include_unclassified_proposals or bgr_image is None or bgr_image.size == 0:
            return []

        h, w = int(bgr_image.shape[0]), int(bgr_image.shape[1])
        max_dim = self._settings.inference_max_dimension
        if max(h, w) > max_dim:
            scale = float(max_dim) / float(max(h, w))
            proc = cv2.resize(
                bgr_image,
                (max(1, int(round(w * scale))), max(1, int(round(h * scale)))),
                interpolation=cv2.INTER_AREA,
            )
        else:
            proc = bgr_image

        ph, pw = int(proc.shape[0]), int(proc.shape[1])
        img_area = float(ph * pw)

        # Isolate structural buildings from grass/scenery background without merging adjacent walls
        # across the entire base (avoiding giant single-contour collapse).
        hsv = cv2.cvtColor(proc, cv2.COLOR_BGR2HSV)
        lab = cv2.cvtColor(proc, cv2.COLOR_BGR2LAB)
        l_chan, a_chan, b_chan = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        norm_l = clahe.apply(l_chan)

        # Green grass terrain mask (OpenCV H ~ 28..88, moderate/high S); exclude uniform grass carpet.
        hue = hsv[:, :, 0]
        sat = hsv[:, :, 1]
        val = hsv[:, :, 2]
        grass_mask = (hue >= 26) & (hue <= 86) & (sat >= 42) & (val >= 55) & (val <= 220)

        # Local structural texture energy via Sobel gradient magnitude.
        blurred = cv2.GaussianBlur(norm_l, (3, 3), 0)
        gx = cv2.Sobel(blurred, cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(blurred, cv2.CV_32F, 0, 1, ksize=3)
        grad_mag = cv2.magnitude(gx, gy)
        grad_u8 = np.clip(grad_mag / max(1.0, float(grad_mag.max())) * 255.0, 0, 255).astype(np.uint8)
        edges = cv2.Canny(blurred, 65, 160)

        # Combine non-grass structures (roofs, gold/elixir/ice/lava stone) with local high-energy cores,
        # then morphologically OPEN to sever thin connecting walls so individual structures separate cleanly.
        non_grass = (~grass_mask).astype(np.uint8) * 255
        high_chroma_or_bright = ((sat >= 80) | (val >= 195) | (val <= 45) | (a_chan > 136) | (b_chan > 142)).astype(np.uint8) * 255
        struct_fg = cv2.bitwise_and(non_grass, cv2.bitwise_or(high_chroma_or_bright, (grad_u8 > 55).astype(np.uint8) * 255))

        open_k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        separated = cv2.morphologyEx(struct_fg, cv2.MORPH_OPEN, open_k, iterations=1)
        close_k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        separated = cv2.morphologyEx(separated, cv2.MORPH_CLOSE, close_k, iterations=1)

        contours, _ = cv2.findContours(separated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        raw_candidates: list[RawDetectionCandidate] = []
        min_area = img_area * 0.00055
        max_area = img_area * 0.035

        def _extract_from_contour_list(contour_seq: Sequence[np.ndarray]) -> None:
            for contour in contour_seq:
                x, y, bw, bh = cv2.boundingRect(contour)
                box_area = float(bw * bh)
                if box_area < min_area:
                    continue
                if box_area > max_area:
                    # Break oversized connected clusters using distance transform local peaks instead of discarding them!
                    roi_mask = separated[y : y + bh, x : x + bw]
                    dist = cv2.distanceTransform(roi_mask, cv2.DIST_L2, 3)
                    peak_thresh = max(4.0, float(dist.max()) * 0.42)
                    peaks = (dist >= peak_thresh).astype(np.uint8) * 255
                    sub_contours, _ = cv2.findContours(peaks, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                    for sc in sub_contours:
                        sx, sy, sbw, sbh = cv2.boundingRect(sc)
                        pad_w = max(sbw * 2, int(pw * 0.042))
                        pad_h = max(sbh * 2, int(ph * 0.055))
                        fx = max(0, x + sx + sbw // 2 - pad_w // 2)
                        fy = max(0, y + sy + sbh // 2 - pad_h // 2)
                        fbw = min(pw - fx, pad_w)
                        fbh = min(ph - fy, pad_h)
                        _record_box(fx, fy, fbw, fbh)
                    continue
                _record_box(x, y, bw, bh)

        def _record_box(x: int, y: int, bw: int, bh: int) -> None:
            box_area = float(bw * bh)
            if box_area < min_area or box_area > max_area:
                return
            aspect = float(bw) / max(1.0, float(bh))
            if aspect < 0.38 or aspect > 2.6:
                return

            cx = (x + bw / 2.0) / float(pw)
            cy = (y + bh / 2.0) / float(ph)
            # Exclude typical CoC UI HUD corners (top-left XP bar, Return Home bottom-left, chat tab left).
            if cx < 0.14 or cx > 0.90 or cy < 0.05 or cy > 0.88:
                return
            if cx < 0.24 and (cy < 0.24 or cy > 0.72):
                return

            roi_edge_density = float(np.count_nonzero(edges[y : y + bh, x : x + bw])) / max(1.0, box_area)
            # Cap structural saliency score honestly at 0.55 because no building class classifier ran.
            heuristic_conf = round(min(0.55, max(0.22, 0.24 + roi_edge_density * 0.75)), 3)
            norm_x = round(max(0.0, min(0.99, float(x) / float(pw))), 4)
            norm_y = round(max(0.0, min(0.99, float(y) / float(ph))), 4)
            norm_w = round(max(0.015, min(1.0 - norm_x, float(bw) / float(pw))), 4)
            norm_h = round(max(0.015, min(1.0 - norm_y, float(bh) / float(ph))), 4)

            raw_candidates.append(
                RawDetectionCandidate(
                    building_class="unclassified_structure",
                    label="Unclassified Salient ROI",
                    bbox_x=norm_x,
                    bbox_y=norm_y,
                    bbox_w=norm_w,
                    bbox_h=norm_h,
                    center_x=round(norm_x + norm_w / 2.0, 4),
                    center_y=round(norm_y + norm_h / 2.0, 4),
                    confidence=heuristic_conf,
                    detection_source="opencv_roi_proposal",
                    verification_status="needs_classification",
                    observation_status="UNCERTAIN",
                    estimated_level=None,
                    threat_category="unclassified",
                    notes=(
                        "OpenCV HSV/gradient salient structure proposal only; assign building class on Scout Intelligence."
                    ),
                )
            )

        _extract_from_contour_list(contours)
        deduped = suppress_duplicate_detections(raw_candidates)
        return deduped[:max_proposals]


def build_building_detector(settings: Settings | None = None) -> BaseBuildingDetector:
    """Instantiate configured trained CoC detector when validated weights exist, else honest OpenCV proposer."""
    cfg = settings or get_settings()
    model_path_str = (cfg.coc_detector_model_path or "").strip()
    if model_path_str:
        model_path = Path(model_path_str)
        if not model_path.is_absolute():
            backend_root = Path(__file__).resolve().parent.parent.parent
            candidate_path = backend_root / model_path
            if candidate_path.exists():
                model_path = candidate_path
        if model_path.suffix.lower() == ".pt" and model_path.exists():
            try:
                from app.vision.coc_yolov8_adapter import CocBaseRecognitionYoloAdapter

                adapter = CocBaseRecognitionYoloAdapter(model_path=model_path, settings=cfg)
                avail, _ = adapter.is_available()
                if avail:
                    return adapter
            except Exception:
                pass
        manifest_path = model_path.with_suffix(".classes.json")
        if model_path.exists() and manifest_path.exists():
            try:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                return ConfiguredOpenCVDnnDetector(
                    model_path=model_path,
                    class_names=list(manifest.get("classes", [])),
                    model_name=str(manifest.get("model_name", model_path.name)),
                    model_license=str(manifest.get("license", "custom")),
                    settings=cfg,
                )
            except Exception:
                pass
    return HonestOpenCVScoutDetector(settings=cfg)


class ConfiguredOpenCVDnnDetector(BaseBuildingDetector):
    """Optional ONNX/DNN CoC detector activated ONLY when explicit weights + manifest exist."""

    def __init__(
        self,
        *,
        model_path: Path,
        class_names: list[str],
        model_name: str,
        model_license: str,
        settings: Settings | None = None,
    ) -> None:
        self._model_path = model_path
        self._class_names = class_names
        self._model_name = model_name
        self._model_license = model_license
        self._settings = settings or get_settings()
        self._net = cv2.dnn.readNetFromONNX(str(model_path))

    def get_capabilities(self) -> DetectorCapabilities:
        return DetectorCapabilities(
            detector_mode="configured_onnx_dnn",
            automatic_model_available=True,
            model_name=self._model_name,
            model_source=str(self._model_path.name),
            model_license=self._model_license,
            supported_classes=self._class_names or list(SUPPORTED_BUILDING_CLASSES),
            limitations=[
                "Predictions still require user confirmation on Screen 2 before treating layout as verified.",
                "Hidden traps remain invisible in pre-battle screenshots.",
            ],
        )

    def detect(
        self,
        bgr_image: np.ndarray,
        *,
        include_unclassified_proposals: bool = True,
        max_proposals: int = 24,
    ) -> list[RawDetectionCandidate]:
        blob = cv2.dnn.blobFromImage(bgr_image, 1.0 / 255.0, (640, 640), swapRB=True, crop=False)
        self._net.setInput(blob)
        outputs = self._net.forward()
        preds = outputs[0] if outputs.ndim == 3 else outputs
        candidates: list[RawDetectionCandidate] = []
        for row in preds:
            if len(row) < 6:
                continue
            cx, cy, bw, bh = float(row[0]) / 640.0, float(row[1]) / 640.0, float(row[2]) / 640.0, float(row[3]) / 640.0
            obj_conf = float(row[4])
            if obj_conf < 0.3:
                continue
            cls_scores = row[5:]
            cls_idx = int(np.argmax(cls_scores)) if len(cls_scores) > 0 else -1
            score = obj_conf * (float(cls_scores[cls_idx]) if cls_idx >= 0 else 1.0)
            if score < 0.25:
                continue
            cls_name = (
                self._class_names[cls_idx]
                if 0 <= cls_idx < len(self._class_names)
                else "unclassified_structure"
            )
            bx = round(max(0.0, min(0.99, cx - bw / 2.0)), 4)
            by = round(max(0.0, min(0.99, cy - bh / 2.0)), 4)
            nbw = round(max(0.01, min(1.0 - bx, bw)), 4)
            nbh = round(max(0.01, min(1.0 - by, bh)), 4)
            candidates.append(
                RawDetectionCandidate(
                    building_class=cls_name,
                    label=cls_name.replace("_", " ").title(),
                    bbox_x=bx,
                    bbox_y=by,
                    bbox_w=nbw,
                    bbox_h=nbh,
                    center_x=round(bx + nbw / 2.0, 4),
                    center_y=round(by + nbh / 2.0, 4),
                    confidence=round(min(0.99, score), 3),
                    detection_source="onnx_coc_model",
                    verification_status="unverified",
                )
            )
        return suppress_duplicate_detections(candidates)[:max_proposals]
