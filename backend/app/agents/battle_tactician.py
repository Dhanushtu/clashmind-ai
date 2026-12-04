"""Battle Tactician Agent: grounded attack planning strictly constrained by user army and confirmed base map."""

from __future__ import annotations

import math
from typing import Any, Sequence

from pydantic import BaseModel, Field

from app.agents.gemini_provider import GeminiStructuredProvider
from app.core.exceptions import LLMProviderError
from app.domain.coc_game_data import get_game_data_registry
from app.domain.coc_mechanics import SPELL_HOUSING_SPACE, TROOP_HOUSING_SPACE
from app.models.visual_lab import ArmyConfiguration, BaseDetection, TacticalStrategy
from app.models.war import EnemyTarget, War


class _GeminiTacticalNarrative(BaseModel):
    rationale_note: str = Field(max_length=500)
    fallback_note: str = Field(max_length=400)


def compute_army_metrics(army: ArmyConfiguration) -> tuple[int, int, list[str]]:
    """Calculate verified troop & spell housing space and flag unrecognized unit names."""
    troop_housing = 0
    spell_housing = 0
    warnings: list[str] = []
    registry = get_game_data_registry()

    for item in army.troops_json or []:
        name = str(item.get("name", "")).strip()
        qty = int(item.get("quantity", 0))
        spec = TROOP_HOUSING_SPACE.get(name.lower())
        if spec is None:
            gd_item = registry.lookup(name, group="troops")
            if gd_item is not None and gd_item.get("housingSpace") is not None:
                troop_housing += int(gd_item["housingSpace"]) * qty
            else:
                warnings.append(f"Unrecognized troop {name!r}: housing space unknown.")
        else:
            troop_housing += spec[0] * qty

    for item in army.spells_json or []:
        name = str(item.get("name", "")).strip()
        qty = int(item.get("quantity", 0))
        cost = SPELL_HOUSING_SPACE.get(name.lower())
        if cost is None:
            gd_spell = registry.lookup(name, group="spells")
            if gd_spell is not None and gd_spell.get("housingSpace") is not None:
                spell_housing += int(gd_spell["housingSpace"]) * qty
            else:
                warnings.append(f"Unrecognized spell {name!r}: spell housing space unknown.")
        else:
            spell_housing += cost * qty

    if army.player_town_hall is not None:
        th_check = registry.validate_army_composition(
            troops=army.troops_json or [],
            spells=army.spells_json or [],
            sieges=army.siege_machines_json or [],
            town_hall=army.player_town_hall,
        )
        for msg in th_check.get("town_hall_warnings", []):
            if msg not in warnings:
                warnings.append(msg)

    return troop_housing, spell_housing, warnings


