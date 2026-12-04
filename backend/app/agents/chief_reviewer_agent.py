"""Chief Reviewer Agent: cross-module governance spanning Module 1, Module 2, and Module 3."""

from __future__ import annotations

from typing import Any, Sequence

from pydantic import BaseModel, Field

from app.agents.economy_agent import compute_village_completeness
from app.agents.gemini_provider import GeminiStructuredProvider
from app.core.exceptions import LLMProviderError
from app.models.village_progression import (
    ChiefReviewerReport,
    MemoryRecord,
    ProgressionPlanSnapshot,
    VillageProfile,
    VillageUpgradeItem,
)
from app.schemas.intelligence import WarIntelligenceReport
from app.schemas.village_progression import (
    AgentExecutionRecord,
    ChiefApprovalDecision,
    ChiefConflictItem,
    ChiefRecommendationItem,
    ChiefTradeoffItem,
    MemoryPatternSummary,
)


class _GeminiChiefExecutiveSummary(BaseModel):
    executive_summary: str = Field(max_length=700)


class ChiefReviewerAgent:
    """Chief Strategic Reviewer auditing Module 1, Module 2, and Module 3 together.

    Detects cross-module conflicts (hero upgrades vs active war attacks, Lab priority
    vs preferred/war armies, unvalidated visual attack plans), surfaces unsupported
    claims and missing information, evaluates short- vs long-term trade-offs, and
    defines human decision gates without fabricating data.
    """

    def __init__(self, gemini_provider: GeminiStructuredProvider | None = None) -> None:
        self._gemini = gemini_provider or GeminiStructuredProvider()

    def review(
        self,
        *,
        profile: VillageProfile | None,
        upgrade_items: Sequence[VillageUpgradeItem],
        plan: ProgressionPlanSnapshot | None,
        memory_records: Sequence[MemoryRecord],
        memory_patterns: MemoryPatternSummary,
        war_intel: WarIntelligenceReport | None,
        latest_opt_run: Any | None,
        visual_context: dict[str, Any] | None,
        war_predictor_context: dict[str, Any] | None = None,
        vision_adapter_context: dict[str, Any] | None = None,
        game_data_context: dict[str, Any] | None = None,
        use_llm_enrichment: bool = False,
    ) -> tuple[ChiefReviewerReport, AgentExecutionRecord]:
        """Execute structured cross-module audit and emit report + execution record."""
        conflicts: list[ChiefConflictItem] = []
        unsupported_claims: list[str] = []
        missing_info: list[str] = []
        tradeoffs: list[ChiefTradeoffItem] = []
        recommendations: list[ChiefRecommendationItem] = []
        approvals: list[ChiefApprovalDecision] = []

        # Collect factual cross-module input metadata (truthfully what was present)
        cross_module_inputs: dict[str, Any] = {
            "module_1": {
                "present": war_intel is not None,
                "war_id": war_intel.war_id if war_intel else None,
                "war_name": war_intel.war_name if war_intel else None,
                "total_remaining_attacks": war_intel.total_remaining_attacks if war_intel else None,
                "assessment_coverage_pct": war_intel.assessment_coverage_pct if war_intel else None,
                "latest_optimization_run_id": getattr(latest_opt_run, "id", None),
                "latest_solver_status": getattr(latest_opt_run, "solver_status", None),
            },
            "module_2": visual_context or {"present": False},
            "module_3": {
                "present": profile is not None,
                "profile_id": profile.id if profile else None,
                "player_name": profile.player_name if profile else None,
                "town_hall": profile.town_hall if profile else None,
                "progression_plan_id": plan.id if plan else None,
                "plan_provisional": plan.is_provisional if plan else None,
                "memory_records_count": len(memory_records),
                "verified_outcomes_count": memory_patterns.verified_outcome_count,
            },
            "signal_separation": {
                "statistical_probabilities": war_predictor_context or {"status": "NOT_LOADED"},
                "visual_observations": vision_adapter_context or {"status": "NOT_LOADED"},
                "deterministic_game_data": game_data_context or {"status": "NOT_LOADED"},
                "separation_rule": (
                    "Statistical ML probabilities, Visual CV observations, Tactical recommendations, "
                    "Deterministic validator/MIT game data, and Unverified assumptions are never merged into one opaque score."
                ),
            },
        }

        # 1. Inspect Module 3 Profile Completeness & Resource/Lab State
        completeness_pct = 0
        if profile is None:
            missing_info.append("Module 3 Village Profile is not created or selected.")
        else:
            completeness = compute_village_completeness(profile)
            completeness_pct = completeness.completeness_pct
            for field in completeness.missing_fields:
                missing_info.append(f"Village Profile missing '{field}'.")

        # 2. Check Hero Upgrade vs Active War (Module 1 + Module 2 + Module 3)
        queued_or_active_heroes = [
            u for u in upgrade_items if u.category == "hero" and u.status != "completed"
        ]
        m2_available_heroes: set[str] = set()
        if visual_context and visual_context.get("present"):
            for h_name in visual_context.get("available_heroes", []) or []:
                m2_available_heroes.add(str(h_name).lower())

        linked_player_rem_attacks: int | None = None
        if war_intel and profile and profile.player_id is not None:
            for ps in war_intel.player_summaries:
                if ps.player_id == profile.player_id:
                    linked_player_rem_attacks = ps.remaining_attacks
                    break

        for h_upg in queued_or_active_heroes:
            h_low = h_upg.name.lower()
            m2_conflict = any(h_low in ah or ah in h_low for ah in m2_available_heroes)
            m1_player_conflict = (
                linked_player_rem_attacks is not None and linked_player_rem_attacks > 0
            )
            m1_war_active = bool(war_intel and war_intel.total_remaining_attacks > 0)

            if m1_player_conflict or m2_conflict:
                evidence = []
                modules = ["module_3"]
                if m1_player_conflict:
                    modules.append("module_1")
                    evidence.append(
                        f"Module 1 shows linked player '{profile.player_name}' still has {linked_player_rem_attacks} remaining war attack(s)."
                    )
                if m2_conflict:
                    modules.append("module_2")
                    evidence.append(
                        f"Module 2 active Army Configuration / Tactical Strategy assumes {h_upg.name} is available for deployment."
                    )
                evidence.append(
                    f"Module 3 upgrade item '{h_upg.name}' is currently '{h_upg.status}'."
                )
                conflicts.append(
                    ChiefConflictItem(
                        conflict_id=f"hero_war_conflict_{h_upg.id}",
                        severity="high",
                        modules_involved=modules,
                        title=f"Hero Upgrade Conflicts With War Offense: {h_upg.name}",
                        description=(
                            f"Putting {h_upg.name} down for upgrade clashes with remaining War attacks or planned Module 2 strategy."
                        ),
                        evidence=evidence,
                    )
                )
                approvals.append(
                    ChiefApprovalDecision(
                        decision_id=f"approve_hero_downtime_{h_upg.id}",
                        prompt=f"Confirm timing for {h_upg.name} upgrade ({h_upg.status})",
                        options=[
                            "Delay hero upgrade until War attacks finish",
                            "Use owned Book/Hammer of Heroes to stay War-ready",
                            "Proceed with hero down and exclude from current War strikes",
                        ],
                        default_safe_choice="Delay hero upgrade until War attacks finish",
                        reason=f"Prevents degraded War hit rate across Module 1 & Module 2 while {h_upg.name} upgrades.",
                    )
                )
            elif m1_war_active and linked_player_rem_attacks is None:
                conflicts.append(
                    ChiefConflictItem(
                        conflict_id=f"hero_war_watch_{h_upg.id}",
                        severity="medium",
                        modules_involved=["module_1", "module_3"],
                        title=f"Active War Overlap Risk for {h_upg.name}",
                        description=(
                            f"War '{war_intel.war_name}' has {war_intel.total_remaining_attacks} remaining attack(s), and player linkage is unconfirmed."
                        ),
                        evidence=[
                            f"Module 1 remaining_attacks={war_intel.total_remaining_attacks}",
                            f"Module 3 upgrade status={h_upg.status}",
                        ],
                    )
                )

        # 3. Check Laboratory / Preferred Army Alignment Across Module 2 & Module 3
        queued_lab = [u for u in upgrade_items if u.category == "lab" and u.status != "completed"]
        m2_troops_low = [
            str(t).lower() for t in ((visual_context or {}).get("army_troops") or [])
        ]
        pref_army_low = (profile.preferred_army or "").lower() if profile else ""
        if queued_lab and (pref_army_low or m2_troops_low):
            aligned_count = sum(
                1
                for item in queued_lab
                if (item.name.lower() in pref_army_low)
                or any(tok in item.name.lower() for tok in pref_army_low.split() if len(tok) >= 3)
                or any(item.name.lower() in tr or tr in item.name.lower() for tr in m2_troops_low)
            )
            if aligned_count == 0:
                conflicts.append(
                    ChiefConflictItem(
                        conflict_id="lab_army_mismatch",
                        severity="medium",
                        modules_involved=["module_2", "module_3"] if m2_troops_low else ["module_3"],
                        title="Queued Lab Research Does Not Match Active War Army",
                        description=(
                            "Queued Laboratory upgrades do not strengthen the player's stated preferred army or Module 2 Army Configuration."
                        ),
                        evidence=[
                            f"Preferred Army: {profile.preferred_army if profile else 'unset'}",
                            f"Module 2 Army Troops: {', '.join(m2_troops_low) or 'none'}",
                            f"Queued Lab Items: {', '.join(u.name for u in queued_lab)}",
                        ],
                    )
                )
                recommendations.append(
                    ChiefRecommendationItem(
                        priority="high",
                        action="Re-prioritize Laboratory queue toward core War/Farming troops & spells first.",
                        rationale="Direct offense upgrades yield higher War star utility immediately.",
                        owner_agent="economy_agent",
                    )
                )

        # 4. Module 1 Assessment & Allocation Coverage Checks
        if war_intel is None:
            missing_info.append("No active Module 1 War report linked for cross-module check.")
        else:
            if war_intel.assessment_coverage_pct < 60.0:
                conflicts.append(
                    ChiefConflictItem(
                        conflict_id="m1_low_assessment_coverage",
                        severity="medium",
                        modules_involved=["module_1"],
                        title=f"Low Module 1 Compatibility Assessment Coverage ({war_intel.assessment_coverage_pct:.1f}%)",
                        description=(
                            "War allocation optimization relies on incomplete player-vs-target assessments."
                        ),
                        evidence=list(war_intel.missing_information_flags)[:3],
                    )
                )
            if latest_opt_run is None and war_intel.total_remaining_attacks > 0:
                missing_info.append(
                    "Module 1 OR-Tools optimizer has not yet been executed for the active War."
                )

        # 5. Module 2 Visual Lab Integrity Checks
        if not (visual_context and visual_context.get("present")):
            missing_info.append("No Module 2 Visual Attack Lab session linked to audit tactical readiness.")
        else:
            val_status = visual_context.get("latest_validation_status")
            red_high = int(visual_context.get("high_severity_red_team_count", 0))
            uncertain_cnt = int(visual_context.get("uncertain_detection_count", 0))
            if val_status == "INVALID" or red_high > 0:
                conflicts.append(
                    ChiefConflictItem(
                        conflict_id="m2_unmitigated_strategy_risk",
                        severity="high",
                        modules_involved=["module_2"],
                        title="Module 2 Attack Strategy Has Validation or High-Severity Red Team Risks",
                        description=(
                            f"Latest validation status is '{val_status or 'NOT_RUN'}' with {red_high} high-severity Red Team finding(s)."
                        ),
                        evidence=[
                            f"Session '{visual_context.get('title')}' validation={val_status}",
                            f"High-severity Red Team findings={red_high}",
                        ],
                    )
                )
                recommendations.append(
                    ChiefRecommendationItem(
                        priority="critical",
                        action="Revise Module 2 Battle Tactician plan or resolve Validator errors before deploying in War.",
                        rationale="Red Team / Validator flagged structural vulnerabilities on the current blueprint.",
                        owner_agent="battle_tactician",
                    )
                )
            if uncertain_cnt > 0:
                unsupported_claims.append(
                    f"Module 2 session '{visual_context.get('title')}' still contains {uncertain_cnt} unconfirmed/uncertain detection(s)."
                )
            if visual_context.get("strategy_count", 0) > 0 and memory_patterns.verified_outcome_count == 0:
                unsupported_claims.append(
                    "Module 2 generated strategies are AI recommendations only; zero real War outcomes are verified in Memory."
                )

        # 5b. Phase 8 Signal Provenance Checks (War Predictor, Deploy-Zone, External Data)
        if war_predictor_context:
            if not war_predictor_context.get("mode_1_ready"):
                missing_info.append(
                    f"Statistical Pre-Attack Predictor awaits >= {war_predictor_context.get('min_rows_required', 30)} "
                    f"verified war attacks (currently {war_predictor_context.get('dataset_rows', 0)} across "
                    f"{war_predictor_context.get('distinct_wars', 0)} war(s))."
                )
            latest_pred = war_predictor_context.get("latest_war_prediction")
            if isinstance(latest_pred, dict) and latest_pred.get("status") == "PREDICTED":
                prob = latest_pred.get("three_star_probability")
                if prob is not None and float(prob) < 0.45:
                    conflicts.append(
                        ChiefConflictItem(
                            conflict_id="m1_low_statistical_three_star_likelihood",
                            severity="medium",
                            modules_involved=["module_1", "module_2"],
                            title=f"Low Statistical 3-Star Likelihood ({float(prob) * 100:.1f}%) on Logged Prediction",
                            description=(
                                "Pre-Attack ML Predictor indicates below-45% 3-star likelihood from pre-war matchup features; "
                                "tactical plan should prioritize safe 2-star fallback or target reassignment."
                            ),
                            evidence=[
                                f"Model={latest_pred.get('model_version')}",
                                f"Calibrated P(3-star)={float(prob):.3f}",
                            ],
                        )
                    )
        if vision_adapter_context:
            dz_status = vision_adapter_context.get("deploy_zone_status") or {}
            if dz_status.get("license_status") == "BLOCKED_BY_LICENCE_PURCHASE_REQUIRED":
                unsupported_claims.append(
                    "Deploy-zone segmentation uses provisional 1-tile building hulls (nihatxp/clash-of-clans-deploy-zone ONNX weights are purchase-gated)."
                )

        # 6. Resource Shortfalls & Provisional Plan Check
        if plan is None:
            missing_info.append("Module 3 Economy Agent plan has not been generated yet.")
        else:
            if plan.is_provisional:
                unsupported_claims.append(
                    "Current 7-day Progression Blueprint includes provisional estimates because timers, costs, or reserves were incomplete."
                )
            res = plan.resource_analysis_json or {}
            shortfalls = [
                f"{k.replace('_shortfall', '').replace('_', ' ').title()}: {res[k]:,}"
                for k in ("gold_shortfall", "elixir_shortfall", "dark_elixir_shortfall")
                if res.get(k) is not None and int(res[k]) > 0
            ]
            if shortfalls:
                conflicts.append(
                    ChiefConflictItem(
                        conflict_id="m3_resource_shortfall",
                        severity="medium",
                        modules_involved=["module_3"],
                        title="Queued Upgrades Exceed Entered Village Resources",
                        description="Current resource balances cannot cover the full queued upgrade list immediately.",
                        evidence=shortfalls,
                    )
                )

            magic_recs = plan.magic_item_recommendations_json or []
            for m_item in magic_recs:
                if m_item.get("verdict") == "USE_NOW":
                    approvals.append(
                        ChiefApprovalDecision(
                            decision_id=f"magic_item_{str(m_item.get('item_name')).lower().replace(' ', '_')}",
                            prompt=f"Spend owned {m_item.get('item_name')} (x{m_item.get('owned_count')}) on {m_item.get('target_upgrade') or 'priority upgrade'}?",
                            options=[
                                f"Use {m_item.get('item_name')} now",
                                "Hold Magic Item for a later Town Hall / higher timer",
                            ],
                            default_safe_choice="Hold Magic Item for a later Town Hall / higher timer",
                            reason=str(m_item.get("opportunity_cost_note", "")),
                        )
                    )

        # 7. Trade-off Analysis (Short-Term War vs Long-Term Economy)
        tradeoffs.append(
            ChiefTradeoffItem(
                topic="Hero Upgrade Tempo vs Immediate Clan War Strength",
                short_term_impact="Upgrading heroes lowers 3-star reliability on remaining War attacks.",
                long_term_impact="Delaying hero upgrades slows offense ceiling at higher Town Halls.",
                recommended_balance="Batch hero upgrades right after War Day hits are spent, or cover critical War hits with an owned Book of Heroes.",
            )
        )
        tradeoffs.append(
            ChiefTradeoffItem(
                topic="Offense/Lab Priority vs Defensive Building Weight",
                short_term_impact="Front-loading Laboratory & Army Camps boosts War attack utility immediately.",
                long_term_impact="Leaving defenses behind weakens Home Village & War base hold rate.",
                recommended_balance="Dedicate 1-2 builders + Lab continuously to offense until primary War army maxes for current TH, then rotate surplus builders to core defenses.",
            )
        )

        if not recommendations:
            recommendations.append(
                ChiefRecommendationItem(
                    priority="medium",
                    action="Execute sequenced Builder/Lab plan and log War battle outcomes into Memory Agent.",
                    rationale="Verified outcomes continuously improve Module 1, 2, and 3 coordination.",
                    owner_agent="player_chief",
                )
            )
        recommendations.append(
            ChiefRecommendationItem(
                priority="low",
                action="Sync cross-module memories after completing queued upgrades or confirming War results.",
                rationale="Keeps Memory Agent free of stale plans and clearly anchored to observed outcomes.",
                owner_agent="memory_agent",
            )
        )

        # 8. Overall Verdict & Confidence Calibration
        has_high_conflict = any(c.severity == "high" for c in conflicts)
        has_medium_conflict = any(c.severity == "medium" for c in conflicts)
        if profile is None or (completeness_pct < 40 and not war_intel and not (visual_context or {}).get("present")):
            verdict = "INSUFFICIENT_DATA"
            confidence = 0.42
        elif has_high_conflict:
            verdict = "CONFLICTS_DETECTED"
            confidence = 0.86
        elif has_medium_conflict or unsupported_claims or missing_info:
            verdict = "APPROVED_WITH_CONDITIONS"
            confidence = 0.78
        else:
            verdict = "APPROVED"
            confidence = 0.92

        summary = (
            f"Chief Verdict [{verdict}]: Audited {sum(1 for m in ('module_1', 'module_2', 'module_3') if cross_module_inputs[m]['present'])} active module(s); "
            f"found {len(conflicts)} conflict(s), {len(unsupported_claims)} unverified claim notice(s), "
            f"{len(missing_info)} data gap(s), and {len(approvals)} approval gate(s)."
        )

        if use_llm_enrichment and self._gemini.is_configured():
            try:
                narrative = self._gemini.generate_structured(
                    system_instruction=(
                        "You are the ClashMind Chief Reviewer. Summarize this cross-module verdict STRICTLY "
                        "using the verified conflicts and missing data counts supplied. Do not invent facts or approval states."
                    ),
                    prompt=(
                        f"Verdict={verdict}, Conflicts={[c.title for c in conflicts]}, "
                        f"Missing={missing_info[:3]}, Unsupported={unsupported_claims[:2]}"
                    ),
                    response_schema=_GeminiChiefExecutiveSummary,
                )
                summary = narrative.executive_summary
            except LLMProviderError:
                pass

        report = ChiefReviewerReport(
            profile_id=profile.id if profile else None,
            war_id=war_intel.war_id if war_intel else (profile.war_id if profile else None),
            visual_session_id=(visual_context or {}).get("session_id"),
            progression_plan_id=plan.id if plan else None,
            overall_verdict=verdict,
            executive_summary=summary,
            cross_module_inputs_json=cross_module_inputs,
            conflicts_detected_json=[c.model_dump(mode="json") for c in conflicts],
            unsupported_claims_json=unsupported_claims,
            missing_information_json=missing_info,
            tradeoffs_json=[t.model_dump(mode="json") for t in tradeoffs],
            recommendations_json=[r.model_dump(mode="json") for r in recommendations],
            decisions_requiring_approval_json=[a.model_dump(mode="json") for a in approvals],
            confidence=confidence,
        )

        exec_status = (
            "INSUFFICIENT_DATA"
            if verdict == "INSUFFICIENT_DATA"
            else ("NEEDS_USER_APPROVAL" if approvals or has_high_conflict else ("COMPLETED_WITH_WARNINGS" if conflicts or missing_info else "COMPLETED"))
        )
        exec_record = AgentExecutionRecord(
            agent_id="chief_reviewer",
            task="Audit War Allocation (Module 1), Visual Attack Lab (Module 2), and Economy + Memory (Module 3) for cross-module conflicts and approval gates.",
            input_references=[
                ref
                for ref in (
                    f"war_id:{war_intel.war_id}" if war_intel else None,
                    f"visual_session:{visual_context.get('session_id')}" if visual_context and visual_context.get("present") else None,
                    f"village_profile:{profile.id}" if profile else None,
                    f"progression_plan:{plan.id}" if plan else None,
                    f"memory_records:{len(memory_records)}",
                )
                if ref
            ],
            findings=[summary] + [f"[{c.severity.upper()}] {c.title}" for c in conflicts],
            evidence=[
                e
                for c in conflicts
                for e in c.evidence
            ][:6]
            or ["No inter-module conflicts detected across active records."],
            recommendations=[f"[{r.owner_agent}] {r.action}" for r in recommendations],
            confidence=confidence,
            warnings=missing_info[:4] + unsupported_claims[:3],
            execution_status=exec_status,
        )
        return report, exec_record
