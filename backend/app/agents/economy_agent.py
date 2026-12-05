"""Economy Agent: deterministic Village Builder, Lab, Hero, Resource, and Magic Item Planner."""

from __future__ import annotations

import math
from typing import Any, Sequence

from app.agents.gemini_provider import GeminiStructuredProvider
from app.core.exceptions import LLMProviderError
from app.domain.coc_game_data import get_game_data_registry
from app.models.village_progression import (
    ProgressionPlanSnapshot,
    VillageProfile,
    VillageUpgradeItem,
)
from app.schemas.village_progression import (
    AgentExecutionRecord,
    BuilderSlotAllocation,
    HeroRecommendation,
    LabRecommendation,
    MagicItemRecommendation,
    MemoryPatternSummary,
    ResourceShortfallSummary,
    SevenDayBlueprintDay,
    VillageCompletenessStatus,
)
from pydantic import BaseModel, Field

PRIORITY_SCORE: dict[str, int] = {
    "critical": 40,
    "high": 30,
    "medium": 20,
    "low": 10,
}

GOAL_CATEGORY_WEIGHTS: dict[str, dict[str, int]] = {
    "balanced": {"army": 25, "economy": 22, "hero": 20, "defense": 16, "siege": 15, "wall": 6},
    "war_ready": {"army": 32, "hero": 28, "siege": 22, "defense": 14, "economy": 12, "wall": 4},
    "strategic_rush": {"army": 30, "economy": 28, "hero": 18, "siege": 16, "defense": 8, "wall": 2},
    "hero_max": {"hero": 36, "army": 24, "economy": 22, "defense": 10, "siege": 12, "wall": 2},
    "th_push": {"army": 28, "defense": 24, "economy": 20, "hero": 18, "siege": 14, "wall": 8},
}


class _GeminiEconomyNarrative(BaseModel):
    executive_note: str = Field(max_length=500)


def compute_village_completeness(profile: VillageProfile) -> VillageCompletenessStatus:
    """Assess whether enough verified user data exists to plan accurately."""
    missing: list[str] = []
    warnings: list[str] = []

    if profile.lab_level is None:
        missing.append("lab_level")
    if profile.gold is None:
        missing.append("gold")
    if profile.elixir is None:
        missing.append("elixir")
    if profile.dark_elixir is None and profile.town_hall >= 7:
        missing.append("dark_elixir")
    if not (profile.hero_levels_json or {}) and profile.town_hall >= 7:
        missing.append("hero_levels")
    if not (profile.troop_levels_json or {}):
        missing.append("troop_levels")
    if not (profile.preferred_army or "").strip():
        missing.append("preferred_army")

    # Builder occupancy validation from profile assignments
    busy_slots: set[int] = set()
    for assignment in profile.builder_assignments_json or []:
        slot = int(assignment.get("builder_slot", 0))
        if 1 <= slot <= profile.builders_total:
            busy_slots.add(slot)
        if assignment.get("remaining_hours") is None:
            warnings.append(
                f"Active builder slot {slot} ({assignment.get('task_name', 'task')}) has no remaining timer."
            )

    total_checks = 7 if profile.town_hall >= 7 else 5
    completed_checks = max(0, total_checks - len(missing))
    completeness_pct = int(round((completed_checks / total_checks) * 100))

    if missing:
        warnings.append(
            "Village setup is partial ("
            + ", ".join(missing)
            + " not provided); ClashMind will never invent missing levels or resource totals."
        )

    return VillageCompletenessStatus(
        is_complete_for_planning=len(missing) <= 2,
        completeness_pct=completeness_pct,
        available_builders_count=max(0, profile.builders_total - len(busy_slots)),
        busy_builders_count=len(busy_slots),
        missing_fields=missing,
        warnings=warnings,
    )