class BattleTacticianAgent:
    """Generates competing feasible attack strategies from verified inputs without fabricating army assets."""

    def __init__(self, gemini_provider: GeminiStructuredProvider | None = None) -> None:
        self._gemini = gemini_provider or GeminiStructuredProvider()

    @staticmethod
    def _clamp(v: float, lo: float = 0.08, hi: float = 0.92) -> float:
        return round(max(lo, min(hi, float(v))), 4)

    def _classify_army_capabilities(self, army: ArmyConfiguration) -> dict[str, Any]:
        troops = list(army.troops_json or [])
        heroes = list(army.heroes_json or [])
        spells = list(army.spells_json or [])
        sieges = list(army.siege_machines_json or [])

        air_space = 0
        ground_space = 0
        healer_count = 0
        wall_openers = 0
        heavy_tanks = 0

        for t in troops:
            name = str(t.get("name", "")).lower()
            qty = int(t.get("quantity", 0))
            spec = TROOP_HOUSING_SPACE.get(name)
            space = (spec[0] * qty) if spec else 0
            kind = spec[1] if spec else "ground"
            if kind == "air" and name != "healer":
                air_space += space
            elif name == "healer":
                healer_count += qty
            else:
                ground_space += space
            if name in {"root rider", "wall breaker", "super wall breaker"}:
                wall_openers += qty
            if name in {"golem", "ice golem", "yeti", "root rider", "electro titan", "pekka", "lava hound"}:
                heavy_tanks += qty

        hero_names = {
            str(h.get("name", "")).strip()
            for h in heroes
            if h.get("available", True) is not False
        }
        spell_map = {str(s.get("name", "")).strip().lower(): s for s in spells}
        siege_names = [str(s.get("name", "")).strip() for s in sieges]

        for s_name in siege_names:
            if s_name.lower() in {"wall wrecker", "log launcher", "battle drill"}:
                wall_openers += 1
        if "jump" in spell_map or "earthquake" in spell_map:
            wall_openers += 1

        supported: list[str] = []
        if air_space >= 80:
            supported.append("air")
        if healer_count >= 3 and any("queen" in h.lower() for h in hero_names) and (ground_space + air_space) >= 60:
            supported.append("queen_charge")
        if ground_space >= 80 and air_space >= 40:
            supported.append("hybrid")
        if ground_space >= 100 and heavy_tanks >= 1:
            supported.append("smash")
        if ground_space >= 60 and "ground" not in supported:
            supported.append("ground")
        if not supported:
            supported.append("custom_verified")

        pref = (army.strategy_preference or "balanced").lower()
        if pref in supported and pref != "balanced":
            supported.remove(pref)
            supported.insert(0, pref)

        return {
            "supported_archetypes": supported,
            "air_space": air_space,
            "ground_space": ground_space,
            "healer_count": healer_count,
            "wall_openers": wall_openers,
            "heavy_tanks": heavy_tanks,
            "hero_names": hero_names,
            "spell_map": spell_map,
            "siege_names": siege_names,
        }

    def _build_point_toward(
        self, start: tuple[float, float], end: tuple[float, float], frac: float
    ) -> tuple[float, float]:
        return (
            self._clamp(start[0] + (end[0] - start[0]) * frac),
            self._clamp(start[1] + (end[1] - start[1]) * frac),
        )

    def _select_funnel_flanks(self, ex: float, ey: float, cx: float, cy: float) -> dict[str, Any]:
        dx, dy = cx - ex, cy - ey
        length = math.hypot(dx, dy) or 1.0
        px, py = -dy / length, dx / length
        left_start = (self._clamp(ex + px * 0.14), self._clamp(ey + py * 0.14))
        left_end = (self._clamp(ex + px * 0.08 + dx * 0.22), self._clamp(ey + py * 0.08 + dy * 0.22))
        right_start = (self._clamp(ex - px * 0.14), self._clamp(ey - py * 0.14))
        right_end = (self._clamp(ex - px * 0.08 + dx * 0.22), self._clamp(ey - py * 0.08 + dy * 0.22))
        return {
            "left_anchor": {"x": left_start[0], "y": left_start[1], "label": "Left Funnel Side"},
            "right_anchor": {"x": right_start[0], "y": right_start[1], "label": "Right Funnel Side"},
            "arrows": [
                {
                    "from": {"x": left_start[0], "y": left_start[1]},
                    "to": {"x": left_end[0], "y": left_end[1]},
                    "label": "Trim Left Perimeter",
                },
                {
                    "from": {"x": right_start[0], "y": right_start[1]},
                    "to": {"x": right_end[0], "y": right_end[1]},
                    "label": "Trim Right Perimeter",
                },
            ],
            "method": "Clear flank outer buildings first so main army funnels cleanly toward the core vector.",
        }

    def _build_spell_stages(
        self, army: ArmyConfiguration, core_point: tuple[float, float], entry_point: tuple[float, float]
    ) -> list[dict[str, Any]]:
        stages: list[dict[str, Any]] = []
        spells = list(army.spells_json or [])
        mid_point = self._build_point_toward(entry_point, core_point, 0.48)
        early_point = self._build_point_toward(entry_point, core_point, 0.28)
        late_point = self._build_point_toward(entry_point, core_point, 0.78)

        for idx, s in enumerate(spells, start=1):
            name = str(s.get("name", "Spell"))
            qty = int(s.get("quantity", 1))
            low = name.lower()
            if low == "poison":
                pt = mid_point
                window = "Upon Clan Castle trigger / defending hero contact"
                why = "Slow and eliminate defending Clan Castle troops inside core approach."
            elif low in {"lightning", "earthquake"}:
                pt = core_point
                window = "Pre-entry opening window (before main push)"
                why = "Remove or weaken priority high-DPS defense before committing main pack."
            elif low in {"rage", "haste"}:
                pt = core_point if qty == 1 else mid_point
                window = "Main pack entering first major defense cluster"
                why = "Accelerate core breach through heavy splash / single-target defense DPS."
            elif low in {"freeze", "overgrowth", "invisibility"}:
                pt = core_point
                window = "Target Lock / Giga Town Hall or Scattershot-Inferno activation"
                why = "Temporarily suppress top core threat DPS while troops clear compartment."
            elif low in {"healing", "heal"}:
                pt = mid_point
                window = "Sustained splash exposure (Scattershot / Wizard / Bomb Tower)"
                why = "Offset splash damage across pack before Inferno single-target lock."
            elif low == "jump":
                pt = mid_point
                window = "Frontline reaching second-layer walls"
                why = "Prevent troop pathing stall into core compartment."
            else:
                pt = late_point
                window = f"Stage {idx} relative progression"
                why = f"Use supplied {name} along core-to-backend push where value concentrates."

            stages.append(
                {
                    "stage_order": idx,
                    "spell_name": name,
                    "quantity": qty,
                    "timing_window": window,
                    "target_x": pt[0],
                    "target_y": pt[1],
                    "reason": why,
                }
            )
        return stages

    def _missing_info_list(
        self,
        army: ArmyConfiguration,
        detections: Sequence[BaseDetection],
        threat_map: dict[str, Any],
    ) -> list[str]:
        missing = list(threat_map.get("missing_information", []))
        for t in army.troops_json or []:
            if t.get("level") is None:
                missing.append(f"Troop level not supplied for {t.get('name')}.")
        for h in army.heroes_json or []:
            if h.get("level") is None:
                missing.append(f"Hero level not supplied for {h.get('name')}.")
        if not (army.clan_castle_troops_json or []):
            missing.append("Offensive Clan Castle reinforcement troops not supplied.")
        confirmed_th = any(
            d.building_class == "town_hall" and d.verification_status == "confirmed" for d in detections
        )
        if not confirmed_th:
            missing.append("Enemy Town Hall location not confirmed.")
        return list(dict.fromkeys(missing))[:10]

    def _compose_single_strategy(
        self,
        *,
        strategy_code: str,
        name: str,
        archetype: str,
        entry_zone: dict[str, Any],
        alt_entry_zone: dict[str, Any],
        core_target: tuple[float, float],
        core_label: str,
        detections: Sequence[BaseDetection],
        threat_map: dict[str, Any],
        army: ArmyConfiguration,
        caps: dict[str, Any],
        use_llm_enrichment: bool,
        revision_number: int = 1,
    ) -> dict[str, Any]:
        confirmed = [
            d for d in detections if d.verification_status == "confirmed" and d.building_class != "unclassified_structure"
        ]
        ex = float(entry_zone["entry_x"])
        ey = float(entry_zone["entry_y"])
        cx, cy = self._clamp(core_target[0]), self._clamp(core_target[1])

        mid1 = self._build_point_toward((ex, ey), (cx, cy), 0.35)
        mid2 = self._build_point_toward((ex, ey), (cx, cy), 0.72)
        back = self._build_point_toward((ex, ey), (cx, cy), 1.05)

        main_route = [
            {"x": ex, "y": ey, "stage": "Entry", "note": f"Breach from {entry_zone['compass_label']}"},
            {"x": mid1[0], "y": mid1[1], "stage": "Comp 1", "note": "Engage perimeter defenses & trigger CC check"},
            {"x": mid2[0], "y": mid2[1], "stage": "Core Lock", "note": f"Drive into {core_label}"},
            {"x": back[0], "y": back[1], "stage": "Backend", "note": "Clear remaining backend perimeter"},
        ]

        ax, ay = float(alt_entry_zone["entry_x"]), float(alt_entry_zone["entry_y"])
        alt_mid = self._build_point_toward((ax, ay), (cx, cy), 0.55)
        alternative_route = [
            {"x": ax, "y": ay, "stage": "Alt Entry", "note": f"Alternate flank via {alt_entry_zone['compass_label']}"},
            {"x": alt_mid[0], "y": alt_mid[1], "stage": "Alt Core", "note": f"Converge toward {core_label}"},
            {"x": cx, "y": cy, "stage": "Core", "note": "Secure Town Hall / core anchor"},
        ]

        active_heroes = [h for h in (army.heroes_json or []) if h.get("available", True) is not False]
        hero_sequence = []
        for idx, h in enumerate(active_heroes, start=1):
            h_name = str(h.get("name", ""))
            low_h = h_name.lower()
            if "queen" in low_h and archetype == "queen_charge":
                role = "Funnel / Charge Lead"
                pos = self._build_point_toward((ex, ey), (cx, cy), 0.14)
                ability_cond = "Hold Royal Cloak / Mirror until Scattershot or single Inferno lock"
            elif "warden" in low_h:
                role = "Tome / Core Support"
                pos = self._build_point_toward((ex, ey), (cx, cy), 0.10)
                ability_cond = "Activate Eternal Tome / Healing Tome entering Giga TH or core overlap"
            elif "champion" in low_h:
                role = "Backend / Defense Dive"
                pos = self._build_point_toward((ex, ey), (cx, cy), 0.62)
                ability_cond = "Deploy on exposed flank defense cluster; trigger Seeking/Rocket Spear on high HP anchor"
            else:
                role = "Funnel Edge / Core Dive"
                pos = self._build_point_toward((ex, ey), (cx, cy), 0.16)
                ability_cond = "Trigger ability breaking outer wall compartment or clearing king/storage cluster"
            hero_sequence.append(
                {
                    "order": idx,
                    "hero_name": h_name,
                    "level": h.get("level"),
                    "equipment": list(h.get("equipment") or []),
                    "role": role,
                    "deploy_x": pos[0],
                    "deploy_y": pos[1],
                    "timing_window": "After flank funnel anchors stabilize" if idx <= 2 else "As main pack enters core overlap",
                    "ability_condition": ability_cond,
                }
            )

        sieges = list(caps["siege_names"])
        if archetype == "air" and any("blimp" in s.lower() or "slammer" in s.lower() for s in sieges):
            chosen_siege = next(s for s in sieges if "blimp" in s.lower() or "slammer" in s.lower())
        elif archetype in {"smash", "ground", "hybrid"} and any("log" in s.lower() or "wrecker" in s.lower() or "drill" in s.lower() for s in sieges):
            chosen_siege = next(s for s in sieges if "log" in s.lower() or "wrecker" in s.lower() or "drill" in s.lower())
        else:
            chosen_siege = sieges[0] if sieges else "None supplied (no siege available)"

        funnel_plan = self._select_funnel_flanks(ex, ey, cx, cy)
        spell_stages = self._build_spell_stages(army, (cx, cy), (ex, ey))

        deployment_stages = [
            {
                "stage_order": 1,
                "name": "Phase 1 — Funnel Creation",
                "timing_window": "Opening stage (0–first flank clear)",
                "units": [str(t.get("name")) for t in (army.troops_json or [])[:2]],
                "action": f"Clear left/right perimeter flanks around {entry_zone['compass_label']} to prevent outside drift.",
            },
            {
                "stage_order": 2,
                "name": "Phase 2 — Main Core Push",
                "timing_window": "Immediately after flank edge buildings fall",
                "units": [str(t.get("name")) for t in (army.troops_json or [])],
                "action": f"Deploy main pack + {chosen_siege} directly along primary vector toward {core_label}.",
            },
            {
                "stage_order": 3,
                "name": "Phase 3 — Hero & Spell Support",
                "timing_window": "Entering overlapping defensive core",
                "units": [str(h.get("name")) for h in active_heroes],
                "action": "Follow hero deployment order and trigger spells per stage markers (never blind-drop).",
            },
            {
                "stage_order": 4,
                "name": "Phase 4 — Backend Cleanup",
                "timing_window": "Post-core stabilization",
                "units": ["Remaining cleanup units"],
                "action": "Drop reserved edge cleanup troops opposite exhausted compartments.",
            },
        ]

        threats_addressed = [
            f"[{d.id}] {d.label} ({d.building_class} at ({d.center_x:.2f}, {d.center_y:.2f}))"
            for d in confirmed
            if d.building_class in {"town_hall", "eagle_artillery", "scattershot", "inferno_tower", "air_defense", "monolith"}
        ][:8]

        missing_info = self._missing_info_list(army, detections, threat_map)
        known_weaknesses = [
            "Hidden traps (Giant Bombs, Seeking Air Mines, Tornado Trap) cannot be seen in static screenshots.",
        ]
        if archetype in {"smash", "ground"} and caps["wall_openers"] == 0:
            known_weaknesses.append("No wall-opening troop, Jump spell, or wall-breaking Siege supplied for ground pathing.")
        if float(entry_zone.get("estimated_pressure_score", 0.0)) > 15.0:
            known_weaknesses.append("Entry zone faces elevated perimeter defensive pressure.")
        if not (threat_map.get("cc_range", {}) or {}).get("available"):
            known_weaknesses.append("Clan Castle trigger radius unconfirmed; early CC lure timing uncertain.")

        explanations = {
            "why_entry_point": (
                f"Selected {entry_zone['compass_label']} ({ex:.2f}, {ey:.2f}) targeting {core_label}. "
                f"{entry_zone.get('rationale', '')}"
            ),
            "why_army_composition": (
                f"Strictly uses supplied army ({len(army.troops_json or [])} troop groups, "
                f"{len(army.heroes_json or [])} heroes, {len(army.spells_json or [])} spell types, Siege: {chosen_siege}) "
                f"matching {archetype.replace('_', ' ')} capability."
            ),
            "greatest_threats": (
                ", ".join(threats_addressed)
                if threats_addressed
                else "No high-tier confirmed defenses mapped yet; threat prioritization is provisional."
            ),
            "funnel_execution": funnel_plan["method"],
            "fallback_if_path_fails": (
                f"If main vector stalls before {core_label}, hold remaining cleanup/spells and pivot hero reinforcement "
                f"along alternate vector ({alt_entry_zone['compass_label']})."
            ),
            "missing_information": "; ".join(missing_info) if missing_info else "All core inputs supplied.",
        }

        generation_mode = "deterministic_baseline"
        provenance_tag = "DERIVED_RESULT"

        if use_llm_enrichment and self._gemini.is_configured():
            try:
                enrichment = self._gemini.generate_structured(
                    system_instruction=(
                        "You are the ClashMind Battle Tactician. Summarize concise tactical reasoning "
                        "STRICTLY from the verified confirmed buildings and player army provided. Never invent troops or traps."
                    ),
                    prompt=(
                        f"Archetype={archetype}, Entry={entry_zone['compass_label']}, Target={core_label}, "
                        f"Troops={[t.get('name') for t in army.troops_json]}, "
                        f"Threats={threats_addressed}, Weaknesses={known_weaknesses}."
                    ),
                    response_schema=_GeminiTacticalNarrative,
                )
                explanations["why_entry_point"] += f" [Gemini note]: {enrichment.rationale_note}"
                explanations["fallback_if_path_fails"] = enrichment.fallback_note
                generation_mode = "gemini_assisted"
                provenance_tag = "LLM_GENERATED_CLAIM"
            except LLMProviderError as exc:
                known_weaknesses.append(f"Gemini enrichment fallback ({exc.message}); deterministic plan preserved.")

        return {
            "strategy_code": strategy_code,
            "name": name,
            "archetype": archetype,
            "revision_number": revision_number,
            "status": "proposed",
            "generation_mode": generation_mode,
            "provenance_tag": provenance_tag,
            "recommended_army": {
                "troops": list(army.troops_json or []),
                "heroes": list(army.heroes_json or []),
                "spells": list(army.spells_json or []),
                "siege": chosen_siege,
            },
            "entry_point": {
                "x": ex,
                "y": ey,
                "compass": entry_zone["compass_label"],
                "label": f"Entry ({entry_zone['compass_label']})",
            },
            "funnel_plan": funnel_plan,
            "main_route": main_route,
            "alternative_route": alternative_route,
            "hero_sequence": hero_sequence,
            "siege_recommendation": chosen_siege,
            "siege_route": [
                {"x": ex, "y": ey, "stage": "Siege Launch", "note": f"Release {chosen_siege} behind tank/funnel"},
                {"x": cx, "y": cy, "stage": "Siege Target", "note": f"Target {core_label} compartment"},
            ],
            "spell_stages": spell_stages,
            "deployment_stages": deployment_stages,
            "timing_windows": [s["timing_window"] for s in deployment_stages],
            "threats_addressed": threats_addressed,
            "known_weaknesses": known_weaknesses,
            "required_assumptions": [
                "No hidden Tornado Trap / Seeking Air Mine cluster directly on initial tank drop point.",
                "Confirmed building coordinates accurately represent opponent's active war layout.",
            ],
            "supporting_evidence": [
                f"Confirmed detections count: {len(confirmed)}",
                f"Threat map mechanics version: {threat_map.get('mechanics_version', 'unknown')}",
                f"Entry pressure estimate: {entry_zone.get('estimated_pressure_score', 0.0)}",
            ],
            "explanations": explanations,
        }

    def generate_strategies(
        self,
        *,
        detections: Sequence[BaseDetection],
        threat_map: dict[str, Any],
        army: ArmyConfiguration,
        war: War,
        target: EnemyTarget | None,
        max_strategies: int = 3,
        use_llm_enrichment: bool = True,
    ) -> list[dict[str, Any]]:
        """Generate up to max_strategies distinct feasible attack plans from verified base + army."""
        entry_zones = list(threat_map.get("candidate_entry_zones") or [])
        if not entry_zones:
            entry_zones = [
                {
                    "zone_id": "entry_default_1",
                    "compass_label": "South-West (7-8 o'clock)",
                    "entry_x": 0.22,
                    "entry_y": 0.74,
                    "estimated_pressure_score": 0.0,
                    "nearby_defenses": [],
                    "rationale": "Default balanced corner entry when threat map has minimal confirmed defenses.",
                },
                {
                    "zone_id": "entry_default_2",
                    "compass_label": "North-East (1-2 o'clock)",
                    "entry_x": 0.78,
                    "entry_y": 0.24,
                    "estimated_pressure_score": 0.0,
                    "nearby_defenses": [],
                    "rationale": "Opposite corner alternate vector.",
                },
            ]

        confirmed = [
            d for d in detections if d.verification_status == "confirmed" and d.building_class != "unclassified_structure"
        ]
        th = next((d for d in confirmed if d.building_class == "town_hall"), None)
        eagle = next((d for d in confirmed if d.building_class == "eagle_artillery"), None)
        core_point = (th.center_x, th.center_y) if th else (0.50, 0.48)
        core_label = th.label if th else "Village Center"

        caps = self._classify_army_capabilities(army)
        archetypes = caps["supported_archetypes"]
        primary_arch = archetypes[0]
        secondary_arch = archetypes[1] if len(archetypes) > 1 else primary_arch

        low_pressure_entry = entry_zones[0]
        # Find an entry closer to Town Hall or Eagle (or second distinct sector >= 0.35 away).
        opposite_entry = next(
            (
                z
                for z in entry_zones[1:]
                if math.hypot(
                    float(z["entry_x"]) - float(low_pressure_entry["entry_x"]),
                    float(z["entry_y"]) - float(low_pressure_entry["entry_y"]),
                )
                >= 0.35
            ),
            entry_zones[-1],
        )
        # Third angle prioritizing direct Eagle / TH side.
        anchor_building = eagle or th
        if anchor_building is not None:
            anchor_sorted = sorted(
                entry_zones,
                key=lambda z: math.hypot(
                    float(z["entry_x"]) - anchor_building.center_x,
                    float(z["entry_y"]) - anchor_building.center_y,
                ),
            )
            direct_entry = anchor_sorted[0]
        else:
            direct_entry = entry_zones[min(1, len(entry_zones) - 1)]

        specs: list[tuple[str, str, str, dict[str, Any], dict[str, Any], tuple[float, float], str]] = [
            (
                "strat_alpha_low_pressure",
                f"Plan A — Low-Pressure {primary_arch.replace('_', ' ').title()} Funnel",
                primary_arch,
                low_pressure_entry,
                opposite_entry,
                core_point,
                core_label,
            ),
            (
                "strat_beta_direct_threat",
                f"Plan B — Opposite/Direct Core ({secondary_arch.replace('_', ' ').title()})",
                secondary_arch,
                opposite_entry,
                low_pressure_entry,
                (eagle.center_x, eagle.center_y) if eagle else core_point,
                eagle.label if eagle else core_label,
            ),
        ]
        if max_strategies >= 3 and len(entry_zones) >= 3:
            specs.append(
                (
                    "strat_gamma_anchor_snipe",
                    f"Plan C — Direct Threat Anchor Dive ({primary_arch.replace('_', ' ').title()})",
                    primary_arch,
                    direct_entry,
                    opposite_entry,
                    core_point,
                    core_label,
                )
            )

        out: list[dict[str, Any]] = []
        for s_code, s_name, s_arch, e_zone, alt_zone, c_pt, c_lbl in specs[:max_strategies]:
            out.append(
                self._compose_single_strategy(
                    strategy_code=s_code,
                    name=s_name,
                    archetype=s_arch,
                    entry_zone=e_zone,
                    alt_entry_zone=alt_zone,
                    core_target=c_pt,
                    core_label=c_lbl,
                    detections=detections,
                    threat_map=threat_map,
                    army=army,
                    caps=caps,
                    use_llm_enrichment=use_llm_enrichment,
                )
            )
        return out

    def revise_strategy_from_feedback(
        self,
        *,
        strategy: TacticalStrategy,
        threat_map: dict[str, Any],
        corrections: list[str],
    ) -> dict[str, Any]:
        """Deterministically revise entry/funnel/weaknesses in response to Red Team & Critic feedback."""
        entry_zones = list(threat_map.get("candidate_entry_zones") or [])
        cur_entry = dict(strategy.entry_point_json or {"x": 0.25, "y": 0.72, "compass": "SW"})
        # Advance across distinct entry sectors deterministically without ping-ponging across revisions.
        distinct_zones = [
            z
            for z in entry_zones
            if math.hypot(
                float(z["entry_x"]) - float(cur_entry.get("x", 0.5)),
                float(z["entry_y"]) - float(cur_entry.get("y", 0.5)),
            )
            > 0.20
        ]
        if distinct_zones:
            pick_idx = min(len(distinct_zones) - 1, max(0, strategy.revision_number - 1))
            safe_zone = distinct_zones[pick_idx]
        else:
            safe_zone = entry_zones[0] if entry_zones else None
        new_entry = (
            {
                "x": safe_zone["entry_x"],
                "y": safe_zone["entry_y"],
                "compass": safe_zone["compass_label"],
                "label": f"Revised Entry ({safe_zone['compass_label']})",
            }
            if safe_zone is not None
            else cur_entry
        )

        # Recompute route toward old final core point.
        old_route = list(strategy.main_route_json or [])
        core_pt = (
            (float(old_route[-2]["x"]), float(old_route[-2]["y"]))
            if len(old_route) >= 2
            else (0.50, 0.48)
        )
        ex, ey = float(new_entry["x"]), float(new_entry["y"])
        mid = self._build_point_toward((ex, ey), core_pt, 0.5)
        revised_route = [
            {"x": ex, "y": ey, "stage": "Revised Entry", "note": "Adjusted entry vector after Red Team / Critic review"},
            {"x": mid[0], "y": mid[1], "stage": "Safe Mid", "note": "Mitigated overlap traversal"},
            {"x": core_pt[0], "y": core_pt[1], "stage": "Core Lock", "note": "Primary objective compartment"},
        ]

        revised_stages = [dict(st) for st in (strategy.deployment_stages_json or [])]
        if revised_stages:
            revised_stages[0]["action"] = (
                f"Clear left/right perimeter flanks around {new_entry.get('compass', 'revised entry')} "
                "to prevent outside drift."
            )

        revised_spells = []
        mid_pt = self._build_point_toward((ex, ey), core_pt, 0.48)
        for sp in strategy.spell_stages_json or []:
            sp_copy = dict(sp)
            if str(sp_copy.get("spell_name", "")).lower() in {"poison", "healing", "heal", "jump"}:
                sp_copy["target_x"] = mid_pt[0]
                sp_copy["target_y"] = mid_pt[1]
            revised_spells.append(sp_copy)

        explanations = dict(strategy.explanations_json or {})
        explanations["why_entry_point"] = (
            f"Revised to {new_entry.get('compass')} addressing Critic/Red Team feedback: "
            + ("; ".join(corrections[:3]) if corrections else "risk mitigation update.")
        )

        return {
            "strategy_code": f"{strategy.strategy_code}_rev{strategy.revision_number + 1}",
            "name": f"{strategy.name} (Rev {strategy.revision_number + 1})",
            "archetype": strategy.archetype,
            "revision_number": strategy.revision_number + 1,
            "status": "revised",
            "generation_mode": strategy.generation_mode,
            "provenance_tag": strategy.provenance_tag,
            "recommended_army": dict(strategy.recommended_army_json or {}),
            "entry_point": new_entry,
            "funnel_plan": self._select_funnel_flanks(ex, ey, core_pt[0], core_pt[1]),
            "main_route": revised_route,
            "alternative_route": list(strategy.alternative_route_json or []),
            "hero_sequence": list(strategy.hero_sequence_json or []),
            "siege_recommendation": strategy.siege_recommendation,
            "spell_stages": revised_spells,
            "deployment_stages": revised_stages,
            "timing_windows": list(strategy.timing_windows_json or []),
            "threats_addressed": list(strategy.threats_addressed_json or []),
            "known_weaknesses": list(
                dict.fromkeys(list(strategy.known_weaknesses_json or []) + [f"Revision addressed: {c}" for c in corrections[:2]])
            ),
            "required_assumptions": list(strategy.required_assumptions_json or []),
            "supporting_evidence": list(strategy.supporting_evidence_json or [])
            + ["Revised deterministically following Critic & Red Team audit."],
            "explanations": explanations,
        }
