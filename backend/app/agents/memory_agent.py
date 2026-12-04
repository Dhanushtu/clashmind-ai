"""Memory Agent: cross-session tactical, outcome, and progression archive."""

from __future__ import annotations

from collections import Counter
from typing import Any, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import DomainValidationError, NotFoundError
from app.models.village_progression import MemoryRecord, VillageProfile, VillageUpgradeItem
from app.models.visual_lab import (
    ArmyConfiguration,
    ScoutReportSnapshot,
    TacticalStrategy,
    VisualSession,
    VisualValidationReport,
)
from app.models.war import OptimizationRun, War
from app.schemas.village_progression import (
    ALL_MEMORY_CATEGORIES,
    AgentExecutionRecord,
    MemoryPatternSummary,
    MemoryRecordCreate,
    MemoryRecordUpdate,
    MemorySyncResponse,
    assert_no_sensitive_secrets,
)


class MemoryAgent:
    """Persistent Memory Agent spanning Module 1, Module 2, and Module 3 records.

    Strictly separates user-confirmed outcomes/facts from AI-generated
    proposals and rejects secrets/credentials before database storage.
    """

    def next_memory_uid(self, db: Session) -> str:
        """Generate a unique readable identifier such as MEM-0001."""
        max_id = db.execute(select(MemoryRecord.id).order_by(MemoryRecord.id.desc())).scalars().first()
        seq = (max_id or 0) + 1
        candidate = f"MEM-{seq:04d}"
        while db.execute(select(MemoryRecord.id).where(MemoryRecord.memory_uid == candidate)).first():
            seq += 1
            candidate = f"MEM-{seq:04d}"
        return candidate

    def create_record(self, db: Session, payload: MemoryRecordCreate) -> MemoryRecord:
        """Validate, sanitize-check, and persist a new MemoryRecord."""
        assert_no_sensitive_secrets(payload.title, "title")
        assert_no_sensitive_secrets(payload.source, "source")
        assert_no_sensitive_secrets(payload.content, "content")

        if payload.category == "USER_CONFIRMED_OUTCOMES" and payload.verification_status not in (
            "USER_CONFIRMED_FACT",
            "OBSERVED_OUTCOME",
        ):
            raise DomainValidationError(
                "USER_CONFIRMED_OUTCOMES records must carry USER_CONFIRMED_FACT or OBSERVED_OUTCOME verification status."
            )

        record = MemoryRecord(
            memory_uid=self.next_memory_uid(db),
            profile_id=payload.profile_id,
            war_id=payload.war_id,
            visual_session_id=payload.visual_session_id,
            category=payload.category,
            title=payload.title,
            source=payload.source,
            verification_status=payload.verification_status,
            confidence=payload.confidence,
            content_json=payload.content,
            user_corrected=False,
            correction_note=None,
        )
        db.add(record)
        db.flush()
        return record

    def update_record(self, db: Session, record_id: int, payload: MemoryRecordUpdate) -> MemoryRecord:
        """Allow players to inspect and correct stored memory records."""
        record = db.get(MemoryRecord, record_id)
        if record is None:
            raise NotFoundError("MemoryRecord", record_id)

        if payload.title is not None:
            assert_no_sensitive_secrets(payload.title, "title")
            record.title = payload.title
        if payload.category is not None:
            record.category = payload.category
        if payload.verification_status is not None:
            if (payload.category or record.category) == "USER_CONFIRMED_OUTCOMES" and payload.verification_status not in (
                "USER_CONFIRMED_FACT",
                "OBSERVED_OUTCOME",
            ):
                raise DomainValidationError(
                    "USER_CONFIRMED_OUTCOMES records require USER_CONFIRMED_FACT or OBSERVED_OUTCOME status."
                )
            record.verification_status = payload.verification_status
        if payload.confidence is not None:
            record.confidence = payload.confidence
        if payload.content is not None:
            assert_no_sensitive_secrets(payload.content, "content")
            record.content_json = payload.content
        if payload.correction_note is not None:
            assert_no_sensitive_secrets(payload.correction_note, "correction_note")
            record.correction_note = payload.correction_note

        record.user_corrected = True
        db.add(record)
        db.flush()
        return record

    def list_records(
        self,
        db: Session,
        *,
        profile_id: int | None = None,
        war_id: int | None = None,
        category: str | None = None,
        verification_status: str | None = None,
    ) -> list[MemoryRecord]:
        stmt = select(MemoryRecord)
        if profile_id is not None:
            stmt = stmt.where((MemoryRecord.profile_id == profile_id) | (MemoryRecord.profile_id.is_(None)))
        if war_id is not None:
            stmt = stmt.where((MemoryRecord.war_id == war_id) | (MemoryRecord.war_id.is_(None)))
        if category is not None:
            stmt = stmt.where(MemoryRecord.category == category)
        if verification_status is not None:
            stmt = stmt.where(MemoryRecord.verification_status == verification_status)
        stmt = stmt.order_by(MemoryRecord.id.desc())
        return list(db.execute(stmt).scalars().all())

    def sync_from_cross_module_records(
        self,
        db: Session,
        *,
        profile_id: int | None = None,
        war_id: int | None = None,
        visual_session_id: int | None = None,
    ) -> MemorySyncResponse:
        """Index Module 1, Module 2, and Module 3 persisted entities into MemoryRecord rows.

        Duplicate entities are skipped safely by source reference keys inside content_json,
        and proposed AI outputs are explicitly labeled AI_RECOMMENDATION (never outcomes).
        """
        existing = list(db.execute(select(MemoryRecord)).scalars().all())
        existing_ref_keys: set[str] = set()
        for row in existing:
            ref_key = (row.content_json or {}).get("sync_ref_key")
            if ref_key:
                existing_ref_keys.add(str(ref_key))

        created_uids: list[str] = []
        skipped = 0

        def _create_if_missing(ref_key: str, create_payload: MemoryRecordCreate) -> None:
            nonlocal skipped
            if ref_key in existing_ref_keys:
                skipped += 1
                return
            created = self.create_record(db, create_payload)
            existing_ref_keys.add(ref_key)
            created_uids.append(created.memory_uid)

        # 1. Module 1 War Optimization Runs -> WAR_HISTORY (proposed plan, NOT confirmed outcome)
        opt_stmt = select(OptimizationRun).order_by(OptimizationRun.id.desc())
        if war_id is not None:
            opt_stmt = opt_stmt.where(OptimizationRun.war_id == war_id)
        for run in db.execute(opt_stmt).scalars().all():
            war = db.get(War, run.war_id)
            war_label = war.name if war else f"War #{run.war_id}"
            _create_if_missing(
                f"m1_opt_run_{run.id}",
                MemoryRecordCreate(
                    profile_id=profile_id,
                    war_id=run.war_id,
                    category="WAR_HISTORY",
                    title=f"War Plan #{run.id}: {war_label} ({run.solver_status})",
                    source="module_1_optimizer",
                    verification_status="AI_RECOMMENDATION",
                    confidence=0.95 if run.optimality_proven else 0.78,
                    content={
                        "sync_ref_key": f"m1_opt_run_{run.id}",
                        "optimization_run_id": run.id,
                        "war_name": war_label,
                        "solver_name": run.solver_name,
                        "solver_status": run.solver_status,
                        "total_utility": round(float(run.total_utility), 3),
                        "greedy_total_utility": round(float(run.greedy_total_utility), 3),
                        "proposed_only": True,
                        "confirmed_outcome": False,
                    },
                ),
            )

        # 2. Module 2 Visual Lab Sessions -> BASE_ANALYSIS, ARMY_CONFIGURATIONS, ATTACK_STRATEGIES
        vis_stmt = select(VisualSession).order_by(VisualSession.id.desc())
        if visual_session_id is not None:
            vis_stmt = vis_stmt.where(VisualSession.id == visual_session_id)
        elif war_id is not None:
            vis_stmt = vis_stmt.where(VisualSession.war_id == war_id)

        for session in db.execute(vis_stmt).scalars().all():
            army = (
                db.execute(
                    select(ArmyConfiguration).where(ArmyConfiguration.session_id == session.id)
                )
                .scalars()
                .first()
            )
            if army is not None:
                troop_summary = [
                    f"{t.get('quantity')}x {t.get('name')}" for t in (army.troops_json or [])
                ]
                army_th = army.player_town_hall or army.target_town_hall or 0
                _create_if_missing(
                    f"m2_army_{army.id}",
                    MemoryRecordCreate(
                        profile_id=profile_id,
                        war_id=session.war_id,
                        visual_session_id=session.id,
                        category="ARMY_CONFIGURATIONS",
                        title=f"Army Snapshot: {session.title}" + (f" (TH{army_th})" if army_th else ""),
                        source="module_2_army_config",
                        verification_status="USER_CONFIRMED_FACT",
                        confidence=1.0,
                        content={
                            "sync_ref_key": f"m2_army_{army.id}",
                            "visual_session_id": session.id,
                            "town_hall": army_th,
                            "objective": army.attack_objective,
                            "troops": troop_summary,
                            "spells": [
                                f"{s.get('quantity')}x {s.get('name')}"
                                for s in (army.spells_json or [])
                            ],
                            "heroes": army.heroes_json or [],
                            "siege_machines": army.siege_machines_json or [],
                        },
                    ),
                )

            scout = (
                db.execute(
                    select(ScoutReportSnapshot)
                    .where(ScoutReportSnapshot.session_id == session.id)
                    .order_by(ScoutReportSnapshot.id.desc())
                )
                .scalars()
                .first()
            )
            if scout is not None:
                rep = scout.report_json or {}
                confirmed_structures = rep.get("confirmed_structures") or rep.get("confirmed_buildings") or []
                confirmed_count = int(rep.get("confirmed_count") or len(confirmed_structures))
                uncertain_count = int(rep.get("uncertain_count") or 0)
                overall_conf = max(0.0, min(1.0, float(rep.get("overall_confidence") or 0.72)))
                _create_if_missing(
                    f"m2_scout_{scout.id}",
                    MemoryRecordCreate(
                        profile_id=profile_id,
                        war_id=session.war_id,
                        visual_session_id=session.id,
                        category="BASE_ANALYSIS",
                        title=f"Base Scout: {session.title} ({confirmed_count} confirmed)",
                        source="module_2_scout_intelligence",
                        verification_status=(
                            "OBSERVED_OUTCOME"
                            if confirmed_count > 0
                            else "UNVERIFIED_INFO"
                        ),
                        confidence=round(overall_conf, 3),
                        content={
                            "sync_ref_key": f"m2_scout_{scout.id}",
                            "visual_session_id": session.id,
                            "analysis_status": scout.analysis_status,
                            "provider_used": scout.provider_used,
                            "confirmed_count": confirmed_count,
                            "uncertain_count": uncertain_count,
                            "key_threats": rep.get("key_threats") or [],
                            "weaknesses": rep.get("weaknesses") or [],
                            "warnings": rep.get("warnings") or [],
                        },
                    ),
                )

            latest_strategy = (
                db.execute(
                    select(TacticalStrategy)
                    .where(TacticalStrategy.session_id == session.id)
                    .order_by(TacticalStrategy.id.desc())
                )
                .scalars()
                .first()
            )
            if latest_strategy is not None:
                val = (
                    db.execute(
                        select(VisualValidationReport)
                        .where(VisualValidationReport.strategy_id == latest_strategy.id)
                        .order_by(VisualValidationReport.id.desc())
                    )
                    .scalars()
                    .first()
                )
                _create_if_missing(
                    f"m2_strategy_{latest_strategy.id}",
                    MemoryRecordCreate(
                        profile_id=profile_id,
                        war_id=session.war_id,
                        visual_session_id=session.id,
                        category="ATTACK_STRATEGIES",
                        title=f"Proposed Strategy: {latest_strategy.name} ({session.title})",
                        source="module_2_battle_tactician",
                        verification_status="AI_RECOMMENDATION",
                        confidence=0.82 if val and val.status == "VALID" else 0.65,
                        content={
                            "sync_ref_key": f"m2_strategy_{latest_strategy.id}",
                            "visual_session_id": session.id,
                            "strategy_id": latest_strategy.id,
                            "strategy_name": latest_strategy.name,
                            "army_archetype": latest_strategy.archetype,
                            "status": latest_strategy.status,
                            "validation_status": val.status if val else "NOT_VALIDATED",
                            "weaknesses": latest_strategy.known_weaknesses_json or [],
                            "proposed_only": True,
                            "confirmed_outcome": False,
                            "note": "AI-proposed attack strategy; requires user execution outcome confirmation.",
                        },
                    ),
                )

        # 3. Module 3 Village Profile + Completed Upgrades
        if profile_id is not None:
            profile = db.get(VillageProfile, profile_id)
            if profile is not None:
                if profile.preferred_army:
                    _create_if_missing(
                        f"m3_pref_army_{profile.id}_{profile.preferred_army.lower()}",
                        MemoryRecordCreate(
                            profile_id=profile.id,
                            war_id=profile.war_id,
                            category="USER_PREFERENCES",
                            title=f"Preferred Army: {profile.preferred_army} (TH{profile.town_hall})",
                            source="village_profile_input",
                            verification_status="USER_CONFIRMED_FACT",
                            confidence=1.0,
                            content={
                                "sync_ref_key": f"m3_pref_army_{profile.id}_{profile.preferred_army.lower()}",
                                "preferred_army": profile.preferred_army,
                                "progression_goal": profile.progression_goal,
                                "town_hall": profile.town_hall,
                            },
                        ),
                    )
                for item in db.execute(
                    select(VillageUpgradeItem).where(
                        VillageUpgradeItem.profile_id == profile.id,
                        VillageUpgradeItem.status == "completed",
                    )
                ).scalars().all():
                    _create_if_missing(
                        f"m3_upgrade_done_{item.id}",
                        MemoryRecordCreate(
                            profile_id=profile.id,
                            war_id=profile.war_id,
                            category="UPGRADE_HISTORY",
                            title=f"Completed Upgrade: {item.name}"
                            + (f" (Lvl {item.from_level}->{item.to_level})" if item.to_level else ""),
                            source="village_upgrade_queue",
                            verification_status="USER_CONFIRMED_FACT",
                            confidence=1.0,
                            content={
                                "sync_ref_key": f"m3_upgrade_done_{item.id}",
                                "upgrade_item_id": item.id,
                                "name": item.name,
                                "category": item.category,
                                "from_level": item.from_level,
                                "to_level": item.to_level,
                            },
                        ),
                    )

        db.flush()
        total_memories = len(db.execute(select(MemoryRecord.id)).scalars().all())
        return MemorySyncResponse(
            created_count=len(created_uids),
            skipped_existing_count=skipped,
            total_memories=total_memories,
            created_memory_uids=created_uids,
        )

    def extract_patterns(
        self,
        records: Sequence[MemoryRecord],
        profile: VillageProfile | None = None,
    ) -> MemoryPatternSummary:
        """Distill deterministic historical patterns without fabricating outcomes."""
        counts: dict[str, int] = {cat: 0 for cat in ALL_MEMORY_CATEGORIES}
        verified_outcomes = 0
        ai_proposal_only = 0
        army_counter: Counter[str] = Counter()
        risk_counter: Counter[str] = Counter()
        completed_upgrades = 0

        if profile is not None and profile.preferred_army:
            army_counter[profile.preferred_army.strip()] += 2

        for rec in records:
            if rec.category in counts:
                counts[rec.category] += 1
            if rec.verification_status in ("USER_CONFIRMED_FACT", "OBSERVED_OUTCOME"):
                if rec.category == "USER_CONFIRMED_OUTCOMES":
                    verified_outcomes += 1
            elif rec.verification_status == "AI_RECOMMENDATION":
                ai_proposal_only += 1

            content = rec.content_json or {}
            if rec.category == "USER_PREFERENCES" and content.get("preferred_army"):
                army_counter[str(content["preferred_army"]).strip()] += 2
            elif rec.category == "ATTACK_STRATEGIES" and content.get("army_archetype"):
                army_counter[str(content["army_archetype"]).strip()] += 1
            elif rec.category == "ARMY_CONFIGURATIONS" and content.get("troops"):
                troops = content.get("troops") or []
                if troops:
                    army_counter[", ".join(str(t) for t in troops[:3])] += 1

            for warn in content.get("warnings", []) or []:
                risk_counter[str(warn)] += 1
            for weak in content.get("weaknesses", []) or []:
                risk_counter[str(weak)] += 1
            if rec.category == "USER_CONFIRMED_OUTCOMES" and content.get("failure_reason"):
                risk_counter[str(content["failure_reason"])] += 2

            if rec.category == "UPGRADE_HISTORY":
                completed_upgrades += 1

        inferred_armies = [army for army, _ in army_counter.most_common(4) if army]
        repeated_risks = [
            risk for risk, cnt in risk_counter.most_common(4) if risk and cnt >= 1
        ]

        notes: list[str] = []
        if verified_outcomes == 0:
            notes.append(
                "Zero USER_CONFIRMED_OUTCOMES recorded yet; proposed Module 1 & Module 2 plans remain marked AI_RECOMMENDATION."
            )
        else:
            notes.append(
                f"{verified_outcomes} verified user-confirmed battle outcome(s) separated from {ai_proposal_only} AI-proposed record(s)."
            )
        if not inferred_armies:
            notes.append("No preferred army recorded yet in Village Profile or Army Memories.")

        return MemoryPatternSummary(
            total_records=len(records),
            category_counts=counts,
            verified_outcome_count=verified_outcomes,
            ai_proposal_only_count=ai_proposal_only,
            inferred_preferred_armies=inferred_armies,
            repeated_risk_warnings=repeated_risks,
            completed_upgrades_count=completed_upgrades,
            notes=notes,
        )

    def execute_agent_step(
        self,
        db: Session,
        profile: VillageProfile,
        records: Sequence[MemoryRecord],
        patterns: MemoryPatternSummary,
        *,
        sync_result: MemorySyncResponse | None = None,
    ) -> AgentExecutionRecord:
        """Emit structured AgentExecutionRecord for Module 3 orchestration."""
        input_refs = [f"village_profile:{profile.id}"] + [
            r.memory_uid for r in list(records)[:8]
        ]
        findings = [
            f"Indexed {patterns.total_records} structured memory record(s) across {sum(1 for v in patterns.category_counts.values() if v > 0)} active categories.",
            f"Distinguished {patterns.verified_outcome_count} user-confirmed outcome(s) from {patterns.ai_proposal_only_count} AI-proposed plan(s).",
        ]
        if patterns.inferred_preferred_armies:
            findings.append(
                f"Active army context from history/preferences: {', '.join(patterns.inferred_preferred_armies)}."
            )
        evidence = [
            f"{r.memory_uid} [{r.category} | {r.verification_status}]: {r.title}"
            for r in list(records)[:5]
        ]
        if sync_result:
            evidence.append(
                f"Memory sync created {sync_result.created_count} new record(s), preserved {sync_result.skipped_existing_count} existing record(s)."
            )
        recommendations: list[str] = []
        if patterns.verified_outcome_count == 0:
            recommendations.append(
                "Record actual war attack outcomes in USER_CONFIRMED_OUTCOMES so future strategy confidence rises on verified facts."
            )
        if not profile.preferred_army and patterns.inferred_preferred_armies:
            recommendations.append(
                f"Confirm primary farming/war army ({patterns.inferred_preferred_armies[0]}) on Village Profile to lock Lab alignment."
            )
        warnings = list(patterns.notes)
        confidence = 0.9 if records else 0.65

        return AgentExecutionRecord(
            agent_id="memory_agent",
            task="Index cross-module history, enforce fact-vs-proposal separation, and extract progression/tactical patterns.",
            input_references=input_refs,
            findings=findings,
            evidence=evidence or ["No prior Memory records existed before this run."],
            recommendations=recommendations
            or ["Keep recording completed upgrades and war attack outcomes after each battle day."],
            confidence=confidence,
            warnings=warnings,
            execution_status="COMPLETED_WITH_WARNINGS" if patterns.verified_outcome_count == 0 else "COMPLETED",
        )
