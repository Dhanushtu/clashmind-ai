"""Scout Vision Agent: Multimodal Gemini Vision + ONNX adapter + OpenCV ROI pipeline & report builder."""

from __future__ import annotations

import math
from typing import Any, Sequence

import cv2
import numpy as np
from pydantic import BaseModel, Field

from app.agents.gemini_provider import GeminiStructuredProvider
from app.core.config import Settings, get_settings
from app.core.exceptions import LLMProviderError
from app.domain.coc_mechanics import BUILDING_SPECS, SUPPORTED_BUILDING_CLASSES
from app.models.visual_lab import BaseDetection
from app.vision.detector import (
    BaseBuildingDetector,
    HonestOpenCVScoutDetector,
    RawDetectionCandidate,
    suppress_duplicate_detections,
)

_CLASS_ALIASES: dict[str, str] = {
    "townhall": "town_hall",
    "town hall": "town_hall",
    "th": "town_hall",
    "clancastle": "clan_castle",
    "clan castle": "clan_castle",
    "cc": "clan_castle",
    "inferno": "inferno_tower",
    "inferno tower": "inferno_tower",
    "scatter": "scattershot",
    "eagle": "eagle_artillery",
    "eagle artillery": "eagle_artillery",
    "air defense": "air_defense",
    "air defence": "air_defense",
    "xbow": "x_bow",
    "x-bow": "x_bow",
    "wizard tower": "wizard_tower",
    "archer tower": "archer_tower",
    "spell tower": "spell_tower",
    "bomb tower": "bomb_tower",
    "hidden tesla": "hidden_tesla",
    "tesla": "hidden_tesla",
    "air sweeper": "air_sweeper",
    "sweeper": "air_sweeper",
    "builders hut": "builder_hut",
    "builder's hut": "builder_hut",
    "builder hut": "builder_hut",
    "walls": "wall",
    "gold storage": "storage",
    "elixir storage": "storage",
    "dark elixir storage": "storage",
}


def normalize_building_class(raw_cls: str) -> str:
    """Normalize model-returned building classes strictly against SUPPORTED_BUILDING_CLASSES."""
    cleaned = raw_cls.strip().lower().replace("-", " ")
    if cleaned in SUPPORTED_BUILDING_CLASSES:
        return cleaned
    underscored = cleaned.replace(" ", "_")
    if underscored in SUPPORTED_BUILDING_CLASSES:
        return underscored
    if cleaned in _CLASS_ALIASES:
        return _CLASS_ALIASES[cleaned]
    return "unclassified_structure"


class _GeminiVisionStructure(BaseModel):
    building_class: str = Field(max_length=64)
    label: str = Field(max_length=120)
    bbox_x: float = Field(ge=0.0, le=1.0)
    bbox_y: float = Field(ge=0.0, le=1.0)
    bbox_w: float = Field(gt=0.005, le=0.5)
    bbox_h: float = Field(gt=0.005, le=0.5)
    confidence: float = Field(ge=0.0, le=0.99)
    estimated_level: int | None = Field(default=None, ge=1, le=25)
    evidence_note: str = Field(default="", max_length=240)


class _GeminiVisionScoutPayload(BaseModel):
    town_hall_level_estimate: int | None = Field(default=None, ge=1, le=19)
    base_archetype_layout: str = Field(default="Unverified Layout", max_length=120)
    symmetry_assessment: str = Field(default="", max_length=400)
    wall_and_compartment_notes: str = Field(default="", max_length=500)
    central_structures: list[str] = Field(default_factory=list, max_length=12)
    exposed_structures: list[str] = Field(default_factory=list, max_length=12)
    possible_entry_directions: list[str] = Field(default_factory=list, max_length=6)
    funnel_opportunities: list[str] = Field(default_factory=list, max_length=6)
    uncertain_or_obscured_areas: list[str] = Field(default_factory=list, max_length=8)
    structures: list[_GeminiVisionStructure] = Field(default_factory=list, max_length=40)


