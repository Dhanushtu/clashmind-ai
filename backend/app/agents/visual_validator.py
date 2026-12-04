"""Strictly non-LLM deterministic Strategy Validator for Visual Counterfactual Attack Lab."""

from __future__ import annotations

import math
from typing import Any, Sequence

from app.domain.coc_game_data import get_game_data_registry
from app.domain.coc_mechanics import SPELL_HOUSING_SPACE, TROOP_HOUSING_SPACE
from app.models.visual_lab import (
    ArmyConfiguration,
    BaseDetection,
    TacticalStrategy,
    VisualRedTeamFinding,
)

VALIDATOR_VERSION = "visual_validator_v1_deterministic"


class VisualStrategyValidator:
    """Deterministic Python validator enforcing hard game/session/coordinate invariants.

    No LLM output may ever override or suppress a validation failure here.
    """

    def validate(
        self,
        *,
        session_id: int,
        war_id: int,
        strategy: TacticalStrategy,
        detections: Sequence[BaseDetection],
        army: ArmyConfiguration,
        red_team_findings: Sequence[VisualRedTeamFinding] = (),
    ) -> dict[str, Any]:
        checks: list[dict[str, Any]] = []
        blocking_errors: list[str] = []
        warnings: list[str] = []
        missing_requirements: list[str] = []

        # 1. Cross-war & cross-session isolation check.
        cross_war_bad = any(
            d.war_id != war_id or d.session_id != session_id for d in detections
        )
        cross_ctx_bad = (
            strategy.war_id != war_id
            or strategy.session_id != session_id
            or army.war_id != war_id
            or army.session_id != session_id
        )
        iso_ok = not (cross_war_bad or cross_ctx_bad)
        checks.append(
            {
                "check_name": "cross_war_and_session_isolation",
                "passed": iso_ok,
                "severity": "error" if not iso_ok else "info",
                "message": "All detections, army config, and strategy share exact war_id and session_id."
                if iso_ok
                else "Cross-war or cross-session contamination detected.",
            }
        )
        if not iso_ok:
            blocking_errors.append("Cross-war or cross-session contamination detected.")

        # 2. Troop availability, quantities, and housing capacity.
        avail_troops: dict[str, int] = {}
        for t in army.troops_json or []:
            low_name = str(t.get("name", "")).strip().lower()
            if low_name:
                avail_troops[low_name] = avail_troops.get(low_name, 0) + int(t.get("quantity", 0))
        rec_troops = list((strategy.recommended_army_json or {}).get("troops", []))
        troop_errors: list[str] = []
        used_housing = 0
        for t in rec_troops:
            name = str(t.get("name", "")).strip()
            qty = int(t.get("quantity", 0))
            low = name.lower()
            if low not in avail_troops:
                troop_errors.append(f"Recommended troop {name!r} is missing from player's supplied army.")
            elif qty > avail_troops[low]:
                troop_errors.append(
                    f"Recommended troop {name!r} quantity ({qty}) exceeds available ({avail_troops[low]})."
                )
            elif qty <= 0:
                troop_errors.append(f"Recommended troop {name!r} has invalid non-positive quantity {qty}.")
            spec = TROOP_HOUSING_SPACE.get(low)
            if spec:
                used_housing += spec[0] * qty
            else:
                gd_troop = get_game_data_registry().lookup(name, group="troops")
                if gd_troop and gd_troop.get("housingSpace") is not None:
                    used_housing += int(gd_troop["housingSpace"]) * qty
                else:
                    warnings.append(f"Unverified housing weight for custom troop {name!r}.")

        if used_housing > army.troop_capacity_limit:
            troop_errors.append(
                f"Troop housing ({used_housing}) exceeds Army Camp capacity limit ({army.troop_capacity_limit})."
            )

        troop_ok = len(troop_errors) == 0 and len(rec_troops) > 0
        checks.append(
            {
                "check_name": "troop_availability_and_capacity",
                "passed": troop_ok,
                "severity": "error" if not troop_ok else "info",
                "message": (
                    f"Verified {len(rec_troops)} troop groups ({used_housing}/{army.troop_capacity_limit} housing)."
                    if troop_ok
                    else "; ".join(troop_errors or ["Strategy recommends zero troops."])
                ),
            }
        )
        blocking_errors.extend(troop_errors)
        if not rec_troops:
            blocking_errors.append("Strategy recommends zero troops.")

        # 3. Spell availability & capacity.
        avail_spells: dict[str, int] = {}
        for s in army.spells_json or []:
            low_name = str(s.get("name", "")).strip().lower()
            if low_name:
                avail_spells[low_name] = avail_spells.get(low_name, 0) + int(s.get("quantity", 0))
        rec_spells = list((strategy.recommended_army_json or {}).get("spells", []))
        spell_errors: list[str] = []
        used_spell_space = 0
        for s in rec_spells:
            name = str(s.get("name", "")).strip()
            qty = int(s.get("quantity", 0))
            low = name.lower()
            if low not in avail_spells:
                spell_errors.append(f"Recommended spell {name!r} is missing from player's supplied spell inventory.")
            elif qty <= 0:
                spell_errors.append(f"Recommended spell {name!r} has invalid non-positive quantity {qty}.")
            elif qty > avail_spells[low]:
                spell_errors.append(f"Recommended spell {name!r} qty ({qty}) exceeds available ({avail_spells[low]}).")
            cost = SPELL_HOUSING_SPACE.get(low)
            if cost:
                used_spell_space += cost * qty
            else:
                gd_spell = get_game_data_registry().lookup(name, group="spells")
                if gd_spell and gd_spell.get("housingSpace") is not None:
                    used_spell_space += int(gd_spell["housingSpace"]) * qty

        if used_spell_space > army.spell_capacity_limit:
            spell_errors.append(
                f"Spell housing ({used_spell_space}) exceeds spell capacity limit ({army.spell_capacity_limit})."
            )
        spell_ok = len(spell_errors) == 0
        checks.append(
            {
                "check_name": "spell_availability_and_capacity",
                "passed": spell_ok,
                "severity": "error" if not spell_ok else "info",
                "message": (
                    f"Spell allocation ({used_spell_space}/{army.spell_capacity_limit} space) valid."
                    if spell_ok
                    else "; ".join(spell_errors)
                ),
            }
        )
        blocking_errors.extend(spell_errors)

        # 4. Hero & Siege availability.
        avail_heroes = {
            str(h.get("name", "")).strip().lower()
            for h in (army.heroes_json or [])
            if h.get("available", True) is not False
        }
        hero_errors: list[str] = []
        for h in strategy.hero_sequence_json or []:
            h_name = str(h.get("hero_name", "")).strip()
            if h_name.lower() not in avail_heroes:
                hero_errors.append(f"Hero {h_name!r} is unavailable or not in player's supplied hero list.")

        avail_sieges = {str(sm.get("name", "")).strip().lower() for sm in (army.siege_machines_json or [])}
        siege_rec = (strategy.siege_recommendation or "").strip()
        if siege_rec and not siege_rec.lower().startswith("none"):
            if siege_rec.lower() not in avail_sieges:
                hero_errors.append(f"Recommended siege machine {siege_rec!r} is not available in player's supplied inventory.")

        hs_ok = len(hero_errors) == 0
        checks.append(
            {
                "check_name": "hero_and_siege_availability",
                "passed": hs_ok,
                "severity": "error" if not hs_ok else "info",
                "message": "Hero & Siege references match player inventory." if hs_ok else "; ".join(hero_errors),
            }
        )
        blocking_errors.extend(hero_errors)

        # 5. Route, entry, funnel, spell coordinates validation.
        coord_errors: list[str] = []
        entry = dict(strategy.entry_point_json or {})
        ex, ey = entry.get("x"), entry.get("y")
        if ex is None or ey is None or not (math.isfinite(float(ex)) and math.isfinite(float(ey)) and 0.0 <= float(ex) <= 1.0 and 0.0 <= float(ey) <= 1.0):
            coord_errors.append("Entry point coordinates missing or outside [0.0, 1.0].")

        route = list(strategy.main_route_json or [])
        if len(route) < 2:
            coord_errors.append("main_route must contain at least 2 valid waypoints.")
        for idx, pt in enumerate(route):
            px, py = pt.get("x"), pt.get("y")
            if px is None or py is None or not (math.isfinite(float(px)) and math.isfinite(float(py)) and 0.0 <= float(px) <= 1.0 and 0.0 <= float(py) <= 1.0):
                coord_errors.append(f"main_route waypoint #{idx + 1} has invalid normalized coordinates.")

        for idx, sp in enumerate(strategy.spell_stages_json or []):
            sx, sy = sp.get("target_x"), sp.get("target_y")
            if sx is None or sy is None or not (0.0 <= float(sx) <= 1.0 and 0.0 <= float(sy) <= 1.0):
                coord_errors.append(f"spell_stage #{idx + 1} has coordinates outside [0.0, 1.0].")

        coord_ok = len(coord_errors) == 0
        checks.append(
            {
                "check_name": "route_and_coordinate_bounds",
                "passed": coord_ok,
                "severity": "error" if not coord_ok else "info",
                "message": "All entry, route, and spell coordinates lie within normalized [0.0, 1.0] canvas bounds."
                if coord_ok
                else "; ".join(coord_errors),
            }
        )
        blocking_errors.extend(coord_errors)

        # 6. Detection coordinate sanity & building reference integrity.
        det_ids_in_session = {d.id for d in detections if d.session_id == session_id and d.war_id == war_id}
        confirmed_dets = [
            d for d in detections if d.verification_status == "confirmed" and d.building_class != "unclassified_structure"
        ]
        bad_dets = [
            d.id for d in detections
            if not (0.0 <= d.center_x <= 1.0 and 0.0 <= d.center_y <= 1.0 and d.bbox_w > 0 and d.bbox_h > 0)
        ]
        if bad_dets:
            blocking_errors.append(f"Detections {bad_dets} have invalid normalized geometry.")

        # Check referenced [id] prefixes in threats_addressed.
        ref_errors: list[str] = []
        for entry_str in strategy.threats_addressed_json or []:
            if entry_str.startswith("[") and "]" in entry_str:
                raw_id = entry_str[1:entry_str.index("]")]
                if raw_id.isdigit() and int(raw_id) not in det_ids_in_session:
                    ref_errors.append(f"Strategy references non-existent or cross-session detection id={raw_id}.")
        blocking_errors.extend(ref_errors)
        checks.append(
            {
                "check_name": "building_reference_integrity",
                "passed": not (bad_dets or ref_errors),
                "severity": "error" if (bad_dets or ref_errors) else "info",
                "message": "All referenced detections exist within the active session and have valid geometry."
                if not (bad_dets or ref_errors)
                else "; ".join(ref_errors + ([f"Invalid detection geometry: {bad_dets}"] if bad_dets else [])),
            }
        )

        # 7. Deployment stage ordering consistency.
        stages = list(strategy.deployment_stages_json or [])
        orders = [int(s.get("stage_order", 0)) for s in stages]
        stage_ok = len(stages) >= 2 and orders == sorted(orders) and len(orders) == len(set(orders))
        checks.append(
            {
                "check_name": "deployment_stage_ordering",
                "passed": stage_ok,
                "severity": "error" if not stage_ok else "info",
                "message": f"{len(stages)} monotonically ordered deployment stages verified."
                if stage_ok
                else "Deployment stages are missing, duplicated, or out of order.",
            }
        )
        if not stage_ok:
            blocking_errors.append("Conflicting or empty deployment stages detected.")

        # 8. Trap honesty check.
        bad_trap_claims = [
            f.finding_code for f in red_team_findings if f.trap_classification == "CONFIRMED_TRAP"
        ]
        if bad_trap_claims:
            blocking_errors.append(
                f"Static-image findings {bad_trap_claims} illegally claim CONFIRMED_TRAP."
            )

        # 9. Base completeness & army level completeness (NEEDS_MORE_INFORMATION vs VALID_WITH_WARNINGS).
        if len(confirmed_dets) < 2:
            missing_requirements.append(
                f"Only {len(confirmed_dets)} confirmed building(s) mapped; confirm at least 2 base buildings (including Town Hall or core defenses)."
            )
        missing_levels = [t.get("name") for t in (army.troops_json or []) if t.get("level") is None]
        if missing_levels:
            warnings.append(f"Troop levels unspecified for: {', '.join(str(x) for x in missing_levels[:4])}.")
        if not any(d.building_class == "clan_castle" for d in confirmed_dets):
            warnings.append("Clan Castle not confirmed on map; CC trigger zone remains uncertain.")

        for f in red_team_findings:
            if f.rejects_strategy:
                warnings.append(f"Red Team critical challenge open: {f.finding_code} ({f.mitigation})")

        # 10. Optional MIT Game-Data Town Hall limit cross-check when player_town_hall provided.
        if army.player_town_hall is not None:
            gd_check = get_game_data_registry().validate_army_composition(
                troops=army.troops_json or [],
                spells=army.spells_json or [],
                sieges=army.siege_machines_json or [],
                town_hall=army.player_town_hall,
            )
            gd_warns = list(gd_check.get("town_hall_warnings") or [])
            for w in gd_warns:
                if "exceeds TH" in w:
                    blocking_errors.append(w)
                elif w not in warnings:
                    warnings.append(w)
            checks.append(
                {
                    "check_name": "mit_game_data_th_limits",
                    "passed": not any("exceeds TH" in w for w in gd_warns),
                    "severity": "error" if any("exceeds TH" in w for w in gd_warns) else ("warning" if gd_warns else "info"),
                    "message": (
                        f"Validated against MIT clash-of-clans-data limits for TH{army.player_town_hall}."
                        if not gd_warns
                        else "; ".join(gd_warns)
                    ),
                }
            )

        checks.append(
            {
                "check_name": "base_information_completeness",
                "passed": len(missing_requirements) == 0,
                "severity": "warning" if missing_requirements else "info",
                "message": (
                    f"{len(confirmed_dets)} confirmed buildings available."
                    if not missing_requirements
                    else "; ".join(missing_requirements)
                ),
            }
        )

        if blocking_errors:
            status = "INVALID"
            verdict = "FAIL"
        elif missing_requirements:
            status = "NEEDS_MORE_INFORMATION"
            verdict = "WARNING"
        elif warnings:
            status = "VALID_WITH_WARNINGS"
            verdict = "WARNING"
        else:
            status = "VALID"
            verdict = "PASS"

        return {
            "status": status,
            "verdict": verdict,
            "checks": checks,
            "blocking_errors": blocking_errors,
            "warnings": warnings,
            "missing_requirements": missing_requirements,
            "validator_version": VALIDATOR_VERSION,
        }
