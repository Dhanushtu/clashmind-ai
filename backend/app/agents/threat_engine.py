"""Threat Intelligence Engine mapping confirmed detections into spatial CoC threat layers."""

from __future__ import annotations

import math
from typing import Any, Sequence

from app.domain.coc_mechanics import (
    BUILDING_SPECS,
    DEFAULT_VILLAGE_PLAYFIELD_TILES,
    MECHANICS_SOURCE,
    MECHANICS_VERSION,
    tile_radius_to_normalized,
)
from app.models.visual_lab import BaseDetection

COMPASS_SECTORS: tuple[tuple[str, float, float], ...] = (
    ("North (12 o'clock)", 0.50, 0.14),
    ("North-East (1-2 o'clock)", 0.80, 0.22),
    ("East (3 o'clock)", 0.86, 0.50),
    ("South-East (4-5 o'clock)", 0.80, 0.76),
    ("South (6 o'clock)", 0.50, 0.82),
    ("South-West (7-8 o'clock)", 0.20, 0.76),
    ("West (9 o'clock)", 0.14, 0.50),
    ("North-West (10-11 o'clock)", 0.20, 0.22),
)


class ThreatIntelligenceEngine:
    """Deterministic spatial threat analyzer grounded in confirmed buildings & versioned CoC specs."""

    projection_note = (
        f"Tile radii derived from {MECHANICS_VERSION} ({MECHANICS_SOURCE}) using an "
        f"estimated {int(DEFAULT_VILLAGE_PLAYFIELD_TILES)}x{int(DEFAULT_VILLAGE_PLAYFIELD_TILES)} "
        "Home Village playfield projection. Exact pixel-to-tile calibration depends on screenshot crop/zoom."
    )

    def build_threat_map(self, detections: Sequence[BaseDetection]) -> dict[str, Any]:
        """Compute structured defensive coverage, CC range, overlaps, entry zones, and gaps."""
        confirmed = [
            d
            for d in detections
            if d.verification_status == "confirmed" and d.building_class != "unclassified_structure"
        ]
        unconfirmed = [
            d
            for d in detections
            if d.verification_status in {"unverified", "needs_classification"}
        ]

        missing_info: list[str] = []
        if not confirmed:
            missing_info.append(
                "No confirmed building detections exist yet. Verify or add buildings on the Scout Intelligence screen first."
            )
        if unconfirmed:
            missing_info.append(
                f"{len(unconfirmed)} unverified/unclassified detection(s) excluded from confirmed defensive coverage."
            )

        counts_by_class: dict[str, int] = {}
        key_positions: dict[str, list[dict[str, Any]]] = {}
        coverage_zones: list[dict[str, Any]] = []

        for det in confirmed:
            cls_name = det.building_class
            counts_by_class[cls_name] = counts_by_class.get(cls_name, 0) + 1
            key_positions.setdefault(cls_name, []).append(
                {
                    "detection_id": det.id,
                    "label": det.label,
                    "center_x": det.center_x,
                    "center_y": det.center_y,
                }
            )
            spec = BUILDING_SPECS.get(cls_name)
            if spec and spec.max_range_tiles > 0 and cls_name != "clan_castle":
                coverage_zones.append(
                    {
                        "detection_id": det.id,
                        "building_class": cls_name,
                        "label": det.label,
                        "center_x": det.center_x,
                        "center_y": det.center_y,
                        "min_range_tiles": spec.min_range_tiles,
                        "max_range_tiles": spec.max_range_tiles,
                        "normalized_min_radius": tile_radius_to_normalized(spec.min_range_tiles),
                        "normalized_max_radius": tile_radius_to_normalized(spec.max_range_tiles),
                        "target_type": spec.target_type,
                        "threat_weight": spec.threat_weight,
                        "provenance_tag": "DERIVED_RESULT",
                        "estimation_note": (
                            f"Estimated {spec.max_range_tiles:.1f}-tile radius ({spec.target_type}); "
                            f"{spec.notes}"
                        ),
                    }
                )

        # Clan Castle range: NEVER render a verified circle when CC is absent or unverified.
        cc_confirmed = [d for d in confirmed if d.building_class == "clan_castle"]
        cc_unverified = [d for d in unconfirmed if d.building_class == "clan_castle"]
        if cc_confirmed:
            cc = cc_confirmed[0]
            cc_spec = BUILDING_SPECS["clan_castle"]
            cc_range = {
                "available": True,
                "status": "confirmed_cc_range",
                "center_x": cc.center_x,
                "center_y": cc.center_y,
                "trigger_range_tiles": cc_spec.max_range_tiles,
                "normalized_radius": tile_radius_to_normalized(cc_spec.max_range_tiles),
                "provenance_tag": "DERIVED_RESULT",
                "note": (
                    f"Estimated {cc_spec.max_range_tiles:.0f}-tile Clan Castle guard trigger radius around confirmed CC "
                    f"({cc.center_x:.2f}, {cc.center_y:.2f}). Defending CC troop composition remains unknown unless supplied."
                ),
            }
        elif cc_unverified:
            cc_range = {
                "available": False,
                "status": "unverified_cc_provisional",
                "center_x": None,
                "center_y": None,
                "trigger_range_tiles": None,
                "normalized_radius": None,
                "provenance_tag": "MISSING_INFORMATION",
                "note": "Clan Castle detection is unverified; trigger range withheld until user confirms CC position.",
            }
            missing_info.append("Clan Castle position is unverified; CC trigger range is unavailable.")
        else:
            cc_range = {
                "available": False,
                "status": "missing_cc",
                "center_x": None,
                "center_y": None,
                "trigger_range_tiles": None,
                "normalized_radius": None,
                "provenance_tag": "MISSING_INFORMATION",
                "note": "Clan Castle has not been detected or confirmed; trigger range is unavailable.",
            }
            missing_info.append("Clan Castle not confirmed on map; CC pull zone unknown.")

        for essential, display in (
            ("town_hall", "Town Hall"),
            ("eagle_artillery", "Eagle Artillery"),
            ("scattershot", "Scattershot"),
            ("inferno_tower", "Inferno Tower"),
            ("air_defense", "Air Defense"),
        ):
            if counts_by_class.get(essential, 0) == 0:
                missing_info.append(f"No confirmed {display} mapped yet.")

        # Compute overlapping defense zones & dangerous path regions using a spatial sample grid.
        overlapping_zones: list[dict[str, Any]] = []
        dangerous_regions: list[dict[str, Any]] = []

        if len(coverage_zones) >= 2:
            hotspot_candidates: list[tuple[float, float, float, list[str]]] = []
            for gx in (0.26, 0.38, 0.50, 0.62, 0.74):
                for gy in (0.24, 0.36, 0.50, 0.64, 0.74):
                    covering: list[str] = []
                    score = 0.0
                    for zone in coverage_zones:
                        dist = math.hypot(gx - zone["center_x"], gy - zone["center_y"])
                        # Exclude eagle global coverage from dense local cluster overlap unless near
                        r_max = zone["normalized_max_radius"]
                        r_min = zone["normalized_min_radius"]
                        is_eagle = zone["building_class"] == "eagle_artillery"
                        eff_r = 0.24 if is_eagle else r_max
                        if r_min <= dist <= eff_r:
                            covering.append(zone["label"])
                            score += zone["threat_weight"] * (1.0 - min(0.65, dist / max(0.05, eff_r)))
                    if len(covering) >= 2:
                        hotspot_candidates.append((score, gx, gy, covering))

            hotspot_candidates.sort(key=lambda item: item[0], reverse=True)
            selected_hotspots: list[tuple[float, float, float, list[str]]] = []
            for item in hotspot_candidates:
                if all(math.hypot(item[1] - ex[1], item[2] - ex[2]) > 0.14 for ex in selected_hotspots):
                    selected_hotspots.append(item)
                if len(selected_hotspots) >= 4:
                    break

            for idx, (score, gx, gy, covering) in enumerate(selected_hotspots, start=1):
                risk_level = "extreme" if score >= 18.0 or len(covering) >= 4 else (
                    "high" if score >= 11.0 or len(covering) >= 3 else "moderate"
                )
                overlapping_zones.append(
                    {
                        "zone_id": f"overlap_{idx}",
                        "label": f"Overlap Core #{idx} ({len(covering)} defenses)",
                        "center_x": gx,
                        "center_y": gy,
                        "radius": 0.11,
                        "overlapping_defenses": covering,
                        "combined_threat_score": round(score, 2),
                        "risk_level": risk_level,
                        "provenance_tag": "DERIVED_RESULT",
                    }
                )
                if risk_level in {"extreme", "high"}:
                    dangerous_regions.append(
                        {
                            "region_id": f"hazard_{idx}",
                            "label": f"High-DPS Overlap Zone ({', '.join(covering[:3])})",
                            "center_x": gx,
                            "center_y": gy,
                            "radius": 0.11,
                            "hazard_drivers": covering,
                            "severity": "high",
                            "provenance_tag": "DERIVED_RESULT",
                        }
                    )

        # Evaluate 8 candidate entry zones around perimeter.
        candidate_entry_zones: list[dict[str, Any]] = []
        for idx, (compass, ex, ey) in enumerate(COMPASS_SECTORS, start=1):
            nearby: list[tuple[float, str]] = []
            pressure = 0.0
            for zone in coverage_zones:
                dist = math.hypot(ex - zone["center_x"], ey - zone["center_y"])
                if dist <= max(0.32, zone["normalized_max_radius"] + 0.08):
                    contrib = zone["threat_weight"] / max(0.12, dist) * 0.25
                    pressure += contrib
                    nearby.append((dist, zone["label"]))
            nearby.sort(key=lambda pair: pair[0])
            nearby_labels = [label for _, label in nearby[:4]]
            rationale = (
                f"Estimated entry pressure {pressure:.1f}; nearest confirmed defenses: "
                + (", ".join(nearby_labels) if nearby_labels else "none within immediate perimeter")
            )
            candidate_entry_zones.append(
                {
                    "zone_id": f"entry_{idx}",
                    "compass_label": compass,
                    "entry_x": ex,
                    "entry_y": ey,
                    "estimated_pressure_score": round(pressure, 2),
                    "nearby_defenses": nearby_labels,
                    "rationale": rationale,
                    "provenance_tag": "HYPOTHETICAL_SCENARIO",
                }
            )

        candidate_entry_zones.sort(key=lambda item: item["estimated_pressure_score"])

        return {
            "mechanics_version": MECHANICS_VERSION,
            "mechanics_source": MECHANICS_SOURCE,
            "coordinate_projection_note": self.projection_note,
            "confirmed_building_count": len(confirmed),
            "defense_summary": {
                "counts_by_class": counts_by_class,
                "key_positions": key_positions,
                "unverified_excluded_count": len(unconfirmed),
            },
            "coverage_zones": coverage_zones,
            "overlapping_zones": overlapping_zones,
            "cc_range": cc_range,
            "candidate_entry_zones": candidate_entry_zones,
            "dangerous_path_regions": dangerous_regions,
            "missing_information": missing_info,
        }
