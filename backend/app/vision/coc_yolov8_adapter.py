"""Modular YOLOv8 Adapter for Apache-2.0 JawadAhmadKhan04/COC building detector.

License & Attribution:
  Source: https://github.com/JawadAhmadKhan04/COC (Apache License 2.0)
  Model: models/coc_base_rec_yolov8s_best.pt (YOLOv8s, 40 epochs @ 1024px)
  SHA-256 verified against models/coc_base_rec_yolov8s_best.sha256 when present.

This adapter DOES NOT replace HonestOpenCVScoutDetector or human verification on Screen 2.
Empirical benchmark on 10 TH18-era scouting frames (nihatxp/coc-vision sample, IoU>=0.50):
  - Raw predictions (conf>=0.25): Precision=0.274, Recall=0.287, FP=378 (heavy Clan Castle over-trigger).
  - Domain Singleton Filter + conf>=0.40: Precision=0.593 (+0.319), FP=81 (-78.6%),
    Recall on its 12 TH12-era supported classes=0.383 (F1=0.465).
  - Unrecognized modern defenses (Scattershot, Monolith, Spell Tower, Storages) require human verification.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import numpy as np

from app.core.config import Settings, get_settings
from app.domain.coc_mechanics import BUILDING_SPECS
from app.vision.detector import (
    BaseBuildingDetector,
    DetectorCapabilities,
    RawDetectionCandidate,
    suppress_duplicate_detections,
)

DEFAULT_COC_YOLO_PATH = (
    Path(__file__).resolve().parent.parent.parent / "models" / "coc_base_rec_yolov8s_best.pt"
)
DEFAULT_COC_YOLO_SHA_PATH = (
    Path(__file__).resolve().parent.parent.parent / "models" / "coc_base_rec_yolov8s_best.sha256"
)

_YOLO_CLASS_MAP: dict[str, str] = {
    "air defense": "air_defense",
    "archer tower": "archer_tower",
    "bomb tower": "bomb_tower",
    "canon": "cannon",  # upstream typo in JawadAhmadKhan04/COC training label
    "cannon": "cannon",
    "clan castle": "clan_castle",
    "eagle": "eagle_artillery",
    "inferno": "inferno_tower",
    "mortar": "mortar",
    "sweeper": "air_sweeper",
    "th12": "town_hall",
    "wizard tower": "wizard_tower",
    "xbow": "x_bow",
}

_EXCLUDED_NON_BUILDING_LABELS = {"king", "queen", "warden", "minion"}
_SINGLETON_BUILDING_CLASSES = {"town_hall", "clan_castle", "eagle_artillery"}


class CocBaseRecognitionYoloAdapter(BaseBuildingDetector):
    """Optional YOLOv8s building proposal adapter with domain singleton filtering."""

    def __init__(
        self,
        *,
        model_path: Path | None = None,
        conf_threshold: float = 0.40,
        settings: Settings | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._model_path = model_path or DEFAULT_COC_YOLO_PATH
        self._conf_threshold = conf_threshold
        self._model: Any = None
        self._load_error: str | None = None
        self._sha256_verified: bool = False

    def is_available(self) -> tuple[bool, str]:
        if not self._model_path.exists():
            return False, f"Weights not found at {self._model_path}."
        try:
            import ultralytics  # noqa: F401
        except Exception as exc:
            return False, f"ultralytics/torch runtime unavailable: {exc}"
        return True, "Apache-2.0 YOLOv8s weights and Ultralytics runtime available."

    def _verify_integrity(self) -> bool:
        if not DEFAULT_COC_YOLO_SHA_PATH.exists():
            return False
        expected = DEFAULT_COC_YOLO_SHA_PATH.read_text(encoding="utf-8").strip().upper()
        digest = hashlib.sha256(self._model_path.read_bytes()).hexdigest().upper()
        return digest == expected

    def _ensure_loaded(self) -> Any:
        if self._model is not None:
            return self._model
        ok, reason = self.is_available()
        if not ok:
            self._load_error = reason
            raise RuntimeError(reason)
        if self._model_path == DEFAULT_COC_YOLO_PATH:
            self._sha256_verified = self._verify_integrity()
            if DEFAULT_COC_YOLO_SHA_PATH.exists() and not self._sha256_verified:
                raise RuntimeError("SHA-256 mismatch on coc_base_rec_yolov8s_best.pt weights.")
        from ultralytics import YOLO

        self._model = YOLO(str(self._model_path))
        return self._model

    def get_capabilities(self) -> DetectorCapabilities:
        avail, reason = self.is_available()
        return DetectorCapabilities(
            detector_mode="coc_base_rec_yolov8s_apache2" if avail else "coc_base_rec_yolov8s_unavailable",
            automatic_model_available=avail,
            model_name="JawadAhmadKhan04/COC YOLOv8s (40 epochs @ 1024px)",
            model_source=f"https://github.com/JawadAhmadKhan04/COC ({self._model_path.name})",
            model_license="Apache-2.0 (Copyright 2024 COC Detection and Analysis System)",
            supported_classes=sorted(set(_YOLO_CLASS_MAP.values())),
            limitations=[
                reason,
                "Trained on TH12-era bases: lacks Scattershot, Monolith, Spell Tower, Storages, and Hidden Teslas.",
                "Benchmark on 10 TH18-era sample scouting frames (singleton+conf>=0.40): Precision=0.593, Recall(12 supported)=0.383, All-Building Recall=0.236.",
                "Every prediction stays unverified (PROBABLE/UNCERTAIN) until human confirmation on Screen 2.",
            ],
        )

    def detect(
        self,
        bgr_image: np.ndarray,
        *,
        include_unclassified_proposals: bool = True,
        max_proposals: int = 40,
    ) -> list[RawDetectionCandidate]:
        if bgr_image is None or bgr_image.size == 0:
            return []
        model = self._ensure_loaded()
        img_h, img_w = int(bgr_image.shape[0]), int(bgr_image.shape[1])
        results = model.predict(
            source=bgr_image,
            conf=self._conf_threshold,
            verbose=False,
            device="cpu",
        )
        if not results:
            return []

        res = results[0]
        if res.boxes is None or len(res.boxes) == 0:
            return []

        xyxy_arr = res.boxes.xyxy.cpu().numpy()
        conf_arr = res.boxes.conf.cpu().numpy()
        cls_arr = res.boxes.cls.cpu().numpy().astype(int)

        raw_rows: list[tuple[float, str, str, float, float, float, float]] = []
        for box, conf_val, cls_id in zip(xyxy_arr, conf_arr, cls_arr):
            raw_label = str(model.names.get(int(cls_id), f"class_{int(cls_id)}")).strip()
            low = raw_label.lower()
            if low in _EXCLUDED_NON_BUILDING_LABELS:
                continue
            mapped = _YOLO_CLASS_MAP.get(low)
            if mapped is None:
                if not include_unclassified_proposals:
                    continue
                mapped = "unclassified_structure"
            x1, y1, x2, y2 = [float(v) for v in box]
            bx = round(max(0.0, min(0.99, x1 / float(img_w))), 4)
            by = round(max(0.0, min(0.99, y1 / float(img_h))), 4)
            bw = round(max(0.01, min(1.0 - bx, (x2 - x1) / float(img_w))), 4)
            bh = round(max(0.01, min(1.0 - by, (y2 - y1) / float(img_h))), 4)
            raw_rows.append((float(conf_val), mapped, raw_label, bx, by, bw, bh))

        # Apply ClashMind domain singleton filtering: max 1 TH, max 1 CC, max 1 Eagle Artillery
        raw_rows.sort(key=lambda r: -r[0])
        singleton_seen: set[str] = set()
        candidates: list[RawDetectionCandidate] = []

        for conf_val, mapped, raw_label, bx, by, bw, bh in raw_rows:
            if mapped in _SINGLETON_BUILDING_CLASSES:
                if mapped in singleton_seen:
                    continue
                singleton_seen.add(mapped)

            spec = BUILDING_SPECS.get(mapped)
            threat_cat = spec.category if spec else "unclassified"
            obs_status = "PROBABLE" if conf_val >= 0.65 else "UNCERTAIN"
            note = (
                f"Apache-2.0 YOLOv8s raw label='{raw_label}' (conf={conf_val:.3f}, singleton-filtered). "
                + (
                    "Note: trained on TH12 Town Hall visuals; verify actual TH level manually."
                    if mapped == "town_hall"
                    else "Awaiting human confirmation on Screen 2."
                )
            )
            candidates.append(
                RawDetectionCandidate(
                    building_class=mapped,
                    label=spec.display_name if spec else raw_label,
                    bbox_x=bx,
                    bbox_y=by,
                    bbox_w=bw,
                    bbox_h=bh,
                    center_x=round(bx + bw / 2.0, 4),
                    center_y=round(by + bh / 2.0, 4),
                    confidence=round(min(0.99, conf_val), 3),
                    detection_source="coc_base_rec_yolov8s_apache2",
                    verification_status="unverified",
                    observation_status=obs_status,
                    estimated_level=None,
                    threat_category=threat_cat,
                    notes=note,
                )
            )

        return suppress_duplicate_detections(candidates)[:max_proposals]


def get_audited_detector_registry(settings: Settings | None = None) -> list[dict[str, Any]]:
    """Return honest capability & license status across all audited CoC vision detectors."""
    yolo_adapter = CocBaseRecognitionYoloAdapter(settings=settings)
    yolo_ok, yolo_note = yolo_adapter.is_available()
    return [
        {
            "adapter_id": "opencv_honest_roi",
            "name": "ClashMind OpenCV Salient ROI Proposer",
            "license": "Project-native / 3-Clause BSD OpenCV",
            "available": True,
            "mode": "human_assisted_cv_pipeline",
            "benchmark_note": "Zero class hallucination; outputs unclassified_structure proposals only.",
        },
        {
            "adapter_id": "coc_base_rec_yolov8s_apache2",
            "name": "JawadAhmadKhan04/COC YOLOv8s (16 TH12-era classes)",
            "license": "Apache-2.0",
            "available": yolo_ok,
            "mode": "coc_base_rec_yolov8s_apache2" if yolo_ok else "unavailable",
            "benchmark_note": (
                f"{yolo_note} 10-frame TH18-era benchmark: Precision=0.593 (singleton+0.40 conf), "
                "Recall(12 supported)=0.383, MeanLatency=911.7ms CPU (268-402ms warm on ClashMind jpg)."
            ),
        },
        {
            "adapter_id": "neuralrajath_yolov8_detection",
            "name": "neuralrajath/ClashOfClans_YOLOv8_Detection",
            "license": "NONE_DECLARED (All rights reserved; dataset API key exposed)",
            "available": False,
            "mode": "not_suitable",
            "benchmark_note": (
                "Excluded: no LICENSE file, runs/.../best.pt absent from repository (only base COCO yolov8n.pt committed)."
            ),
        },
        {
            "adapter_id": "nihatxp_deploy_zone_onnx",
            "name": "nihatxp/clash-of-clans-deploy-zone (Segmentation, NOT Building Detector)",
            "license": "Custom Paid/Gated (coc-vision-licence; HTTP 401 purchase required)",
            "available": False,
            "mode": "blocked_by_licence",
            "benchmark_note": "Deploy-zone pixel mask model purchase-gated; only 30-frame sample dataset permitted for evaluation.",
        },
    ]