class EconomyAgent:
    """Deterministic Village Economy, Builder Scheduler, Lab, Hero, and Magic Item planner."""

    def __init__(self, gemini_provider: GeminiStructuredProvider | None = None) -> None:
        self._gemini = gemini_provider or GeminiStructuredProvider()

    def build_progression_plan(
        self,
        profile: VillageProfile,
        upgrade_items: Sequence[VillageUpgradeItem],
        *,
        patterns: MemoryPatternSummary | None = None,
        war_context: dict[str, Any] | None = None,
        use_llm_enrichment: bool = False,
    ) -> tuple[ProgressionPlanSnapshot, AgentExecutionRecord]:
        """Generate a complete conflict-free ProgressionPlanSnapshot strictly from verified inputs."""
        completeness = compute_village_completeness(profile)
        warnings: list[str] = list(completeness.warnings)
        explanations: list[str] = []
        is_provisional = bool(completeness.missing_fields)

        # Separate active vs queued items
        in_progress_items = [u for u in upgrade_items if u.status == "in_progress"]
        queued_items = [u for u in upgrade_items if u.status == "queued"]

        # 1. Initialize Builder Slots (strictly conflict-free: 1 active task per slot max)
        slot_state: dict[int, dict[str, Any]] = {
            slot: {
                "builder_slot": slot,
                "current_task": None,
                "current_remaining_hours": None,
                "assigned_upgrades": [],
                "idle_until_hour": 0.0,
                "is_provisional": False,
                "notes": [],
            }
            for slot in range(1, profile.builders_total + 1)
        }

        for active in profile.builder_assignments_json or []:
            slot = int(active.get("builder_slot", 0))
            if slot not in slot_state:
                continue
            rem = active.get("remaining_hours")
            rem_f = float(rem) if rem is not None else None
            slot_state[slot]["current_task"] = str(active.get("task_name", "Occupied"))
            slot_state[slot]["current_remaining_hours"] = rem_f
            slot_state[slot]["idle_until_hour"] = rem_f if rem_f is not None else 0.0
            if rem_f is None:
                slot_state[slot]["is_provisional"] = True
                slot_state[slot]["notes"].append("Remaining timer unknown; treated as provisional.")
                is_provisional = True

        # Overlay in-progress builder upgrade items if slot wasn't already recorded in profile assignments
        for item in in_progress_items:
            if item.category == "lab" and item.builder_slot is None:
                continue
            if item.builder_slot is not None and item.builder_slot in slot_state:
                slot_info = slot_state[item.builder_slot]
                if slot_info["current_task"] is None:
                    slot_info["current_task"] = item.name
                    slot_info["current_remaining_hours"] = item.duration_hours
                    slot_info["idle_until_hour"] = float(item.duration_hours or 0.0)
                    if item.duration_hours is None:
                        slot_info["is_provisional"] = True
                        is_provisional = True

        # 2. Schedule Queued Builder Upgrades (non-lab items) without overlap
        goal_weights = GOAL_CATEGORY_WEIGHTS.get(profile.progression_goal, GOAL_CATEGORY_WEIGHTS["balanced"])
        builder_queue = [u for u in queued_items if u.category != "lab"]

        def _score_builder_item(item: VillageUpgradeItem) -> tuple[int, float, int]:
            prio = PRIORITY_SCORE.get(item.priority, 10)
            cat = goal_weights.get(item.category, 10)
            # Prefer shorter items slightly when priority & category tie so bottlenecks clear earlier
            dur = float(item.duration_hours) if item.duration_hours is not None else 9999.0
            return (-(prio + cat), dur, item.id)

        builder_queue_sorted = sorted(builder_queue, key=_score_builder_item)

        if not builder_queue_sorted:
            warnings.append(
                "No queued builder upgrades recorded yet. Add defense/hero/army/economy upgrades to schedule builders."
            )
            is_provisional = True

        for item in builder_queue_sorted:
            target_slot = (
                item.builder_slot
                if item.builder_slot is not None and item.builder_slot in slot_state
                else min(slot_state.keys(), key=lambda s: (slot_state[s]["idle_until_hour"], s))
            )
            st = slot_state[target_slot]
            start_hr = float(st["idle_until_hour"])
            known_duration = item.duration_hours is not None
            dur_hrs = float(item.duration_hours) if known_duration else 24.0
            if not known_duration:
                st["is_provisional"] = True
                is_provisional = True
            end_hr = round(start_hr + dur_hrs, 2)
            st["idle_until_hour"] = end_hr
            st["assigned_upgrades"].append(
                {
                    "upgrade_id": item.id,
                    "name": item.name,
                    "category": item.category,
                    "priority": item.priority,
                    "start_hour": round(start_hr, 2),
                    "end_hour": end_hr if known_duration else None,
                    "duration_hours": item.duration_hours,
                    "resource_type": item.resource_type,
                    "resource_cost": item.resource_cost,
                    "is_provisional_timing": not known_duration,
                }
            )

        builder_schedule: list[BuilderSlotAllocation] = []
        for slot_idx in sorted(slot_state.keys()):
            st = slot_state[slot_idx]
            note_parts = list(st["notes"])
            if st["current_task"] is None and not st["assigned_upgrades"]:
                note_parts.append("Builder currently idle and no queued upgrade assigned.")
            elif st["assigned_upgrades"]:
                note_parts.append(
                    f"Sequential non-overlapping schedule for {len(st['assigned_upgrades'])} upgrade(s)."
                )
            builder_schedule.append(
                BuilderSlotAllocation(
                    builder_slot=slot_idx,
                    current_task=st["current_task"],
                    current_remaining_hours=st["current_remaining_hours"],
                    assigned_upgrades=st["assigned_upgrades"],
                    idle_until_hour=round(float(st["idle_until_hour"]), 2),
                    is_provisional=bool(st["is_provisional"]),
                    note=" ".join(note_parts) or "Available immediately.",
                )
            )

        # 3. Laboratory Planning
        preferred_terms: list[str] = []
        if profile.preferred_army:
            preferred_terms.extend(
                [tok.strip().lower() for tok in profile.preferred_army.replace(",", " ").split() if len(tok.strip()) >= 3]
            )
        if patterns and patterns.inferred_preferred_armies:
            for army_str in patterns.inferred_preferred_armies:
                preferred_terms.extend(
                    [tok.strip().lower() for tok in army_str.replace(",", " ").split() if len(tok.strip()) >= 3]
                )

        lab_items = [u for u in queued_items if u.category == "lab" or u.category == "siege"]
        lab_recs: list[LabRecommendation] = []
        if profile.current_research_json:
            cur_res = profile.current_research_json
            cur_rem = cur_res.get("remaining_hours")
            lab_recs.append(
                LabRecommendation(
                    upgrade_name=str(cur_res.get("name", "Active Research")),
                    category=str(cur_res.get("category", "troop")),
                    priority="critical",
                    rationale=(
                        "Currently active in Laboratory"
                        + (f" ({cur_rem}h remaining)." if cur_rem is not None else " (remaining hours not provided).")
                    ),
                    status="in_progress",
                    duration_hours=float(cur_rem) if cur_rem is not None else None,
                    is_provisional=cur_rem is None,
                )
            )
            if cur_rem is None:
                is_provisional = True

        def _lab_sort_key(item: VillageUpgradeItem) -> tuple[int, int, int]:
            name_low = item.name.lower()
            matches_preferred = 1 if any(term in name_low for term in preferred_terms) else 0
            return (-matches_preferred, -PRIORITY_SCORE.get(item.priority, 10), item.id)

        for item in sorted(lab_items, key=_lab_sort_key):
            name_low = item.name.lower()
            matches_pref = any(term in name_low for term in preferred_terms)
            rationale = (
                f"Directly strengthens preferred army ({profile.preferred_army})."
                if matches_pref and profile.preferred_army
                else (
                    "Supports memory-inferred army composition."
                    if matches_pref
                    else f"Queued Lab item at priority={item.priority}"
                    + (f" (note: not explicitly in preferred army '{profile.preferred_army}')." if profile.preferred_army else ".")
                )
            )
            lab_recs.append(
                LabRecommendation(
                    upgrade_name=item.name,
                    category=item.category,
                    priority=item.priority,
                    rationale=rationale,
                    status=item.status,
                    duration_hours=item.duration_hours,
                    resource_cost=item.resource_cost,
                    resource_type=item.resource_type,
                    is_provisional=item.duration_hours is None or item.resource_cost is None,
                )
            )
            if item.duration_hours is None or item.resource_cost is None:
                is_provisional = True

        if not lab_recs:
            warnings.append(
                "No Laboratory upgrades queued or active; add Lab troop/spell upgrades aligned with your primary army."
            )

        # 4. Hero Progression & War Risk Evaluation
        hero_recs: list[HeroRecommendation] = []
        active_remaining_attacks = int((war_context or {}).get("total_remaining_attacks", 0))
        linked_player_attacks = (war_context or {}).get("linked_player_remaining_attacks")
        war_heroes_needed = set(
            str(h).lower() for h in ((war_context or {}).get("active_strategy_heroes") or [])
        )

        queued_or_active_heroes = [u for u in upgrade_items if u.category == "hero" and u.status != "completed"]
        hero_map = dict(profile.hero_levels_json or {})
        hero_names_seen: set[str] = set()

        for h_item in queued_or_active_heroes:
            h_low = h_item.name.lower()
            hero_names_seen.add(h_low)
            cur_lvl = next((v for k, v in hero_map.items() if k.lower() == h_low), h_item.from_level)
            in_active_war_plan = h_low in war_heroes_needed or any(h_low in wh for wh in war_heroes_needed)
            has_war_attacks_left = (
                (linked_player_attacks is not None and int(linked_player_attacks) > 0)
                or (active_remaining_attacks > 0 and linked_player_attacks is None)
            )
            if in_active_war_plan or (linked_player_attacks is not None and int(linked_player_attacks) > 0):
                risk = "high"
                rationale = (
                    f"{h_item.name} is {h_item.status} for upgrade while active war offense still requires heroes "
                    f"(remaining attacks / Module 2 strategy hero dependency)."
                )
            elif has_war_attacks_left:
                risk = "moderate"
                rationale = f"Active war has {active_remaining_attacks} remaining raid(s); confirm hero uptime before starting timer."
            else:
                risk = "none"
                rationale = "No active war attack conflict detected; safe progression window for hero upgrade."

            hero_recs.append(
                HeroRecommendation.model_validate(
                    {
                        "hero_name": h_item.name,
                        "current_level": cur_lvl,
                        "action": f"{h_item.status.replace('_', ' ').title()} -> target level {h_item.to_level or '?'}",
                        "war_conflict_risk": risk,
                        "rationale": rationale,
                    }
                )
            )

        for hero_name, lvl in hero_map.items():
            if hero_name.lower() in hero_names_seen:
                continue
            hero_recs.append(
                HeroRecommendation(
                    hero_name=hero_name,
                    current_level=lvl,
                    action="War-ready / No upgrade currently queued",
                    war_conflict_risk="none",
                    rationale="Available for War attacks; queue during non-war window or cover with Book of Heroes.",
                )
            )

        if not hero_recs and profile.town_hall >= 7:
            warnings.append("Hero levels were not entered; add Hero levels to track War uptime vs upgrades.")

        # 5. Resource Totals & Shortfall Tracking (never invent costs or reserves)
        queued_gold = sum(
            int(u.resource_cost)
            for u in queued_items
            if u.resource_type == "gold" and u.resource_cost is not None
        )
        queued_elixir = sum(
            int(u.resource_cost)
            for u in queued_items
            if u.resource_type == "elixir" and u.resource_cost is not None
        )
        queued_de = sum(
            int(u.resource_cost)
            for u in queued_items
            if u.resource_type == "dark_elixir" and u.resource_cost is not None
        )
        unknown_cost_count = sum(
            1
            for u in queued_items
            if u.resource_type == "unknown" or (u.resource_type != "none" and u.resource_cost is None)
        )

        gold_shortfall = (
            max(0, queued_gold - profile.gold) if profile.gold is not None else None
        )
        elixir_shortfall = (
            max(0, queued_elixir - profile.elixir) if profile.elixir is not None else None
        )
        de_shortfall = (
            max(0, queued_de - profile.dark_elixir) if profile.dark_elixir is not None else None
        )

        resource_notes: list[str] = []
        if profile.gold is None or profile.elixir is None:
            resource_notes.append(
                "One or more current storage amounts (Gold/Elixir/Dark Elixir) were omitted; shortfalls for omitted resources remain uncalculated."
            )
            is_provisional = True
        if unknown_cost_count > 0:
            resource_notes.append(
                f"{unknown_cost_count} queued upgrade(s) omit verified resource costs; exact cost totals exclude those items."
            )
            is_provisional = True
        if gold_shortfall and gold_shortfall > 0:
            resource_notes.append(f"Gold deficit for current queue: {gold_shortfall:,} Gold.")
        if elixir_shortfall and elixir_shortfall > 0:
            resource_notes.append(f"Elixir deficit for current queue: {elixir_shortfall:,} Elixir.")
        if de_shortfall and de_shortfall > 0:
            resource_notes.append(f"Dark Elixir deficit for current queue: {de_shortfall:,} Dark Elixir.")
        if not resource_notes:
            resource_notes.append("Entered resources cover all known queued upgrade costs.")

        resource_analysis = ResourceShortfallSummary(
            gold_available=profile.gold,
            elixir_available=profile.elixir,
            dark_elixir_available=profile.dark_elixir,
            gems_available=profile.gems,
            queued_gold_cost=queued_gold,
            queued_elixir_cost=queued_elixir,
            queued_dark_elixir_cost=queued_de,
            gold_shortfall=gold_shortfall,
            elixir_shortfall=elixir_shortfall,
            dark_elixir_shortfall=de_shortfall,
            unknown_cost_item_count=unknown_cost_count,
            resource_notes=resource_notes,
        )

        # 6. Magic Items — STRICTLY evaluate ONLY owned items (owned_count > 0)
        magic_recs: list[MagicItemRecommendation] = []
        owned_items = {k: v for k, v in (profile.magic_items_json or {}).items() if int(v) > 0}
        longest_building = max(
            [u for u in queued_items if u.category in ("defense", "army", "economy", "siege")],
            key=lambda u: float(u.duration_hours or -1),
            default=None,
        )
        longest_hero = max(
            [u for u in upgrade_items if u.category == "hero" and u.status != "completed"],
            key=lambda u: float(u.duration_hours or -1),
            default=None,
        )
        longest_lab = max(
            [u for u in queued_items if u.category == "lab"],
            key=lambda u: float(u.duration_hours or -1),
            default=None,
        )

        for item_name, count in sorted(owned_items.items()):
            low = item_name.lower()
            if "hero" in low:
                target = longest_hero.name if longest_hero else None
                any_hero_war_risk = any(h.war_conflict_risk in ("high", "moderate") for h in hero_recs)
                if longest_hero and (any_hero_war_risk or (longest_hero.duration_hours or 0) >= 72):
                    verdict = "USE_NOW"
                    opp = (
                        f"High value: removes hero downtime on {longest_hero.name} "
                        + ("and avoids active War conflict." if any_hero_war_risk else f"({longest_hero.duration_hours}h saved).")
                    )
                elif longest_hero and longest_hero.duration_hours is None:
                    verdict = "HOLD_MISSING_TIMER_INFO"
                    opp = "Confirm exact hero upgrade timer before spending owned Book/Hammer."
                else:
                    verdict = "SAVE_FOR_HIGH_VALUE"
                    opp = "Save for longer 5d+ Hero upgrades or Clan War League uptime."
            elif "fighting" in low or "spell" in low or "research" in low:
                target = longest_lab.name if longest_lab else None
                if longest_lab and (longest_lab.duration_hours or 0) >= 96:
                    verdict = "USE_NOW"
                    opp = f"Lab bottleneck item: clears {longest_lab.duration_hours}h research queue on {longest_lab.name}."
                elif longest_lab and longest_lab.duration_hours is None:
                    verdict = "HOLD_MISSING_TIMER_INFO"
                    opp = "Lab research duration omitted; verify hours saved before spending Book/Potion."
                else:
                    verdict = "SAVE_FOR_HIGH_VALUE"
                    opp = "Save for high-level war-army troop/spell research (>= 4 days)."
            elif "building" in low or "everything" in low:
                target = longest_building.name if longest_building else None
                if longest_building and (longest_building.duration_hours or 0) >= 120:
                    verdict = "USE_NOW"
                    opp = f"Unlocks key {longest_building.category} upgrade ({longest_building.name}) saving {longest_building.duration_hours}h."
                else:
                    verdict = "SAVE_FOR_HIGH_VALUE"
                    opp = "Hold for flagship Clan Castle / Laboratory / key offense capacity upgrades (>= 5 days)."
            elif "builder potion" in low:
                target = f"{len(slot_state)} Builders"
                if completeness.busy_builders_count >= max(3, profile.builders_total - 1):
                    verdict = "USE_NOW"
                    opp = f"{completeness.busy_builders_count} builders busy simultaneously yields maximum potion acceleration."
                else:
                    verdict = "SAVE_FOR_HIGH_VALUE"
                    opp = "Wait until most builder slots are occupied simultaneously to multiply potion efficiency."
            else:
                target = None
                verdict = "SAVE_FOR_HIGH_VALUE"
                opp = f"Owned item ({count}x); apply when upgrade timers and storage limits maximize value."

            gd_magic = get_game_data_registry().lookup_magic_item(item_name)
            if gd_magic is not None and gd_magic.get("maxStack") is not None:
                opp = f"{opp} [MIT GameData cap: {gd_magic['maxStack']}]"

            magic_recs.append(
                MagicItemRecommendation.model_validate(
                    {
                        "item_name": item_name,
                        "owned_count": int(count),
                        "verdict": verdict,
                        "target_upgrade": target,
                        "opportunity_cost_note": opp,
                    }
                )
            )

        # 7. Deterministic 7-Day Blueprint derived strictly from computed schedules
        seven_day: list[SevenDayBlueprintDay] = []
        for day_num in range(1, 8):
            day_start_hr = (day_num - 1) * 24.0
            day_end_hr = day_num * 24.0
            actions: list[str] = []
            day_missing: list[str] = []
            day_prov = is_provisional

            for alloc in builder_schedule:
                if (
                    alloc.current_task
                    and alloc.current_remaining_hours is not None
                    and day_start_hr < alloc.current_remaining_hours <= day_end_hr
                ):
                    actions.append(
                        f"B{alloc.builder_slot}: Finish {alloc.current_task} (~{alloc.current_remaining_hours:.1f}h)"
                    )
                for upg in alloc.assigned_upgrades:
                    s_hr = float(upg["start_hour"])
                    if day_start_hr <= s_hr < day_end_hr:
                        dur_tag = (
                            f"{upg['duration_hours']}h"
                            if upg.get("duration_hours") is not None
                            else "duration provisional"
                        )
                        actions.append(
                            f"B{alloc.builder_slot}: Start {upg['name']} ({upg['priority']}, {dur_tag})"
                        )
                        if upg.get("is_provisional_timing"):
                            day_prov = True
                            day_missing.append(f"Duration missing for {upg['name']}")

            if day_num == 1 and not actions:
                actions.append(
                    "Assign idle builders based on your priority queue or enter active timers to track openings."
                )
            elif not actions:
                actions.append("Continue active builder timers; raid/farm resources for next opening.")

            # Lab milestone check
            lab_action = "Maintain active Laboratory research"
            if day_num == 1 and lab_recs:
                first_lab = lab_recs[0]
                lab_action = f"{first_lab.upgrade_name} ({first_lab.status})"
            elif profile.current_research_json and profile.current_research_json.get("remaining_hours") is not None:
                cur_hr = float(profile.current_research_json["remaining_hours"])
                if day_start_hr < cur_hr <= day_end_hr and len(lab_recs) > 1:
                    lab_action = f"Queue next priority Lab research: {lab_recs[1].upgrade_name}"

            # Resource note for day
            res_msg = "Check farming target before next builder finishes."
            if day_num == 1 and (gold_shortfall or elixir_shortfall or de_shortfall):
                parts = []
                if gold_shortfall:
                    parts.append(f"Gold -{gold_shortfall:,}")
                if elixir_shortfall:
                    parts.append(f"Elixir -{elixir_shortfall:,}")
                if de_shortfall:
                    parts.append(f"DE -{de_shortfall:,}")
                res_msg = "Deficits against current reserves: " + ", ".join(parts)

            if completeness.missing_fields and day_num == 1:
                day_missing.extend([f"Missing {f}" for f in completeness.missing_fields[:3]])

            focus = (
                "Launch Priority Schedule & Clear Conflicts"
                if day_num == 1
                else (
                    "Mid-Week Lab & Builder Hand-Off"
                    if day_num in (3, 4)
                    else ("Weekend War Check & Next Cycle Prep" if day_num == 7 else "Steady Farming & Timer Progression")
                )
            )
            seven_day.append(
                SevenDayBlueprintDay(
                    day_number=day_num,
                    focus=focus,
                    builder_actions=actions,
                    lab_action=lab_action,
                    resource_expectation=res_msg,
                    is_provisional=day_prov,
                    missing_inputs=day_missing,
                )
            )

        # Build concise explanations
        explanations.append(
            f"Builder allocation respects {profile.builders_total} total builder slots ({completeness.available_builders_count} idle, {completeness.busy_builders_count} occupied) with strictly sequential non-overlapping intervals."
        )
        explanations.append(
            f"Priority scoring reflects progression goal '{profile.progression_goal}'"
            + (f" and preferred army '{profile.preferred_army}'." if profile.preferred_army else ".")
        )
        explanations.append(
            f"Magic Item advisor evaluated {len(owned_items)} owned item type(s); unowned Magic Items are strictly excluded."
        )
        if is_provisional:
            explanations.append(
                "Plan marked PROVISIONAL because some timers, resource balances, or upgrade costs were omitted."
            )

        planning_mode = "deterministic_economy_engine"
        summary = (
            f"TH{profile.town_hall} Economy Plan ({profile.progression_goal}): "
            f"{len(builder_queue_sorted)} queued builder upgrade(s) across {profile.builders_total} slots, "
            f"{len(lab_recs)} lab recommendation(s), {len(magic_recs)} owned Magic Item evaluation(s)."
        )

        if use_llm_enrichment and self._gemini.is_configured():
            try:
                narrative = self._gemini.generate_structured(
                    system_instruction=(
                        "You are the ClashMind Economy Agent. Write a concise summary sentence STRICTLY "
                        "matching the verified builder count, shortfalls, and provisional status provided. "
                        "Never invent levels, upgrade times, or unowned Magic Items."
                    ),
                    prompt=(
                        f"TH={profile.town_hall}, Builders={profile.builders_total}, "
                        f"Provisional={is_provisional}, Shortfalls=G:{gold_shortfall}/E:{elixir_shortfall}/DE:{de_shortfall}, "
                        f"Summary={summary}"
                    ),
                    response_schema=_GeminiEconomyNarrative,
                )
                summary = narrative.executive_note
                planning_mode = "hybrid_gemini_enriched"
            except LLMProviderError as exc:
                warnings.append(f"Gemini enrichment fallback ({exc.message}); deterministic plan preserved.")

        snapshot = ProgressionPlanSnapshot(
            profile_id=profile.id,
            war_id=profile.war_id,
            planning_mode=planning_mode,
            is_provisional=is_provisional,
            economy_summary=summary,
            builder_schedule_json=[b.model_dump(mode="json") for b in builder_schedule],
            lab_recommendations_json=[l.model_dump(mode="json") for l in lab_recs],
            hero_recommendations_json=[h.model_dump(mode="json") for h in hero_recs],
            resource_analysis_json=resource_analysis.model_dump(mode="json"),
            magic_item_recommendations_json=[m.model_dump(mode="json") for m in magic_recs],
            seven_day_blueprint_json=[d.model_dump(mode="json") for d in seven_day],
            warnings_json=warnings,
            explanations_json=explanations,
        )

        high_risk_heroes = [h.hero_name for h in hero_recs if h.war_conflict_risk == "high"]
        exec_record = AgentExecutionRecord(
            agent_id="economy_agent",
            task="Optimize conflict-free Builder slots, Laboratory queue, Hero uptime, Resource balances, Owned Magic Items, and 7-Day Blueprint.",
            input_references=[
                f"village_profile:{profile.id}",
                f"queued_upgrades:{len(queued_items)}",
                f"in_progress_upgrades:{len(in_progress_items)}",
                f"owned_magic_items:{len(owned_items)}",
            ],
            findings=[
                summary,
                f"Resource tracking: Gold={profile.gold if profile.gold is not None else 'unprovided'}, Elixir={profile.elixir if profile.elixir is not None else 'unprovided'}, DE={profile.dark_elixir if profile.dark_elixir is not None else 'unprovided'}.",
            ]
            + (
                [f"Hero war conflict flagged on: {', '.join(high_risk_heroes)}."]
                if high_risk_heroes
                else []
            ),
            evidence=explanations,
            recommendations=[
                f"Slot B{b.builder_slot}: {b.assigned_upgrades[0]['name']}"
                for b in builder_schedule
                if b.assigned_upgrades
            ][:4]
            or ["Populate queued upgrades to receive non-overlapping builder slot assignments."],
            confidence=round(max(0.45, completeness.completeness_pct / 100.0), 2),
            warnings=warnings,
            execution_status=(
                "COMPLETED_WITH_WARNINGS" if (is_provisional or warnings) else "COMPLETED"
            ),
        )
        return snapshot, exec_record
