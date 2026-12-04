"""Deploy-Zone Segmentation Adapter (nihatxp/clash-of-clans-vision boundary).

Explicit architectural boundary:
- Deploy-zone segmentation produces pixel/polygon masks (`no_deploy`, `deployable_gap`, HUD interface).
  It is NOT a building object detector.
- Official pretrained ONNX/PyTorch weights (`nihatxp/clash-of-clans-deploy-zone`) are purchase-gated
  (`coc-vision-licence`, HTTP 401 unauthorized without commercial purchase).
- Therefore, ONNX deploy-zone segmentation activates ONLY when the user configures a legitimately
  acquired `.onnx` file via `COC_DEPLOY_ZONE_MODEL_PATH`.
- Without licensed `.onnx` weights, this adapter:
  1. Reports honest `BLOCKED_BY_LICENCE_PURCHASE_REQUIRED` status for the ONNX model.
  2. Supports inspecting ground-truth COCO `deploy_zone/*` polygons from permitted datasets.
  3. Provides a deterministic, clearly labeled **provisional no-deploy hull estimate** derived strictly
     from confirmed Screen 2 building footprints (1-tile CoC spawn buffer) to validate Attack Blueprints
     without claiming pixel-level segmentation.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence

import cv2
import numpy as np

from app.core.config import Settings, get_settings
from app.domain.coc_mechanics import DEFAULT_VILLAGE_PLAYFIELD_TILES


class DeployZoneSegmentationAdapter:
    """Modular ONNX deploy-zone segmentation adapter + honest provisional fallback."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._session: Any = None
        self._input_name: str | None = None

    def get_status(self) -> dict[str, Any]:
        model_path_str = (self._settings.coc_deploy_zone_model_path or "").strip()
        model_path = Path(model_path_str) if model_path_str else None
        onnx_ready = False
        ort_note = "onnxruntime installed"
        try:
            import onnxruntime  # noqa: F401
        except Exception as exc:
            ort_note = f"onnxruntime unavailable: {exc}"

        if model_path and model_path.exists():
            onnx_ready = True
            return {
                "model_available": True,
                "mode": "onnx_deploy_zone_segmentation",
                "model_path": str(model_path.name),
                "license_status": "USER_SUPPLIED_LICENSED_WEIGHTS",
                "runtime_note": ort_note,
                "distinction_note": "Semantic pixel segmentation (no_deploy / deployable_gap); separate from building detection.",
            }

        return {
            "model_available": False,
            "mode": "provisional_confirmed_footprint_estimate",
            "model_path": None,
            "license_status": "BLOCKED_BY_LICENCE_PURCHASE_REQUIRED",
            "runtime_note": ort_note,
            "distinction_note": (
                "Official nihatxp/clash-of-clans-deploy-zone weights require commercial purchase (HTTP 401 gated); "
                "Hugging Face Space weights are encrypted (model.enc). Falling back to deterministic provisional "
                "1-tile no-deploy buffer from user-confirmed buildings."
            ),
        }

    def _ensure_onnx(self) -> tuple[Any, str]:
        if self._session is not None and self._input_name is not None:
            return self._session, self._input_name
        model_path = Path((self._settings.coc_deploy_zone_model_path or "").strip())
        if not model_path.exists():
            raise FileNotFoundError(
                "No licensed deploy-zone ONNX weights configured at COC_DEPLOY_ZONE_MODEL_PATH."
            )
        import onnxruntime as ort

        self._session = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
        self._input_name = self._session.get_inputs()[0].name
        return self._session, self._input_name

    def analyze_image_onnx(self, bgr_image: np.ndarray) -> dict[str, Any]:
        """Run CPU ONNX deploy-zone segmentation when licensed `.onnx` model is configured."""
        sess, input_name = self._ensure_onnx()
        in_meta = sess.get_inputs()[0]
        shape = in_meta.shape
        target_h = int(shape[2]) if len(shape) == 4 and isinstance(shape[2], int) else 640
        target_w = int(shape[3]) if len(shape) == 4 and isinstance(shape[3], int) else 640

        rgb = cv2.cvtColor(bgr_image, cv2.COLOR_BGR2RGB)
        resized = cv2.resize(rgb, (target_w, target_h), interpolation=cv2.INTER_AREA)
        tensor = np.transpose(resized.astype(np.float32) / 255.0, (2, 0, 1))[None, ...]
        outputs = sess.run(None, {input_name: tensor})
        mask_raw = outputs[0]
        if mask_raw.ndim == 4:
            if mask_raw.shape[1] == 1:
                no_deploy_mask = (mask_raw[0, 0] > 0.5).astype(np.uint8)
            else:
                # Multi-class argmax (class 1 assumed no_deploy or max > background 0)
                no_deploy_mask = (np.argmax(mask_raw[0], axis=0) > 0).astype(np.uint8)
        else:
            no_deploy_mask = (np.squeeze(mask_raw) > 0.5).astype(np.uint8)

        contours, _ = cv2.findContours(no_deploy_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        polygons: list[list[list[float]]] = []
        for cnt in sorted(contours, key=cv2.contourArea, reverse=True)[:8]:
            if cv2.contourArea(cnt) < 25:
                continue
            step = max(1, len(cnt) // 40)
            pts = [[round(float(p[0][0]) / target_w, 4), round(float(p[0][1]) / target_h, 4)] for p in cnt[::step]]
            if len(pts) >= 3:
                polygons.append(pts)

        no_deploy_pct = round(float(no_deploy_mask.mean()) * 100.0, 2)
        return {
            "mode": "onnx_deploy_zone_segmentation",
            "provenance_tag": "DERIVED_RESULT",
            "no_deploy_coverage_pct": no_deploy_pct,
            "deployable_coverage_pct": round(100.0 - no_deploy_pct, 2),
            "no_deploy_polygons": polygons,
            "warnings": [],
        }

    @staticmethod
    def estimate_from_confirmed_buildings(
        detections: Sequence[dict[str, Any]],
        *,
        marker_points: Sequence[tuple[float, float]] = (),
    ) -> dict[str, Any]:
        """Compute deterministic provisional 1-tile no-deploy buffer from confirmed buildings."""
        usable = [
            d
            for d in detections
            if str(d.get("building_class", "")).lower() != "unclassified_structure"
        ]
        if not usable:
            return {
                "mode": "provisional_confirmed_footprint_estimate",
                "provenance_tag": "MISSING_INFORMATION",
                "no_deploy_polygons": [],
                "deployable_markers_check": [],
                "warnings": [
                    "No confirmed buildings available; cannot estimate no-deploy perimeter until Screen 2 detections are labeled."
                ],
            }

        pad_norm = 1.0 / DEFAULT_VILLAGE_PLAYFIELD_TILES
        rects: list[tuple[float, float, float, float]] = []
        grid = np.zeros((100, 100), dtype=np.uint8)
        for d in usable:
            bx = float(d.get("bbox_x", 0.0))
            by = float(d.get("bbox_y", 0.0))
            bw = float(d.get("bbox_w", 0.04))
            bh = float(d.get("bbox_h", 0.04))
            x1 = max(0.0, bx - pad_norm)
            y1 = max(0.0, by - pad_norm)
            x2 = min(1.0, bx + bw + pad_norm)
            y2 = min(1.0, by + bh + pad_norm)
            rects.append((x1, y1, x2, y2))
            gx1, gy1 = max(0, int(x1 * 100)), max(0, int(y1 * 100))
            gx2, gy2 = min(100, max(gx1 + 1, int(x2 * 100))), min(100, max(gy1 + 1, int(y2 * 100)))
            grid[gy1:gy2, gx1:gx2] = 1

        # Bridge tiny 1-cell gaps between adjacent 3x3 structures to trace outer village red-line estimate
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        closed = cv2.morphologyEx(grid, cv2.MORPH_CLOSE, kernel)
        contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        polygons: list[list[list[float]]] = []
        for cnt in contours:
            pts = [[round(float(p[0][0]) / 100.0, 4), round(float(p[0][1]) / 100.0, 4)] for p in cnt]
            if len(pts) >= 3:
                polygons.append(pts)

        marker_checks: list[dict[str, Any]] = []
        for mx, my in marker_points:
            inside_red = any(x1 <= mx <= x2 and y1 <= my <= y2 for x1, y1, x2, y2 in rects)
            marker_checks.append(
                {
                    "x": round(float(mx), 4),
                    "y": round(float(my), 4),
                    "deployable": not inside_red,
                    "status": "NO_DEPLOY_COLLISION" if inside_red else "DEPLOYABLE_PERIMETER_OK",
                }
            )

        no_deploy_pct = round(float(closed.mean()) * 100.0, 2)
        return {
            "mode": "provisional_confirmed_footprint_estimate",
            "provenance_tag": "HYPOTHETICAL_SCENARIO",
            "no_deploy_coverage_pct": no_deploy_pct,
            "deployable_coverage_pct": round(100.0 - no_deploy_pct, 2),
            "no_deploy_polygons": polygons,
            "deployable_markers_check": marker_checks,
            "warnings": [
                "Provisional 1-tile no-deploy perimeter estimated from confirmed buildings (licensed ONNX deploy-zone model not configured)."
            ],
        }
