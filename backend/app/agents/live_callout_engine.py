"""Live Raid Callout Engine emitting honest advisory stage callouts from observable frames."""

from __future__ import annotations

import time
import uuid
from typing import Any, Sequence

import cv2
import numpy as np

from app.models.visual_lab import BaseDetection, TacticalStrategy
from app.vision.storage import LocalVisualStorage, compute_dhash, dhash_hamming_distance


class LiveCalloutEngine:
    """Produces event-driven advisory raid callouts without fabricating battle state or troop HP."""

    def __init__(self, storage: LocalVisualStorage | None = None) -> None:
        self._storage = storage or LocalVisualStorage()

    def process_live_frame(
        self,
        *,
        raw_bytes: bytes,
        previous_dhash: str | None,
        stage_cursor: int,
        strategy: TacticalStrategy | None,
        detections: Sequence[BaseDetection],
        threat_map: dict[str, Any] | None,
    ) -> dict[str, Any]:
        started_ns = time.perf_counter_ns()
        bgr, width, height = self._storage.decode_image_bytes(raw_bytes)
        dhash = compute_dhash(bgr)
        hamming = dhash_hamming_distance(previous_dhash, dhash) if previous_dhash else 64
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        blur_warning = sharpness < 45.0
        scene_changed = previous_dhash is None or hamming >= 6

        confirmed_count = sum(
            1
            for d in detections
            if d.verification_status == "confirmed" and d.building_class != "unclassified_structure"
        )
        processing_ms = round((time.perf_counter_ns() - started_ns) / 1_000_000.0, 2)

        frame_metrics = {
            "width": width,
            "height": height,
            "dhash_hex": dhash,
            "dhash_hamming_vs_prev": hamming,
            "scene_changed": scene_changed,
            "laplacian_sharpness": round(sharpness, 2),
            "blur_warning": blur_warning,
            "processing_ms": processing_ms,
        }

        if blur_warning:
            return {
                "event_code": f"evt_{uuid.uuid4().hex[:10]}",
                "callout_text": (
                    "Live frame is blurry or low-detail; callout precision reduced. Human verification advised."
                ),
                "related_stage": "Uncertain Frame Quality",
                "evidence_source": "OpenCV frame sharpness telemetry (Laplacian < 45)",
                "confidence": 0.30,
                "processing_mode": "opencv_frame_telemetry_only",
                "is_uncertain": True,
                "next_stage_cursor": stage_cursor,
                "dhash": dhash,
                "frame_metrics": frame_metrics,
            }

        if strategy is None or confirmed_count < 2:
            return {
                "event_code": f"evt_{uuid.uuid4().hex[:10]}",
                "callout_text": (
                    "Frame received cleanly, but confirmed base layout or tactical plan is incomplete — live stage cues withheld."
                ),
                "related_stage": "Setup Required",
                "evidence_source": f"Confirmed buildings={confirmed_count}, active_strategy={'yes' if strategy else 'no'}",
                "confidence": 0.35,
                "processing_mode": "opencv_frame_telemetry_only",
                "is_uncertain": True,
                "next_stage_cursor": stage_cursor,
                "dhash": dhash,
                "frame_metrics": frame_metrics,
            }

        stages = list(strategy.deployment_stages_json or [])
        spells = list(strategy.spell_stages_json or [])
        overlap_count = len((threat_map or {}).get("overlapping_zones") or [])

        if not scene_changed:
            return {
                "event_code": f"evt_{uuid.uuid4().hex[:10]}",
                "callout_text": (
                    "Visible frame essentially unchanged from previous capture — awaiting observable attack transition. Advisory only."
                ),
                "related_stage": stages[min(stage_cursor, max(0, len(stages) - 1))].get("name", "Hold") if stages else "Hold",
                "evidence_source": f"dHash frame delta={hamming} (< 6 threshold)",
                "confidence": 0.68,
                "processing_mode": "opencv_dhash_stage_advisor",
                "is_uncertain": True,
                "next_stage_cursor": stage_cursor,
                "dhash": dhash,
                "frame_metrics": frame_metrics,
            }

        idx = stage_cursor % max(1, len(stages))
        cur_stage = stages[idx] if stages else {"name": "Execution", "action": "Follow verified entry vector."}
        stage_name = str(cur_stage.get("name", f"Stage {idx + 1}"))
        spell_hint = ""
        if idx < len(spells):
            sp = spells[idx]
            spell_hint = f" Prepare {sp.get('spell_name')} ({sp.get('timing_window')})."
        hazard_hint = (
            " Watch predicted high-risk overlap corridor ahead."
            if overlap_count > 0 and idx >= 1
            else ""
        )

        callout_text = (
            f"Scene transition detected (delta={hamming}): Advisory for {stage_name} — "
            f"{cur_stage.get('action', '')}{spell_hint}{hazard_hint}"
        ).strip()

        return {
            "event_code": f"evt_{uuid.uuid4().hex[:10]}",
            "callout_text": callout_text,
            "related_stage": stage_name,
            "evidence_source": (
                f"dHash visual transition ({hamming} bits) + {strategy.name}; no live troop-HP tracker active"
            ),
            "confidence": 0.72,
            "processing_mode": "opencv_dhash_stage_advisor",
            "is_uncertain": False,
            "next_stage_cursor": stage_cursor + 1,
            "dhash": dhash,
            "frame_metrics": frame_metrics,
        }
