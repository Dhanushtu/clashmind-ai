"""Interactive Attack Blueprint layer generator using normalized coordinates and strict provenance."""

from __future__ import annotations

from typing import Any, Sequence

from app.models.visual_lab import (
    BaseDetection,
    TacticalStrategy,
    VisualRedTeamFinding,
    VisualValidationReport,
)


class AttackBlueprintBuilder:
    """Assembles structured toggleable blueprint layers backed exclusively by stored data."""

    def build_layers(
        self,
        *,
        detections: Sequence[BaseDetection],
        threat_map: dict[str, Any] | None,
        strategy: TacticalStrategy,
        red_team_findings: Sequence[VisualRedTeamFinding],
        validation_report: VisualValidationReport | None,
        deploy_zone: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        buildings_layer = []
        for d in detections:
            if d.verification_status == "rejected":
                continue
            provenance = (
                "VERIFIED_INPUT"
                if d.verification_status == "confirmed"
                else "DERIVED_RESULT"
            )
            buildings_layer.append(
                {
                    "detection_id": d.id,
                    "building_class": d.building_class,
                    "label": d.label,
                    "bbox": {"x": d.bbox_x, "y": d.bbox_y, "w": d.bbox_w, "h": d.bbox_h},
                    "center": {"x": d.center_x, "y": d.center_y},
                    "confidence": d.confidence,
                    "detection_source": d.detection_source,
                    "verification_status": d.verification_status,
                    "observation_status": getattr(d, "observation_status", "UNCERTAIN"),
                    "estimated_level": getattr(d, "estimated_level", None),
                    "is_manual_override": d.is_manual_override,
                    "provenance_tag": provenance,
                    "evidence": (
                        "User verified/manual annotation."
                        if d.is_manual_override or d.verification_status == "confirmed"
                        else f"Vision proposal ({d.detection_source}) awaiting verification."
                    ),
                }
            )

        threat_coverage = list((threat_map or {}).get("coverage_zones") or [])
        cc_range = dict((threat_map or {}).get("cc_range") or {"available": False, "status": "missing_cc"})
        overlapping_zones = list((threat_map or {}).get("overlapping_zones") or [])

        trap_zones = [
            {
                "finding_id": f.id,
                "finding_code": f.finding_code,
                "trap_classification": f.trap_classification,
                "region": dict(f.affected_region_json or {}),
                "risk_explanation": f.risk_explanation,
                "confidence": f.confidence,
                "confirmed_status": f.confirmed_status,
                "provenance_tag": f.provenance_tag,
                "evidence": list(f.evidence_json or []),
            }
            for f in red_team_findings
            if f.category == "trap_zone"
        ]

        risk_indicators = [
            {
                "finding_id": f.id,
                "finding_code": f.finding_code,
                "category": f.category,
                "severity": f.severity,
                "region": dict(f.affected_region_json or {}),
                "risk_explanation": f.risk_explanation,
                "mitigation": f.mitigation,
                "provenance_tag": f.provenance_tag,
                "evidence": list(f.evidence_json or []),
            }
            for f in red_team_findings
            if f.category != "trap_zone"
        ]

        entry_marker = {
            **dict(strategy.entry_point_json or {}),
            "provenance_tag": "HYPOTHETICAL_SCENARIO",
            "evidence": (strategy.explanations_json or {}).get("why_entry_point", ""),
        }

        funnel_arrows = [
            {
                **arr,
                "provenance_tag": "HYPOTHETICAL_SCENARIO",
                "evidence": (strategy.explanations_json or {}).get("funnel_execution", ""),
            }
            for arr in (strategy.funnel_plan_json or {}).get("arrows", [])
        ]

        main_route = [
            {**pt, "provenance_tag": "HYPOTHETICAL_SCENARIO"}
            for pt in (strategy.main_route_json or [])
        ]
        alternative_routes = [
            {**pt, "provenance_tag": "HYPOTHETICAL_SCENARIO"}
            for pt in (strategy.alternative_route_json or [])
        ]

        spell_markers = [
            {**sp, "provenance_tag": "HYPOTHETICAL_SCENARIO"}
            for sp in (strategy.spell_stages_json or [])
        ]

        hero_markers = [
            {
                "hero_name": h.get("hero_name"),
                "order": h.get("order"),
                "role": h.get("role"),
                "timing_window": h.get("timing_window"),
                "ability_condition": h.get("ability_condition", ""),
                "x": h.get("deploy_x", entry_marker.get("x", 0.5)),
                "y": h.get("deploy_y", entry_marker.get("y", 0.5)),
                "provenance_tag": "HYPOTHETICAL_SCENARIO",
            }
            for h in (strategy.hero_sequence_json or [])
        ]

        siege_path = []
        if strategy.siege_recommendation and not strategy.siege_recommendation.lower().startswith("none"):
            end_pt = main_route[-2] if len(main_route) >= 2 else (main_route[-1] if main_route else {"x": 0.5, "y": 0.5})
            siege_path = [
                {
                    "x": entry_marker.get("x", 0.5),
                    "y": entry_marker.get("y", 0.5),
                    "label": f"Launch {strategy.siege_recommendation}",
                },
                {
                    "x": end_pt.get("x", 0.5),
                    "y": end_pt.get("y", 0.5),
                    "label": f"{strategy.siege_recommendation} Objective",
                },
            ]

        return {
            "coordinate_system": "normalized_0_to_1",
            "strategy_id": strategy.id,
            "strategy_name": strategy.name,
            "archetype": strategy.archetype,
            "validation_status": validation_report.status if validation_report else "NEEDS_MORE_INFORMATION",
            "buildings": buildings_layer,
            "threat_coverage": threat_coverage,
            "overlapping_zones": overlapping_zones,
            "cc_range": cc_range,
            "trap_zones": trap_zones,
            "risk_indicators": risk_indicators,
            "entry_marker": entry_marker,
            "funnel_arrows": funnel_arrows,
            "main_route": main_route,
            "alternative_routes": alternative_routes,
            "spell_markers": spell_markers,
            "hero_markers": hero_markers,
            "siege_path": siege_path,
            "deployment_stages": list(strategy.deployment_stages_json or []),
            "deploy_zone": deploy_zone,
            "visual_legend": {
                "VERIFIED_INPUT": "Confirmed user / manual building positions",
                "DERIVED_RESULT": "Estimated defensive range radii & spatial overlaps",
                "HYPOTHETICAL_SCENARIO": "Attack entry, route, funnel, spell markers, and predicted trap zones",
                "MISSING_INFORMATION": "Withheld Clan Castle range or unmapped buildings",
                "LLM_GENERATED_CLAIM": "Optional Gemini tactical rationale text",
            },
        }
