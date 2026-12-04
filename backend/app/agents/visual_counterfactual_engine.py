"""Counterfactual Scenario Engine testing alternative tactical/base assumptions safely."""

from __future__ import annotations

import copy
import math
from typing import Any, Sequence

from app.domain.coc_mechanics import TROOP_HOUSING_SPACE
from app.models.visual_lab import ArmyConfiguration, BaseDetection, TacticalStrategy

SUPPORTED_SCENARIOS: dict[str, str] = {
    "entry_blocked": "What if the primary entry point is blocked?",
    "troop_unavailable": "What if a key troop becomes unavailable?",
    "tank_removed": "What if the main tanking unit is removed?",
    "opposite_side_entry": "What if the attack enters from the opposite side?",
    "avoid_trap_zone": "What if a predicted trap zone is avoided?",
    "early_cc_trigger": "What if the Clan Castle is triggered earlier?",
    "key_defense_active": "What if a key defensive building remains active?",
    "funnel_fails": "What if the proposed funnel fails?",
}


class VisualCounterfactualEngine:
    """Runs deterministic counterfactual simulations without mutating stored baselines or faking battle outcomes."""

    @staticmethod
    def _clamp(v: float) -> float:
        return round(max(0.08, min(0.92, float(v))), 4)

    def simulate(
        self,
        *,
        strategy: TacticalStrategy,
        detections: Sequence[BaseDetection],
        threat_map: dict[str, Any],
        army: ArmyConfiguration,
        scenario_type: str,
        title: str | None = None,
        troop_name: str | None = None,
        defense_detection_id: int | None = None,
        trap_region: dict[str, Any] | None = None,
        notes: str | None = None,
    ) -> dict[str, Any]:
        """Compute hypothetical modified plan, changed decisions, and constraint impact."""
        baseline_entry = dict(strategy.entry_point_json or {"x": 0.25, "y": 0.72, "compass": "SW"})
        baseline_route = copy.deepcopy(list(strategy.main_route_json or []))
        baseline_army = copy.deepcopy(dict(strategy.recommended_army_json or {}))
        baseline_spells = copy.deepcopy(list(strategy.spell_stages_json or []))
        entry_zones = list(threat_map.get("candidate_entry_zones") or [])
        confirmed = [
            d for d in detections if d.verification_status == "confirmed" and d.building_class != "unclassified_structure"
        ]

        ex, ey = float(baseline_entry.get("x", 0.25)), float(baseline_entry.get("y", 0.72))
        core_pt = (
            (float(baseline_route[-2]["x"]), float(baseline_route[-2]["y"]))
            if len(baseline_route) >= 2
            else (0.50, 0.50)
        )

        changed_decisions: list[str] = []
        modified_entry = dict(baseline_entry)
        modified_route = copy.deepcopy(baseline_route)
        modified_army = copy.deepcopy(baseline_army)
        modified_spells = copy.deepcopy(baseline_spells)
        constraint_recheck: dict[str, Any] = {
            "housing_feasible": True,
            "route_in_bounds": True,
            "archetype_preserved": True,
            "notes": [],
        }

        if scenario_type == "entry_blocked":
            alt_zone = next(
                (
                    z for z in entry_zones
                    if math.hypot(float(z["entry_x"]) - ex, float(z["entry_y"]) - ey) > 0.22
                ),
                {"compass_label": "Fallback Perimeter", "entry_x": self._clamp(1.0 - ex), "entry_y": ey, "estimated_pressure_score": 0.0},
            )
            nx, ny = float(alt_zone["entry_x"]), float(alt_zone["entry_y"])
            modified_entry = {
                "x": nx,
                "y": ny,
                "compass": alt_zone["compass_label"],
                "label": f"Alternate Entry ({alt_zone['compass_label']})",
            }
            modified_route = [
                {"x": nx, "y": ny, "stage": "Re-routed Entry", "note": "Avoids blocked primary side"},
                {"x": self._clamp((nx + core_pt[0]) / 2.0), "y": self._clamp((ny + core_pt[1]) / 2.0), "stage": "Mid Push", "note": "Converge into core"},
                {"x": core_pt[0], "y": core_pt[1], "stage": "Core Lock", "note": "Primary target compartment"},
            ]
            changed_decisions.append(
                f"Entry shifted from {baseline_entry.get('compass')} ({ex:.2f}, {ey:.2f}) to {alt_zone['compass_label']} ({nx:.2f}, {ny:.2f})."
            )
            explanation = (
                "Primary entry sector was closed in simulation; route re-anchored to lowest-pressure alternate perimeter sector."
            )

        elif scenario_type == "opposite_side_entry":
            far_zone = max(
                entry_zones,
                key=lambda z: math.hypot(float(z["entry_x"]) - ex, float(z["entry_y"]) - ey),
            ) if entry_zones else {
                "compass_label": "Opposite Side",
                "entry_x": self._clamp(1.0 - ex),
                "entry_y": self._clamp(1.0 - ey),
                "estimated_pressure_score": 0.0,
            }
            nx, ny = float(far_zone["entry_x"]), float(far_zone["entry_y"])
            modified_entry = {
                "x": nx,
                "y": ny,
                "compass": far_zone["compass_label"],
                "label": f"Opposite Entry ({far_zone['compass_label']})",
            }
            modified_route = [
                {"x": nx, "y": ny, "stage": "Opposite Entry", "note": "180-deg inverted attack angle"},
                {"x": self._clamp((nx + core_pt[0]) / 2.0), "y": self._clamp((ny + core_pt[1]) / 2.0), "stage": "Inverted Mid", "note": "Approach core from opposite flank"},
                {"x": core_pt[0], "y": core_pt[1], "stage": "Core", "note": "Final Town Hall reach"},
            ]
            changed_decisions.append(
                f"Attack flipped from {baseline_entry.get('compass')} to opposite flank {far_zone['compass_label']}."
            )
            explanation = (
                "Inverting entry flips which defenses engage first (air sweepers / single infernos) before reaching the Town Hall."
            )

        elif scenario_type == "troop_unavailable":
            troops = list(modified_army.get("troops", []))
            target_name = troop_name.strip().lower() if troop_name else ""
            removed = None
            if target_name:
                kept = [t for t in troops if str(t.get("name", "")).lower() != target_name]
                removed = next((t for t in troops if str(t.get("name", "")).lower() == target_name), None)
            else:
                # Drop highest total housing group to test worst-case loss.
                def _housing(t: dict[str, Any]) -> int:
                    sp = TROOP_HOUSING_SPACE.get(str(t.get("name", "")).lower(), (5, "ground"))
                    return sp[0] * int(t.get("quantity", 1))
                ordered = sorted(troops, key=_housing, reverse=True)
                removed = ordered[0] if ordered else None
                kept = ordered[1:] if len(ordered) > 1 else []
            modified_army["troops"] = kept
            lost_qty = int(removed.get("quantity", 0)) if removed else 0
            lost_name = str(removed.get("name", "Key troop")) if removed else "None"
            changed_decisions.append(f"Removed {lost_name} (x{lost_qty}) from available deployment army.")
            if not kept:
                constraint_recheck["housing_feasible"] = False
                constraint_recheck["notes"].append("Zero remaining core troops left; attack cannot launch without replacement.")
            else:
                constraint_recheck["archetype_preserved"] = False
                constraint_recheck["notes"].append(f"Primary {strategy.archetype} force reduced; remaining cleanup/hero weight increases.")
            explanation = f"Simulated removal of {lost_name} forces army adaptation and reduces core sustain."

        elif scenario_type == "tank_removed":
            tanks = {"golem", "ice golem", "yeti", "root rider", "electro titan", "pekka", "lava hound"}
            orig_troops = list(modified_army.get("troops", []))
            kept = [t for t in orig_troops if str(t.get("name", "")).lower() not in tanks]
            dropped = [t for t in orig_troops if str(t.get("name", "")).lower() in tanks]
            modified_army["troops"] = kept
            changed_decisions.append(
                f"Removed tank units ({', '.join(str(d.get('name')) for d in dropped) or 'none present in army'})."
            )
            changed_decisions.append("Must open Warden Eternal Tome / Freeze earlier because DPS troops soak defense lock.")
            constraint_recheck["archetype_preserved"] = len(dropped) == 0
            explanation = "Without frontline tank absorption, DPS troops and healers absorb opening Scattershot/Inferno shots directly."

        elif scenario_type == "avoid_trap_zone":
            trap_x = float((trap_region or {}).get("x", (ex + core_pt[0]) / 2.0))
            trap_y = float((trap_region or {}).get("y", (ey + core_pt[1]) / 2.0))
            dx, dy = core_pt[0] - ex, core_pt[1] - ey
            length = math.hypot(dx, dy) or 1.0
            px, py = -dy / length, dx / length
            detour_pt = (self._clamp(trap_x + px * 0.16), self._clamp(trap_y + py * 0.16))
            modified_route = [
                {"x": ex, "y": ey, "stage": "Entry", "note": "Keep verified entry anchor"},
                {"x": detour_pt[0], "y": detour_pt[1], "stage": "Trap Bypass Flank", "note": f"Detour laterally around trap pocket ({trap_x:.2f}, {trap_y:.2f})"},
                {"x": core_pt[0], "y": core_pt[1], "stage": "Core Lock", "note": "Rejoin core push after bypass"},
            ]
            changed_decisions.append(
                f"Route mid-segment offset laterally to ({detour_pt[0]:.2f}, {detour_pt[1]:.2f}) avoiding predicted trap zone."
            )
            explanation = "Shifting troop pathing laterally around predicted trap pocket avoids clustered splash/Tornado stalling at the cost of slightly longer transit."

        elif scenario_type == "early_cc_trigger":
            poison_idx = next(
                (i for i, sp in enumerate(modified_spells) if str(sp.get("spell_name", "")).lower() == "poison"),
                None,
            )
            if poison_idx is not None:
                modified_spells[poison_idx]["timing_window"] = "EARLY STAGE — Immediately upon outer tank/coco-loon entry"
                modified_spells[poison_idx]["target_x"] = self._clamp((ex + core_pt[0]) * 0.45)
                modified_spells[poison_idx]["target_y"] = self._clamp((ey + core_pt[1]) * 0.45)
                changed_decisions.append("Poison timing promoted to Phase 1/2 transition due to early CC aggro.")
            else:
                changed_decisions.append("CRITICAL GAP: Early CC lure occurs with NO Poison spell in army inventory; hero/tome engagement mandatory.")
                constraint_recheck["notes"].append("No Poison spell to counter early CC pull.")
            explanation = "Early Clan Castle activation pulls defenders onto funnel troops before core push starts."

        elif scenario_type == "key_defense_active":
            target_def = next((d for d in confirmed if d.id == defense_detection_id), None)
            if target_def is None:
                target_def = next(
                    (d for d in confirmed if d.building_class in {"scattershot", "inferno_tower", "monolith", "eagle_artillery", "town_hall"}),
                    confirmed[0] if confirmed else None,
                )
            def_label = target_def.label if target_def else "Core Heavy Defense"
            changed_decisions.append(
                f"Assumed {def_label} survives initial core push and continues firing into backend."
            )
            changed_decisions.append("Must hold 1 Freeze / Royal Champion dive specifically for late survival.")
            explanation = f"If {def_label} remains standing after core spells expire, backend cleanup troops face sustained splash/beam attrition."

        elif scenario_type == "funnel_fails":
            dx, dy = core_pt[0] - ex, core_pt[1] - ey
            length = math.hypot(dx, dy) or 1.0
            px, py = -dy / length, dx / length
            drift_1 = (self._clamp(ex + dx * 0.4 + px * 0.20), self._clamp(ey + dy * 0.4 + py * 0.20))
            drift_2 = (self._clamp(ex + dx * 0.75 + px * 0.25), self._clamp(ey + dy * 0.75 + py * 0.25))
            modified_route = [
                {"x": ex, "y": ey, "stage": "Entry", "note": "Main pack dropped"},
                {"x": drift_1[0], "y": drift_1[1], "stage": "Perimeter Drift", "note": "Side buildings pull pack outward"},
                {"x": drift_2[0], "y": drift_2[1], "stage": "Off-Core Ring", "note": "Misses Town Hall core unless hero/spell pivots"},
            ]
            changed_decisions.append("Left/Right funnel failure causes main pack to drift outside core perimeter.")
            changed_decisions.append("Deploy Royal Champion / Siege emergency cut toward core Town Hall to salvage 2-star corridor.")
            explanation = "Unsecured flank trash pulls main pack into the outer defense ring, exposing them to core Scattershots/Eagle while missing Town Hall."

        else:
            changed_decisions.append(f"Applied custom hypothetical perturbation for {scenario_type}.")
            explanation = notes or "Hypothetical scenario simulation complete."

        return {
            "scenario_type": scenario_type,
            "title": title or SUPPORTED_SCENARIOS.get(scenario_type, scenario_type),
            "parameters": {
                "scenario_type": scenario_type,
                "troop_name": troop_name,
                "defense_detection_id": defense_detection_id,
                "trap_region": trap_region,
                "notes": notes,
            },
            "modified_strategy": {
                "strategy_id": strategy.id,
                "name": f"{strategy.name} [Counterfactual: {scenario_type}]",
                "entry_point": modified_entry,
                "main_route": modified_route,
                "recommended_army": modified_army,
                "spell_stages": modified_spells,
            },
            "changed_decisions": changed_decisions,
            "constraint_recheck": constraint_recheck,
            "comparison_delta": {
                "baseline_entry": baseline_entry,
                "modified_entry": modified_entry,
                "entry_shifted": baseline_entry.get("compass") != modified_entry.get("compass"),
                "baseline_troop_groups": len(baseline_army.get("troops", [])),
                "modified_troop_groups": len(modified_army.get("troops", [])),
                "outcome_claim_disclosure": (
                    "Hypothetical structural/constraint comparison only. No deterministic battle simulator exists, "
                    "so star counts and destruction percentages are NOT claimed."
                ),
            },
            "explanation": explanation,
            "provenance_tag": "HYPOTHETICAL_SCENARIO",
        }