class ScoutVisionAgent:
    """Runs layered visual scouting (ONNX if loaded / Gemini Multimodal if configured / OpenCV ROIs)."""

    def __init__(
        self,
        *,
        detector: BaseBuildingDetector,
        gemini_provider: GeminiStructuredProvider | None = None,
        settings: Settings | None = None,
    ) -> None:
        self._detector = detector
        self._opencv = HonestOpenCVScoutDetector(settings=settings)
        self._gemini = gemini_provider or GeminiStructuredProvider()
        self._settings = settings or get_settings()

    def _encode_for_vision(self, bgr: np.ndarray) -> tuple[bytes, str]:
        h, w = int(bgr.shape[0]), int(bgr.shape[1])
        cap = min(1280, self._settings.inference_max_dimension)
        if max(h, w) > cap:
            scale = float(cap) / float(max(h, w))
            proc = cv2.resize(
                bgr,
                (max(1, int(round(w * scale))), max(1, int(round(h * scale)))),
                interpolation=cv2.INTER_AREA,
            )
        else:
            proc = bgr
        ok, buf = cv2.imencode(".jpg", proc, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
        if not ok:
            raise ValueError("Failed to encode image frame for multimodal vision analysis.")
        return buf.tobytes(), "image/jpeg"

    def analyze_image(
        self,
        bgr: np.ndarray,
        *,
        include_unclassified_proposals: bool = True,
        max_proposals: int = 24,
        use_multimodal_vision: bool = True,
        detector_override: BaseBuildingDetector | None = None,
    ) -> dict[str, Any]:
        """Analyze one BGR image frame, returning candidates + vision observations + honest disclosure."""
        active_detector = detector_override or self._detector
        caps = active_detector.get_capabilities()
        candidates: list[RawDetectionCandidate] = []
        vision_payload: _GeminiVisionScoutPayload | None = None
        provider_used = "opencv_roi_proposer"
        provider_error: str | None = None
        image_passed_to_model = False

        # 1. Trained detector (ONNX or Apache-2.0 YOLOv8s) takes precedence only when real weights are active.
        if caps.automatic_model_available:
            provider_used = caps.detector_mode
            image_passed_to_model = True
            for c in active_detector.detect(
                bgr,
                include_unclassified_proposals=include_unclassified_proposals,
                max_proposals=max_proposals,
            ):
                spec = BUILDING_SPECS.get(c.building_class)
                candidates.append(
                    RawDetectionCandidate(
                        building_class=c.building_class,
                        label=c.label,
                        bbox_x=c.bbox_x,
                        bbox_y=c.bbox_y,
                        bbox_w=c.bbox_w,
                        bbox_h=c.bbox_h,
                        center_x=c.center_x,
                        center_y=c.center_y,
                        confidence=c.confidence,
                        detection_source=c.detection_source,
                        verification_status="unverified",
                        observation_status="PROBABLE" if c.confidence >= 0.6 else "UNCERTAIN",
                        estimated_level=None,
                        threat_category=spec.category if spec else "unclassified",
                        notes=c.notes,
                    )
                )

        # 2. Configured Multimodal Gemini Vision analyzes the actual image pixels when available.
        if use_multimodal_vision and self._gemini.is_configured():
            try:
                img_bytes, mime = self._encode_for_vision(bgr)
                image_passed_to_model = True
                vision_payload = self._gemini.generate_multimodal_structured(
                    system_instruction=(
                        "You are an expert Clash of Clans Scout Intelligence Agent analyzing a village screenshot. "
                        "Inspect ONLY visible structures in the uploaded image. NEVER invent buildings or guess hidden traps. "
                        "Return normalized [0.0..1.0] bounding boxes (bbox_x, bbox_y top-left; bbox_w, bbox_h size) inside the image. "
                        "Focus on visible Town Hall, Clan Castle, Scattershots, Inferno Towers, Eagle Artillery, Monolith, "
                        "Air Defenses, X-Bows, Spell Towers, Wizard Towers, Bomb Towers, Air Sweepers, Cannons, Archer Towers, and Mortars. "
                        "Set estimated_level to null unless clearly legible."
                    ),
                    prompt=(
                        f"Analyze this Clash of Clans base screenshot. Identify up to {max_proposals} key visible structures "
                        "with accurate normalized bounding boxes [0..1] and confidence scores, plus layout symmetry, wall compartment pattern, "
                        "central vs exposed buildings, possible entry angles, funnel zones, and obscured/uncertain areas."
                    ),
                    image_bytes=img_bytes,
                    mime_type=mime,
                    response_schema=_GeminiVisionScoutPayload,
                )
                provider_used = f"gemini_vision:{self._gemini.provider_status().model}"
                for item in vision_payload.structures:
                    norm_cls = normalize_building_class(item.building_class)
                    if norm_cls == "unclassified_structure" and not include_unclassified_proposals:
                        continue
                    bx = round(max(0.0, min(0.98, item.bbox_x)), 4)
                    by = round(max(0.0, min(0.98, item.bbox_y)), 4)
                    bw = round(max(0.02, min(1.0 - bx, item.bbox_w)), 4)
                    bh = round(max(0.02, min(1.0 - by, item.bbox_h)), 4)
                    conf = round(max(0.05, min(0.96, item.confidence)), 3)
                    spec = BUILDING_SPECS.get(norm_cls)
                    candidates.append(
                        RawDetectionCandidate(
                            building_class=norm_cls,
                            label=item.label or (spec.display_name if spec else norm_cls),
                            bbox_x=bx,
                            bbox_y=by,
                            bbox_w=bw,
                            bbox_h=bh,
                            center_x=round(bx + bw / 2.0, 4),
                            center_y=round(by + bh / 2.0, 4),
                            confidence=conf,
                            detection_source="gemini_multimodal_vision",
                            # NEVER auto-promote AI vision output to CONFIRMED without human review!
                            verification_status="needs_classification" if norm_cls == "unclassified_structure" else "unverified",
                            observation_status="PROBABLE" if (norm_cls != "unclassified_structure" and conf >= 0.6) else "UNCERTAIN",
                            estimated_level=item.estimated_level,
                            threat_category=spec.category if spec else "unclassified",
                            notes=item.evidence_note or "Multimodal vision proposal awaiting user verification.",
                        )
                    )
            except (LLMProviderError, ValueError) as exc:
                provider_error = f"Multimodal Gemini Vision unavailable/failed ({exc}); falling back to OpenCV ROIs."

        # 3. Structural OpenCV ROI fallback / coverage fill (explicitly unclassified!).
        if include_unclassified_proposals and (not candidates or len(candidates) < min(8, max_proposals)):
            cv_rois = self._opencv.detect(
                bgr,
                include_unclassified_proposals=True,
                max_proposals=max_proposals,
            )
            candidates.extend(cv_rois)

        deduped = suppress_duplicate_detections(candidates)[:max_proposals]

        return {
            "candidates": deduped,
            "vision_payload": vision_payload.model_dump() if vision_payload else None,
            "provider_used": provider_used,
            "image_passed_to_model": image_passed_to_model,
            "provider_error": provider_error,
            "capabilities": caps,
        }

    def build_scout_report(
        self,
        *,
        detections: Sequence[BaseDetection],
        vision_payload: dict[str, Any] | None = None,
        provider_used: str = "opencv_roi_proposer",
        provider_error: str | None = None,
        image_passed_to_model: bool = False,
        frame_sources: Sequence[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Compile a grounded 11-section Scout Intelligence Report from stored detections & vision metadata."""
        active_dets = [d for d in detections if d.verification_status != "rejected"]
        classified = [d for d in active_dets if d.building_class != "unclassified_structure"]
        confirmed = [d for d in classified if d.verification_status == "confirmed"]
        probable = [d for d in classified if d.verification_status != "confirmed"]
        unclassified = [d for d in active_dets if d.building_class == "unclassified_structure"]

        # 1. Identified Town Hall & confidence
        th_det = next((d for d in confirmed if d.building_class == "town_hall"), None) or next(
            (d for d in probable if d.building_class == "town_hall"), None
        )
        if th_det is not None:
            th_summary = {
                "found": True,
                "status": "CONFIRMED" if th_det.verification_status == "confirmed" else "PROBABLE",
                "confidence": th_det.confidence,
                "center_x": th_det.center_x,
                "center_y": th_det.center_y,
                "estimated_level": getattr(th_det, "estimated_level", None)
                or (vision_payload.get("town_hall_level_estimate") if vision_payload else None),
            }
        else:
            th_summary = {
                "found": False,
                "status": "UNCERTAIN",
                "confidence": 0.0,
                "center_x": None,
                "center_y": None,
                "estimated_level": vision_payload.get("town_hall_level_estimate") if vision_payload else None,
            }

        # 2. Defensive buildings summary
        defense_counts: dict[str, int] = {}
        for d in classified:
            defense_counts[d.building_class] = defense_counts.get(d.building_class, 0) + 1

        # 3. Major defensive clusters (from actual mapped points)
        clusters: list[dict[str, Any]] = []
        high_threats = [
            d
            for d in classified
            if d.building_class in {"town_hall", "scattershot", "inferno_tower", "eagle_artillery", "monolith", "air_defense", "x_bow"}
        ]
        if len(high_threats) >= 2:
            used_ids: set[int] = set()
            for anchor in high_threats:
                if anchor.id in used_ids:
                    continue
                neighbors = [
                    other
                    for other in high_threats
                    if other.id != anchor.id
                    and other.id not in used_ids
                    and math.hypot(anchor.center_x - other.center_x, anchor.center_y - other.center_y) <= 0.22
                ]
                if neighbors:
                    members = [anchor, *neighbors]
                    for m in members:
                        used_ids.add(m.id)
                    clusters.append(
                        {
                            "cluster_label": f"Threat Cluster ({', '.join(m.label for m in members[:3])})",
                            "center_x": round(sum(m.center_x for m in members) / len(members), 4),
                            "center_y": round(sum(m.center_y for m in members) / len(members), 4),
                            "building_count": len(members),
                        }
                    )

        # 4. Base symmetry & layout
        if vision_payload and vision_payload.get("symmetry_assessment"):
            symmetry = str(vision_payload["symmetry_assessment"])
        elif len(active_dets) >= 4:
            left_n = sum(1 for d in active_dets if d.center_x < 0.48)
            right_n = sum(1 for d in active_dets if d.center_x > 0.52)
            balance = "Roughly balanced" if abs(left_n - right_n) <= 2 else "Asymmetric perimeter bias"
            symmetry = (
                f"{balance} across {len(active_dets)} mapped regions "
                f"(left={left_n}, right={right_n}); awaiting full defense classification."
            )
        else:
            symmetry = "Insufficient classified structures to determine full base symmetry automatically."

        wall_notes = (
            str(vision_payload.get("wall_and_compartment_notes"))
            if vision_payload and vision_payload.get("wall_and_compartment_notes")
            else (
                f"Detected {defense_counts.get('wall', 0)} labeled wall segments across {len(active_dets)} mapped structures. "
                "Mark wall junctions or run multimodal Scout with GEMINI_API_KEY for compartment segmentation."
            )
        )

        # 6. Central vs exposed structures
        central_structs = (
            list(vision_payload.get("central_structures") or [])
            if vision_payload and vision_payload.get("central_structures")
            else [
                f"{d.label} ({d.center_x:.2f}, {d.center_y:.2f})"
                for d in classified
                if math.hypot(d.center_x - 0.5, d.center_y - 0.5) <= 0.24
            ][:6]
        )
        exposed_structs = (
            list(vision_payload.get("exposed_structures") or [])
            if vision_payload and vision_payload.get("exposed_structures")
            else [
                f"{d.label} ({d.center_x:.2f}, {d.center_y:.2f})"
                for d in classified
                if math.hypot(d.center_x - 0.5, d.center_y - 0.5) > 0.24
            ][:6]
        )

        threat_locations = [
            f"{d.label} [{getattr(d, 'observation_status', d.verification_status)}] @ ({d.center_x:.2f}, {d.center_y:.2f})"
            for d in high_threats[:8]
        ]

        entry_dirs = (
            list(vision_payload.get("possible_entry_directions") or [])
            if vision_payload and vision_payload.get("possible_entry_directions")
            else (
                ["Away from off-center Town Hall side to secure 2+ stars safely" if th_det and th_det.center_y > 0.6 else "Low-density perimeter quadrant pending full threat confirmation"]
                if active_dets
                else []
            )
        )
        funnel_opps = (
            list(vision_payload.get("funnel_opportunities") or [])
            if vision_payload and vision_payload.get("funnel_opportunities")
            else ["Trim exposed outer trash/corner collectors along the two flanks bordering your selected entry."]
        )

        uncertain_areas = (
            list(vision_payload.get("uncertain_or_obscured_areas") or [])
            if vision_payload and vision_payload.get("uncertain_or_obscured_areas")
            else []
        )
        if unclassified:
            uncertain_areas.append(
                f"{len(unclassified)} salient OpenCV ROI box(es) remain `unclassified_structure` awaiting human labeling."
            )
        if not any(d.building_class == "clan_castle" for d in classified):
            uncertain_areas.append("Clan Castle position and pull radius not yet confirmed.")
        uncertain_areas.append("Hidden traps (Giant Bombs, Tornado Trap, Seeking Air Mines, Teslas) are obscured in static screenshots.")

        limitations = [
            "Hidden traps and defending Clan Castle troops cannot be directly observed from a standard pre-attack screenshot.",
            "AI/OpenCV detections are marked PROBABLE or UNCERTAIN until human confirmation on Scout Intelligence.",
        ]
        if not self._gemini.is_configured():
            limitations.insert(
                0,
                "GEMINI_API_KEY is not configured server-side; OpenCV structural ROI proposer ran without multimodal CoC class recognition.",
            )
        if provider_error:
            limitations.insert(0, provider_error)

        return {
            "provider_used": provider_used,
            "image_passed_to_model": image_passed_to_model,
            "analysis_status": "DEGRADED_PROVIDER_FALLBACK" if provider_error else ("OK" if active_dets else "NO_DETECTIONS"),
            "provider_error": provider_error,
            "town_hall": th_summary,
            "defense_counts": defense_counts,
            "confirmed_count": len(confirmed),
            "probable_count": len(probable),
            "uncertain_count": len(unclassified),
            "major_clusters": clusters,
            "base_archetype_layout": (vision_payload or {}).get("base_archetype_layout", "Pending full classification"),
            "symmetry_and_layout": symmetry,
            "wall_and_compartments": wall_notes,
            "central_structures": central_structs,
            "exposed_structures": exposed_structs,
            "important_threats": threat_locations,
            "possible_entry_directions": entry_dirs,
            "funnel_opportunities": funnel_opps,
            "uncertain_areas": uncertain_areas,
            "limitations": limitations,
            "frame_sources": list(frame_sources or []),
        }
