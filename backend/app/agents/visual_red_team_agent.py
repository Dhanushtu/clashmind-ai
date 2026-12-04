"""Red Team Agent: challenges strategies, infers hypothetical trap zones honestly, and flags structural risks."""

from __future__ import annotations

import math
from typing import Any, Sequence

from app.domain.coc_mechanics import TROOP_HOUSING_SPACE
from app.models.visual_lab import ArmyConfiguration, BaseDetection, TacticalStrategy


class VisualRedTeamAgent:
    """Adversarial stress-tester challenging entries, funnels, pathing, CC, and trap hypotheses."""

    @staticmethod
    def _point_to_segment_distance(
        px: float, py: float, x1: float, y1: float, x2: float, y2: float
    ) -> float:
        dx, dy = x2 - x1, y2 - y1
        if dx == 0.0 and dy == 0.0:
            return math.hypot(px - x1, py - y1)
        t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)))
        proj_x = x1 + t * dx
        proj_y = y1 + t * dy
        return math.hypot(px - proj_x, py - proj_y)

    def evaluate_strategy(
        self,
        *,
        strategy: TacticalStrategy,
        detections: Sequence[BaseDetection],
        threat_map: dict[str, Any],
        army: ArmyConfiguration,
    ) -> list[dict[str, Any]]:
        """Produce structured Red Team findings strictly distinguishing confirmed vs hypothetical."""
        findings: list[dict[str, Any]] = []
        confirmed = [
            d for d in detections if d.verification_status == "confirmed" and d.building_class != "unclassified_structure"
        ]
        coverage_zones = list(threat_map.get("coverage_zones") or [])
        overlapping_zones = list(threat_map.get("overlapping_zones") or [])
        cc_range = dict(threat_map.get("cc_range") or {})

        entry = dict(strategy.entry_point_json or {})
        ex, ey = float(entry.get("x", 0.5)), float(entry.get("y", 0.5))
        route = list(strategy.main_route_json or [])

        # 1. Check concentrated defensive overlap along main route.
        for overlap in overlapping_zones:
            ox, oy = float(overlap["center_x"]), float(overlap["center_y"])
            orad = float(overlap.get("radius", 0.11))
            hits_route = any(
                self._point_to_segment_distance(
                    ox, oy,
                    float(route[i]["x"]), float(route[i]["y"]),
                    float(route[i + 1]["x"]), float(route[i + 1]["y"]),
                )
                <= orad + 0.04
                for i in range(max(0, len(route) - 1))
            )
            if hits_route:
                sev = "critical" if overlap.get("risk_level") == "extreme" else "high"
                spells_low = {str(s.get("name", "")).lower() for s in (army.spells_json or [])}
                has_mitigation_spell = bool(spells_low & {"freeze", "rage", "healing", "heal", "overgrowth", "invisibility"})
                findings.append(
                    {
                        "finding_code": f"rt_overlap_{overlap['zone_id']}",
                        "category": "defense_overlap",
                        "severity": sev,
                        "trap_classification": "UNKNOWN",
                        "affected_route": "main_route",
                        "affected_region": {
                            "x": ox,
                            "y": oy,
                            "radius": orad,
                            "label": overlap.get("label"),
                        },
                        "evidence": [
                            f"Confirmed defenses overlapping zone: {', '.join(overlap.get('overlapping_defenses', []))}",
                            f"Combined threat weight score: {overlap.get('combined_threat_score')}",
                        ],
                        "risk_explanation": (
                            f"Primary path passes directly through {overlap.get('label')} without guaranteed instant suppression."
                        ),
                        "confidence": 0.86,
                        "mitigation": (
                            "Layer Freeze/Rage or Early Tome explicitly over this overlap cluster."
                            if has_mitigation_spell
                            else "No defensive Freeze/Overgrowth/Heal spell supplied; reconsider entry angle."
                        ),
                        "confirmed_status": "confirmed",
                        "rejects_strategy": sev == "critical" and not has_mitigation_spell,
                        "provenance_tag": "DERIVED_RESULT",
                    }
                )

        # 2. Check Air vs Air Defense & Air Sweeper collision.
        if strategy.archetype == "air":
            near_ads = [
                z
                for z in coverage_zones
                if z["building_class"] in {"air_defense", "air_sweeper"}
                and math.hypot(ex - float(z["center_x"]), ey - float(z["center_y"])) <= 0.25
            ]
            if len(near_ads) >= 2:
                spells_low = {str(s.get("name", "")).lower() for s in (army.spells_json or [])}
                lacks_zap = "lightning" not in spells_low and "freeze" not in spells_low
                findings.append(
                    {
                        "finding_code": "rt_air_ad_cluster",
                        "category": "entry_risk",
                        "severity": "critical" if lacks_zap else "high",
                        "trap_classification": "UNKNOWN",
                        "affected_route": f"entry:{entry.get('compass', 'primary')}",
                        "affected_region": {"x": ex, "y": ey, "radius": 0.14},
                        "evidence": [
                            f"Entry is within immediate range of {len(near_ads)} anti-air threats: "
                            + ", ".join(z["label"] for z in near_ads)
                        ],
                        "risk_explanation": "Air pack risks rapid stall and heavy Loons/Dragon attrition right at entry.",
                        "confidence": 0.84,
                        "mitigation": "Zap/Freeze lead Air Defense or enter perpendicular to Air Sweeper.",
                        "confirmed_status": "confirmed",
                        "rejects_strategy": lacks_zap and len(near_ads) >= 2,
                        "provenance_tag": "DERIVED_RESULT",
                    }
                )

        # 3. Check Ground pathing & Wall/compartment gap.
        if strategy.archetype in {"smash", "ground", "hybrid"}:
            has_wall_opener = any(
                str(t.get("name", "")).lower() in {"root rider", "wall breaker", "super wall breaker"}
                for t in (army.troops_json or [])
            ) or any(
                str(s.get("name", "")).lower() in {"jump", "earthquake"}
                for s in (army.spells_json or [])
            ) or any(
                any(k in str(sm.get("name", "")).lower() for k in ("wrecker", "log", "drill"))
                for sm in (army.siege_machines_json or [])
            )
            if not has_wall_opener:
                findings.append(
                    {
                        "finding_code": "rt_ground_wall_stall",
                        "category": "pathing_risk",
                        "severity": "high",
                        "trap_classification": "UNKNOWN",
                        "affected_route": "main_route",
                        "affected_region": {"x": ex, "y": ey, "radius": 0.12},
                        "evidence": [
                            f"Archetype={strategy.archetype} but no Wall Breakers, Root Riders, Jump, EQ, or wall-opening Siege supplied."
                        ],
                        "risk_explanation": "Ground units risk getting trapped beating on compartment walls under splash DPS.",
                        "confidence": 0.81,
                        "mitigation": "Add Wall Breakers / Jump Spell / Log Launcher or switch to Air/Hybrid flank.",
                        "confirmed_status": "confirmed",
                        "rejects_strategy": False,
                        "provenance_tag": "DERIVED_RESULT",
                    }
                )

        # 4. Single-point-of-failure dependency (e.g. Queen Charge / missing Poison vs CC).
        if cc_range.get("available"):
            has_poison = any(str(s.get("name", "")).lower() == "poison" for s in (army.spells_json or []))
            if not has_poison:
                findings.append(
                    {
                        "finding_code": "rt_cc_no_poison",
                        "category": "single_point_failure",
                        "severity": "high",
                        "trap_classification": "UNKNOWN",
                        "affected_route": "core_approach",
                        "affected_region": {
                            "x": cc_range.get("center_x", 0.5),
                            "y": cc_range.get("center_y", 0.5),
                            "radius": cc_range.get("normalized_radius", 0.25),
                        },
                        "evidence": [
                            "Confirmed Clan Castle on base map, while supplied spells contain no Poison spell."
                        ],
                        "risk_explanation": "Unknown enemy CC defenders (e.g. Super Minions / Ice Golem) can wipe hero/funnel without Poison.",
                        "confidence": 0.82,
                        "mitigation": "Reserve Freeze + Queen/Warden ability or bring Poison before deploying core push.",
                        "confirmed_status": "confirmed",
                        "rejects_strategy": False,
                        "provenance_tag": "DERIVED_RESULT",
                    }
                )

        # 5. Trap-Zone Analysis — NEVER claim CONFIRMED_TRAP from a static screenshot!
        if len(confirmed) >= 4:
            high_value = [
                d for d in confirmed
                if d.building_class in {"town_hall", "scattershot", "inferno_tower", "eagle_artillery", "monolith"}
            ]
            if len(high_value) >= 2:
                a, b = high_value[0], high_value[1]
                tx = round((a.center_x + b.center_x) / 2.0, 4)
                ty = round((a.center_y + b.center_y) / 2.0, 4)
                findings.append(
                    {
                        "finding_code": "rt_predicted_trap_corridor",
                        "category": "trap_zone",
                        "severity": "medium",
                        "trap_classification": "PREDICTED_TRAP_ZONE",
                        "affected_route": "core_corridor",
                        "affected_region": {"x": tx, "y": ty, "radius": 0.09, "label": "Predicted Core Trap Pocket"},
                        "evidence": [
                            f"Gap corridor midpoint between confirmed {a.label} and {b.label}.",
                            "Hidden traps are NOT visible in standard pre-battle screenshots; inferred strictly as layout pattern.",
                        ],
                        "risk_explanation": (
                            "Inter-defense core corridors commonly hold Giant Bombs, Tornado Trap, or Seeking Air Mines "
                            "to stall Battle Blimps and split heals."
                        ),
                        "confidence": 0.52,
                        "mitigation": "Pre-scout Blimp/Healer lines with 1–2 Coco Loons or hold Freeze/Warden Tome entering pocket.",
                        "confirmed_status": "hypothetical",
                        "rejects_strategy": False,
                        "provenance_tag": "HYPOTHETICAL_SCENARIO",
                    }
                )
        else:
            findings.append(
                {
                    "finding_code": "rt_traps_unknown_sparse_map",
                    "category": "trap_zone",
                    "severity": "medium",
                    "trap_classification": "UNKNOWN",
                    "affected_route": "global",
                    "affected_region": {"x": 0.5, "y": 0.5, "radius": 0.12},
                    "evidence": [
                        f"Only {len(confirmed)} confirmed buildings exist; trap-zone geometry cannot be reliably inferred."
                    ],
                    "risk_explanation": "Hidden traps remain completely unknown without confirmed adjacent key defenses.",
                    "confidence": 0.35,
                    "mitigation": "Map at least 4 core buildings (TH, Eagle, Scattershots, Infernos) on Screen 2.",
                    "confirmed_status": "unknown",
                    "rejects_strategy": False,
                    "provenance_tag": "MISSING_INFORMATION",
                }
            )

        # 6. Flag unverified troop/hero levels or unconfirmed core anchor.
        missing_levels = [
            str(t.get("name")) for t in (army.troops_json or []) if t.get("level") is None
        ]
        if missing_levels or len(confirmed) < 3:
            findings.append(
                {
                    "finding_code": "rt_unsupported_missing_inputs",
                    "category": "unsupported_claim",
                    "severity": "high" if len(confirmed) < 2 else "medium",
                    "trap_classification": "UNKNOWN",
                    "affected_route": "global",
                    "affected_region": {"x": ex, "y": ey, "radius": 0.1},
                    "evidence": [
                        f"Confirmed buildings: {len(confirmed)}; missing troop levels for: {', '.join(missing_levels[:4]) or 'none'}"
                    ],
                    "risk_explanation": "Strategy viability depends on unverified troop power or incomplete base detections.",
                    "confidence": 0.78,
                    "mitigation": "Supply troop/hero levels in Army Configuration and confirm key defenses on Screen 2.",
                    "confirmed_status": "confirmed",
                    "rejects_strategy": len(confirmed) == 0,
                    "provenance_tag": "MISSING_INFORMATION",
                }
            )

        return findings
