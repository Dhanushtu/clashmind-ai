"""Service layer & multi-agent orchestration for Module 3: Chief Command & Village Progression."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.chief_reviewer_agent import ChiefReviewerAgent
from app.agents.economy_agent import EconomyAgent, compute_village_completeness
from app.agents.intelligence_agent import DeterministicIntelligenceProcessor
from app.agents.memory_agent import MemoryAgent
from app.core.exceptions import ConflictError, DomainValidationError, NotFoundError
from app.domain.coc_game_data import get_game_data_registry
from app.domain.external_strategy_references import get_external_strategy_reference_audits
from app.services.war_predictor_service import WarPredictorService
from app.vision.coc_yolov8_adapter import get_audited_detector_registry
from app.vision.deploy_zone_adapter import DeployZoneSegmentationAdapter
from app.models.village_progression import (
    ChiefReviewerReport,
    MemoryRecord,
    Module3AgentRun,
    ProgressionPlanSnapshot,
    ResourceSnapshot,
    VillageProfile,
    VillageUpgradeItem,
)
from app.models.visual_lab import (
    ArmyConfiguration,
    BaseDetection,
    TacticalStrategy,
    VisualRedTeamFinding,
    VisualSession,
    VisualValidationReport,
)
from app.models.war import OptimizationRun, Player, War
from app.schemas.intelligence import WarIntelligenceReport
from app.schemas.village_progression import (
    AgentExecutionRecord,
    BuilderAssignmentInput,
    BuilderSlotAllocation,
    ChiefApprovalDecision,
    ChiefConflictItem,
    ChiefRecommendationItem,
    ChiefReviewerReportRead,
    ChiefReviewRequest,
    ChiefTradeoffItem,
    CurrentResearchInput,
    HeroRecommendation,
    LabRecommendation,
    MagicItemRecommendation,
    MemoryPatternSummary,
    MemoryRecordCreate,
    MemoryRecordRead,
    MemoryRecordUpdate,
    MemorySyncRequest,
    MemorySyncResponse,
    Module3OrchestrateRequest,
    Module3OrchestrationRunRead,
    ProgressionPlanRead,
    ProgressionPlanRequest,
    ResourceShortfallSummary,
    ResourceSnapshotCreate,
    ResourceSnapshotRead,
    SevenDayBlueprintDay,
    VillageProfileCreate,
    VillageProfileRead,
    VillageProfileUpdate,
    VillageUpgradeItemCreate,
    VillageUpgradeItemRead,
    VillageUpgradeItemUpdate,
    VillageWorkspaceDetail,
)
from app.services.war_service import build_shared_war_state


class VillageProgressionService:
    """Cohesive persistence, deterministic planning, memory indexing, and Chief review service."""

    def __init__(self) -> None:
        self.memory_agent = MemoryAgent()
        self.economy_agent = EconomyAgent()
        self.chief_reviewer = ChiefReviewerAgent()
        self.war_intel_processor = DeterministicIntelligenceProcessor()

    # ------------------------------------------------------------------
    # Serialization helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _to_profile_read(profile: VillageProfile) -> VillageProfileRead:
        assignments = [
            BuilderAssignmentInput.model_validate(item)
            for item in (profile.builder_assignments_json or [])
        ]
        research = (
            CurrentResearchInput.model_validate(profile.current_research_json)
            if profile.current_research_json
            else None
        )
        return VillageProfileRead.model_validate(
            {
                "id": profile.id,
                "war_id": profile.war_id,
                "player_id": profile.player_id,
                "player_name": profile.player_name,
                "profile_label": profile.profile_label,
                "town_hall": profile.town_hall,
                "builders_total": profile.builders_total,
                "builder_assignments": assignments,
                "lab_level": profile.lab_level,
                "current_research": research,
                "gold": profile.gold,
                "elixir": profile.elixir,
                "dark_elixir": profile.dark_elixir,
                "gems": profile.gems,
                "gold_storage_cap": profile.gold_storage_cap,
                "elixir_storage_cap": profile.elixir_storage_cap,
                "dark_elixir_storage_cap": profile.dark_elixir_storage_cap,
                "hero_levels": dict(profile.hero_levels_json or {}),
                "troop_levels": dict(profile.troop_levels_json or {}),
                "spell_levels": dict(profile.spell_levels_json or {}),
                "siege_levels": dict(profile.siege_levels_json or {}),
                "building_levels": dict(profile.building_levels_json or {}),
                "magic_items": dict(profile.magic_items_json or {}),
                "preferred_army": profile.preferred_army,
                "progression_goal": profile.progression_goal,
                "notes": profile.notes,
                "completeness": compute_village_completeness(profile),
                "created_at": profile.created_at,
                "updated_at": profile.updated_at,
            }
        )

    @staticmethod
    def _to_resource_read(snap: ResourceSnapshot) -> ResourceSnapshotRead:
        return ResourceSnapshotRead(
            id=snap.id,
            profile_id=snap.profile_id,
            gold=snap.gold,
            elixir=snap.elixir,
            dark_elixir=snap.dark_elixir,
            gems=snap.gems,
            captured_source=snap.captured_source,
            notes=snap.notes,
            created_at=snap.created_at,
        )

    @staticmethod
    def _to_upgrade_read(item: VillageUpgradeItem) -> VillageUpgradeItemRead:
        return VillageUpgradeItemRead.model_validate(
            {
                "id": item.id,
                "profile_id": item.profile_id,
                "name": item.name,
                "category": item.category,
                "from_level": item.from_level,
                "to_level": item.to_level,
                "duration_hours": item.duration_hours,
                "resource_type": item.resource_type,
                "resource_cost": item.resource_cost,
                "priority": item.priority,
                "status": item.status,
                "builder_slot": item.builder_slot,
                "notes": item.notes,
                "created_at": item.created_at,
                "updated_at": item.updated_at,
            }
        )

    @staticmethod
    def _to_plan_read(plan: ProgressionPlanSnapshot) -> ProgressionPlanRead:
        return ProgressionPlanRead(
            id=plan.id,
            profile_id=plan.profile_id,
            war_id=plan.war_id,
            planning_mode=plan.planning_mode,
            is_provisional=plan.is_provisional,
            economy_summary=plan.economy_summary,
            builder_schedule=[
                BuilderSlotAllocation.model_validate(b) for b in (plan.builder_schedule_json or [])
            ],
            lab_recommendations=[
                LabRecommendation.model_validate(l) for l in (plan.lab_recommendations_json or [])
            ],
            hero_recommendations=[
                HeroRecommendation.model_validate(h) for h in (plan.hero_recommendations_json or [])
            ],
            resource_analysis=ResourceShortfallSummary.model_validate(
                plan.resource_analysis_json or {}
            ),
            magic_item_recommendations=[
                MagicItemRecommendation.model_validate(m)
                for m in (plan.magic_item_recommendations_json or [])
            ],
            seven_day_blueprint=[
                SevenDayBlueprintDay.model_validate(d)
                for d in (plan.seven_day_blueprint_json or [])
            ],
            warnings=list(plan.warnings_json or []),
            explanations=list(plan.explanations_json or []),
            created_at=plan.created_at,
        )

    @staticmethod
    def _to_memory_read(rec: MemoryRecord) -> MemoryRecordRead:
        return MemoryRecordRead.model_validate(
            {
                "id": rec.id,
                "memory_uid": rec.memory_uid,
                "profile_id": rec.profile_id,
                "war_id": rec.war_id,
                "visual_session_id": rec.visual_session_id,
                "category": rec.category,
                "title": rec.title,
                "source": rec.source,
                "verification_status": rec.verification_status,
                "confidence": rec.confidence,
                "content": dict(rec.content_json or {}),
                "user_corrected": rec.user_corrected,
                "correction_note": rec.correction_note,
                "created_at": rec.created_at,
                "updated_at": rec.updated_at,
            }
        )

    @staticmethod
    def _to_chief_read(report: ChiefReviewerReport) -> ChiefReviewerReportRead:
        return ChiefReviewerReportRead.model_validate(
            {
                "id": report.id,
                "profile_id": report.profile_id,
                "war_id": report.war_id,
                "visual_session_id": report.visual_session_id,
                "progression_plan_id": report.progression_plan_id,
                "overall_verdict": report.overall_verdict,
                "executive_summary": report.executive_summary,
                "cross_module_inputs": dict(report.cross_module_inputs_json or {}),
                "conflicts_detected": [
                    ChiefConflictItem.model_validate(c)
                    for c in (report.conflicts_detected_json or [])
                ],
                "unsupported_claims": list(report.unsupported_claims_json or []),
                "missing_information": list(report.missing_information_json or []),
                "tradeoffs": [
                    ChiefTradeoffItem.model_validate(t) for t in (report.tradeoffs_json or [])
                ],
                "recommendations": [
                    ChiefRecommendationItem.model_validate(r)
                    for r in (report.recommendations_json or [])
                ],
                "decisions_requiring_approval": [
                    ChiefApprovalDecision.model_validate(a)
                    for a in (report.decisions_requiring_approval_json or [])
                ],
                "confidence": report.confidence,
                "created_at": report.created_at,
            }
        )

    @staticmethod
    def _to_orchestration_read(run: Module3AgentRun) -> Module3OrchestrationRunRead:
        return Module3OrchestrationRunRead(
            id=run.id,
            profile_id=run.profile_id,
            war_id=run.war_id,
            visual_session_id=run.visual_session_id,
            status=run.status,
            progression_plan_id=run.progression_plan_id,
            chief_report_id=run.chief_report_id,
            pipeline_stages=list(run.pipeline_stages_json or []),
            agent_outputs=[
                AgentExecutionRecord.model_validate(a) for a in (run.agent_outputs_json or [])
            ],
            created_at=run.created_at,
        )

    # ------------------------------------------------------------------
    # Profile & Inventory CRUD
    # ------------------------------------------------------------------

    def _validate_foreign_links(
        self,
        db: Session,
        *,
        war_id: int | None,
        player_id: int | None,
    ) -> None:
        if war_id is not None and db.get(War, war_id) is None:
            raise NotFoundError("War", war_id)
        if player_id is not None and db.get(Player, player_id) is None:
            raise NotFoundError("Player", player_id)

    def create_profile(self, db: Session, payload: VillageProfileCreate) -> VillageProfileRead:
        self._validate_foreign_links(db, war_id=payload.war_id, player_id=payload.player_id)
        profile = VillageProfile(
            war_id=payload.war_id,
            player_id=payload.player_id,
            player_name=payload.player_name.strip(),
            profile_label=payload.profile_label.strip() if payload.profile_label else None,
            town_hall=payload.town_hall,
            builders_total=payload.builders_total,
            builder_assignments_json=[b.model_dump(mode="json") for b in payload.builder_assignments],
            lab_level=payload.lab_level,
            current_research_json=(
                payload.current_research.model_dump(mode="json")
                if payload.current_research is not None
                else None
            ),
            gold=payload.gold,
            elixir=payload.elixir,
            dark_elixir=payload.dark_elixir,
            gems=payload.gems,
            gold_storage_cap=payload.gold_storage_cap,
            elixir_storage_cap=payload.elixir_storage_cap,
            dark_elixir_storage_cap=payload.dark_elixir_storage_cap,
            hero_levels_json=payload.hero_levels,
            troop_levels_json=payload.troop_levels,
            spell_levels_json=payload.spell_levels,
            siege_levels_json=payload.siege_levels,
            building_levels_json=payload.building_levels,
            magic_items_json=payload.magic_items,
            preferred_army=payload.preferred_army.strip() if payload.preferred_army else None,
            progression_goal=payload.progression_goal,
            notes=payload.notes,
        )
        db.add(profile)
        db.flush()

        # Save initial resource snapshot if any resource was entered
        if any(
            val is not None
            for val in (payload.gold, payload.elixir, payload.dark_elixir, payload.gems)
        ):
            db.add(
                ResourceSnapshot(
                    profile_id=profile.id,
                    gold=payload.gold,
                    elixir=payload.elixir,
                    dark_elixir=payload.dark_elixir,
                    gems=payload.gems,
                    captured_source="initial_profile_input",
                    notes="Initial resource values recorded at profile creation.",
                )
            )
        db.commit()
        db.refresh(profile)
        return self._to_profile_read(profile)

    def list_profiles(self, db: Session, *, war_id: int | None = None) -> list[VillageProfileRead]:
        stmt = select(VillageProfile).order_by(VillageProfile.updated_at.desc(), VillageProfile.id.desc())
        if war_id is not None:
            stmt = stmt.where(VillageProfile.war_id == war_id)
        return [self._to_profile_read(row) for row in db.execute(stmt).scalars().all()]

    def get_profile(self, db: Session, profile_id: int) -> VillageProfileRead:
        profile = db.get(VillageProfile, profile_id)
        if profile is None:
            raise NotFoundError("VillageProfile", profile_id)
        return self._to_profile_read(profile)

    def update_profile(
        self,
        db: Session,
        profile_id: int,
        payload: VillageProfileUpdate,
    ) -> VillageProfileRead:
        profile = db.get(VillageProfile, profile_id)
        if profile is None:
            raise NotFoundError("VillageProfile", profile_id)

        self._validate_foreign_links(
            db,
            war_id=payload.war_id if payload.war_id is not None else None,
            player_id=payload.player_id if payload.player_id is not None else None,
        )

        new_builders_total = payload.builders_total or profile.builders_total
        if payload.builder_assignments is not None:
            seen_slots: set[int] = set()
            for b in payload.builder_assignments:
                if b.builder_slot > new_builders_total:
                    raise DomainValidationError(
                        f"Builder slot {b.builder_slot} exceeds builders_total={new_builders_total}."
                    )
                if b.builder_slot in seen_slots:
                    raise DomainValidationError(
                        f"Builder slot {b.builder_slot} cannot have duplicate active assignments."
                    )
                seen_slots.add(b.builder_slot)
            profile.builder_assignments_json = [
                b.model_dump(mode="json") for b in payload.builder_assignments
            ]

        if payload.player_name is not None:
            profile.player_name = payload.player_name.strip()
        if payload.profile_label is not None:
            profile.profile_label = payload.profile_label.strip() or None
        if payload.war_id is not None:
            profile.war_id = payload.war_id
        if payload.player_id is not None:
            profile.player_id = payload.player_id
        if payload.town_hall is not None:
            profile.town_hall = payload.town_hall
        if payload.builders_total is not None:
            profile.builders_total = payload.builders_total
        if payload.lab_level is not None:
            profile.lab_level = payload.lab_level
        if payload.clear_current_research:
            profile.current_research_json = None
        elif payload.current_research is not None:
            profile.current_research_json = payload.current_research.model_dump(mode="json")
        if payload.gold is not None:
            profile.gold = payload.gold
        if payload.elixir is not None:
            profile.elixir = payload.elixir
        if payload.dark_elixir is not None:
            profile.dark_elixir = payload.dark_elixir
        if payload.gems is not None:
            profile.gems = payload.gems
        if payload.gold_storage_cap is not None:
            profile.gold_storage_cap = payload.gold_storage_cap
        if payload.elixir_storage_cap is not None:
            profile.elixir_storage_cap = payload.elixir_storage_cap
        if payload.dark_elixir_storage_cap is not None:
            profile.dark_elixir_storage_cap = payload.dark_elixir_storage_cap
        if payload.hero_levels is not None:
            profile.hero_levels_json = payload.hero_levels
        if payload.troop_levels is not None:
            profile.troop_levels_json = payload.troop_levels
        if payload.spell_levels is not None:
            profile.spell_levels_json = payload.spell_levels
        if payload.siege_levels is not None:
            profile.siege_levels_json = payload.siege_levels
        if payload.building_levels is not None:
            profile.building_levels_json = payload.building_levels
        if payload.magic_items is not None:
            profile.magic_items_json = payload.magic_items
        if payload.preferred_army is not None:
            profile.preferred_army = payload.preferred_army.strip() or None
        if payload.progression_goal is not None:
            profile.progression_goal = payload.progression_goal
        if payload.notes is not None:
            profile.notes = payload.notes

        db.add(profile)
        db.commit()
        db.refresh(profile)
        return self._to_profile_read(profile)

    def delete_profile(self, db: Session, profile_id: int) -> None:
        profile = db.get(VillageProfile, profile_id)
        if profile is None:
            raise NotFoundError("VillageProfile", profile_id)
        db.delete(profile)
        db.commit()

    def add_resource_snapshot(
        self,
        db: Session,
        payload: ResourceSnapshotCreate,
    ) -> ResourceSnapshotRead:
        profile = db.get(VillageProfile, payload.profile_id)
        if profile is None:
            raise NotFoundError("VillageProfile", payload.profile_id)
        if all(
            v is None for v in (payload.gold, payload.elixir, payload.dark_elixir, payload.gems)
        ):
            raise DomainValidationError(
                "At least one resource value (Gold, Elixir, Dark Elixir, or Gems) must be supplied."
            )

        snap = ResourceSnapshot(
            profile_id=profile.id,
            gold=payload.gold,
            elixir=payload.elixir,
            dark_elixir=payload.dark_elixir,
            gems=payload.gems,
            captured_source="manual_user_input",
            notes=payload.notes,
        )
        if payload.gold is not None:
            profile.gold = payload.gold
        if payload.elixir is not None:
            profile.elixir = payload.elixir
        if payload.dark_elixir is not None:
            profile.dark_elixir = payload.dark_elixir
        if payload.gems is not None:
            profile.gems = payload.gems

        db.add(snap)
        db.add(profile)
        db.commit()
        db.refresh(snap)
        return self._to_resource_read(snap)

    def _validate_upgrade_builder_slot(
        self,
        db: Session,
        profile: VillageProfile,
        *,
        status_val: str,
        builder_slot: int | None,
        exclude_item_id: int | None = None,
    ) -> None:
        if builder_slot is None:
            return
        if builder_slot > profile.builders_total:
            raise DomainValidationError(
                f"Builder slot {builder_slot} exceeds profile builders_total={profile.builders_total}."
            )
        if status_val == "in_progress":
            # Prevent same builder slot colliding with profile.builder_assignments or another in_progress item
            for active in profile.builder_assignments_json or []:
                if int(active.get("builder_slot", 0)) == builder_slot:
                    raise ConflictError(
                        f"Builder slot {builder_slot} is already occupied by active assignment '{active.get('task_name')}'."
                    )
            stmt = select(VillageUpgradeItem).where(
                VillageUpgradeItem.profile_id == profile.id,
                VillageUpgradeItem.status == "in_progress",
                VillageUpgradeItem.builder_slot == builder_slot,
            )
            if exclude_item_id is not None:
                stmt = stmt.where(VillageUpgradeItem.id != exclude_item_id)
            conflict = db.execute(stmt).scalars().first()
            if conflict is not None:
                raise ConflictError(
                    f"Builder slot {builder_slot} is already assigned to in-progress upgrade '{conflict.name}'."
                )

    def add_upgrade_item(
        self,
        db: Session,
        payload: VillageUpgradeItemCreate,
    ) -> VillageUpgradeItemRead:
        profile = db.get(VillageProfile, payload.profile_id)
        if profile is None:
            raise NotFoundError("VillageProfile", payload.profile_id)

        self._validate_upgrade_builder_slot(
            db,
            profile,
            status_val=payload.status,
            builder_slot=payload.builder_slot,
        )

        item = VillageUpgradeItem(
            profile_id=profile.id,
            name=payload.name.strip(),
            category=payload.category,
            from_level=payload.from_level,
            to_level=payload.to_level,
            duration_hours=payload.duration_hours,
            resource_type=payload.resource_type,
            resource_cost=payload.resource_cost,
            priority=payload.priority,
            status=payload.status,
            builder_slot=payload.builder_slot,
            notes=payload.notes,
        )
        db.add(item)
        db.commit()
        db.refresh(item)
        return self._to_upgrade_read(item)

    def update_upgrade_item(
        self,
        db: Session,
        item_id: int,
        payload: VillageUpgradeItemUpdate,
    ) -> VillageUpgradeItemRead:
        item = db.get(VillageUpgradeItem, item_id)
        if item is None:
            raise NotFoundError("VillageUpgradeItem", item_id)
        profile = db.get(VillageProfile, item.profile_id)
        if profile is None:
            raise NotFoundError("VillageProfile", item.profile_id)

        new_status = payload.status or item.status
        new_slot = None if payload.clear_builder_slot else (
            payload.builder_slot if payload.builder_slot is not None else item.builder_slot
        )
        if new_status == "completed":
            new_slot = None

        self._validate_upgrade_builder_slot(
            db,
            profile,
            status_val=new_status,
            builder_slot=new_slot,
            exclude_item_id=item.id,
        )

        new_from = payload.from_level if payload.from_level is not None else item.from_level
        new_to = payload.to_level if payload.to_level is not None else item.to_level
        if new_from is not None and new_to is not None and new_to <= new_from:
            raise DomainValidationError("to_level must be greater than from_level.")

        if payload.name is not None:
            item.name = payload.name.strip()
        if payload.category is not None:
            item.category = payload.category
        item.from_level = new_from
        item.to_level = new_to
        if payload.duration_hours is not None:
            item.duration_hours = payload.duration_hours
        if payload.resource_type is not None:
            item.resource_type = payload.resource_type
        if payload.resource_cost is not None:
            item.resource_cost = payload.resource_cost
        if payload.priority is not None:
            item.priority = payload.priority
        item.status = new_status
        item.builder_slot = new_slot
        if payload.notes is not None:
            item.notes = payload.notes

        db.add(item)
        db.commit()
        db.refresh(item)
        return self._to_upgrade_read(item)

    def delete_upgrade_item(self, db: Session, item_id: int) -> None:
        item = db.get(VillageUpgradeItem, item_id)
        if item is None:
            raise NotFoundError("VillageUpgradeItem", item_id)
        db.delete(item)
        db.commit()

    # ------------------------------------------------------------------
    # Cross-Module Context Loaders (Modules 1 & 2)
    # ------------------------------------------------------------------

    def _load_module1_context(
        self,
        db: Session,
        war_id: int | None,
        profile: VillageProfile | None = None,
    ) -> tuple[WarIntelligenceReport | None, OptimizationRun | None, dict[str, Any]]:
        target_war_id = war_id or (profile.war_id if profile else None)
        if target_war_id is None:
            war = db.execute(select(War).order_by(War.id.desc())).scalars().first()
            target_war_id = war.id if war else None
        if target_war_id is None:
            return None, None, {}

        state = build_shared_war_state(db, target_war_id)
        intel = self.war_intel_processor.analyze(state)
        latest_opt = (
            db.execute(
                select(OptimizationRun)
                .where(OptimizationRun.war_id == target_war_id)
                .order_by(OptimizationRun.id.desc())
            )
            .scalars()
            .first()
        )
        linked_player_rem: int | None = None
        if profile and profile.player_id is not None:
            for ps in intel.player_summaries:
                if ps.player_id == profile.player_id:
                    linked_player_rem = ps.remaining_attacks
                    break

        war_ctx = {
            "war_id": intel.war_id,
            "war_name": intel.war_name,
            "total_remaining_attacks": intel.total_remaining_attacks,
            "linked_player_remaining_attacks": linked_player_rem,
            "assessment_coverage_pct": intel.assessment_coverage_pct,
        }
        return intel, latest_opt, war_ctx

    def _load_module2_context(
        self,
        db: Session,
        *,
        visual_session_id: int | None,
        war_id: int | None,
    ) -> dict[str, Any]:
        session: VisualSession | None = None
        if visual_session_id is not None:
            session = db.get(VisualSession, visual_session_id)
            if session is None:
                raise NotFoundError("VisualSession", visual_session_id)
        elif war_id is not None:
            session = (
                db.execute(
                    select(VisualSession)
                    .where(VisualSession.war_id == war_id)
                    .order_by(VisualSession.id.desc())
                )
                .scalars()
                .first()
            )
        else:
            session = (
                db.execute(select(VisualSession).order_by(VisualSession.id.desc()))
                .scalars()
                .first()
            )

        if session is None:
            return {"present": False}

        army = (
            db.execute(
                select(ArmyConfiguration).where(ArmyConfiguration.session_id == session.id)
            )
            .scalars()
            .first()
        )
        strategies = list(
            db.execute(
                select(TacticalStrategy)
                .where(TacticalStrategy.session_id == session.id)
                .order_by(TacticalStrategy.id.desc())
            )
            .scalars()
            .all()
        )
        validations = list(
            db.execute(
                select(VisualValidationReport)
                .where(VisualValidationReport.session_id == session.id)
                .order_by(VisualValidationReport.id.desc())
            )
            .scalars()
            .all()
        )
        red_findings = list(
            db.execute(
                select(VisualRedTeamFinding)
                .where(VisualRedTeamFinding.session_id == session.id)
            )
            .scalars()
            .all()
        )
        detections = list(
            db.execute(
                select(BaseDetection).where(BaseDetection.session_id == session.id)
            )
            .scalars()
            .all()
        )

        available_heroes: list[str] = []
        army_troops: list[str] = []
        if army is not None:
            available_heroes = [
                str(h.get("name"))
                for h in (army.heroes_json or [])
                if h.get("available", True) and h.get("name")
            ]
            army_troops = [
                str(t.get("name"))
                for t in (army.troops_json or [])
                if t.get("name")
            ]

        uncertain_cnt = sum(
            1 for d in detections if d.observation_status in ("UNCERTAIN", "OBSCURED")
        )
        high_red_cnt = sum(
            1 for r in red_findings if str(r.severity).lower() in ("high", "critical")
        )

        return {
            "present": True,
            "session_id": session.id,
            "title": session.title,
            "war_id": session.war_id,
            "detection_count": len(detections),
            "uncertain_detection_count": uncertain_cnt,
            "army_configured": army is not None,
            "available_heroes": available_heroes,
            "army_troops": army_troops,
            "strategy_count": len(strategies),
            "latest_strategy_name": strategies[0].name if strategies else None,
            "latest_validation_status": validations[0].status if validations else None,
            "high_severity_red_team_count": high_red_cnt,
        }

    # ------------------------------------------------------------------
    # Memory Agent API Operations
    # ------------------------------------------------------------------

    def create_memory(self, db: Session, payload: MemoryRecordCreate) -> MemoryRecordRead:
        if payload.profile_id is not None and db.get(VillageProfile, payload.profile_id) is None:
            raise NotFoundError("VillageProfile", payload.profile_id)
        if payload.war_id is not None and db.get(War, payload.war_id) is None:
            raise NotFoundError("War", payload.war_id)
        if payload.visual_session_id is not None and db.get(VisualSession, payload.visual_session_id) is None:
            raise NotFoundError("VisualSession", payload.visual_session_id)

        rec = self.memory_agent.create_record(db, payload)
        db.commit()
        db.refresh(rec)
        return self._to_memory_read(rec)

    def list_memories(
        self,
        db: Session,
        *,
        profile_id: int | None = None,
        war_id: int | None = None,
        category: str | None = None,
        verification_status: str | None = None,
    ) -> list[MemoryRecordRead]:
        rows = self.memory_agent.list_records(
            db,
            profile_id=profile_id,
            war_id=war_id,
            category=category,
            verification_status=verification_status,
        )
        return [self._to_memory_read(r) for r in rows]

    def update_memory(
        self,
        db: Session,
        memory_id: int,
        payload: MemoryRecordUpdate,
    ) -> MemoryRecordRead:
        rec = self.memory_agent.update_record(db, memory_id, payload)
        db.commit()
        db.refresh(rec)
        return self._to_memory_read(rec)

    def delete_memory(self, db: Session, memory_id: int) -> None:
        rec = db.get(MemoryRecord, memory_id)
        if rec is None:
            raise NotFoundError("MemoryRecord", memory_id)
        db.delete(rec)
        db.commit()

    def sync_memories(self, db: Session, payload: MemorySyncRequest) -> MemorySyncResponse:
        if payload.profile_id is not None and db.get(VillageProfile, payload.profile_id) is None:
            raise NotFoundError("VillageProfile", payload.profile_id)
        result = self.memory_agent.sync_from_cross_module_records(
            db,
            profile_id=payload.profile_id,
            war_id=payload.war_id,
            visual_session_id=payload.visual_session_id,
        )
        db.commit()
        return result

    def get_memory_patterns(
        self,
        db: Session,
        *,
        profile_id: int | None = None,
        war_id: int | None = None,
    ) -> MemoryPatternSummary:
        profile = db.get(VillageProfile, profile_id) if profile_id is not None else None
        records = self.memory_agent.list_records(db, profile_id=profile_id, war_id=war_id)
        return self.memory_agent.extract_patterns(records, profile=profile)

    # ------------------------------------------------------------------
    # Economy Agent, Chief Reviewer & Orchestration
    # ------------------------------------------------------------------

    def generate_economy_plan(
        self,
        db: Session,
        payload: ProgressionPlanRequest,
    ) -> ProgressionPlanRead:
        profile = db.get(VillageProfile, payload.profile_id)
        if profile is None:
            raise NotFoundError("VillageProfile", payload.profile_id)
        upgrade_items = list(
            db.execute(
                select(VillageUpgradeItem)
                .where(VillageUpgradeItem.profile_id == profile.id)
                .order_by(VillageUpgradeItem.id.asc())
            )
            .scalars()
            .all()
        )
        records = self.memory_agent.list_records(
            db,
            profile_id=profile.id,
            war_id=payload.war_id or profile.war_id,
        )
        patterns = self.memory_agent.extract_patterns(records, profile=profile)
        _, _, war_ctx = self._load_module1_context(db, payload.war_id, profile=profile)
        m2_ctx = self._load_module2_context(
            db,
            visual_session_id=None,
            war_id=payload.war_id or profile.war_id,
        )
        war_ctx["active_strategy_heroes"] = m2_ctx.get("available_heroes", [])

        snapshot, _ = self.economy_agent.build_progression_plan(
            profile,
            upgrade_items,
            patterns=patterns,
            war_context=war_ctx,
            use_llm_enrichment=payload.use_llm_enrichment,
        )
        db.add(snapshot)
        db.commit()
        db.refresh(snapshot)
        return self._to_plan_read(snapshot)

    def _load_external_integration_context(
        self,
        db: Session,
        *,
        war_id: int | None,
    ) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
        """Collect provenance-separated contexts from Phase 8 subsystems."""
        wp_svc = WarPredictorService()
        wp_status = wp_svc.get_status(db).model_dump(mode="json")
        pred_logs = wp_svc.list_prediction_logs(db, war_id=war_id, limit=5) if war_id is not None else wp_svc.list_prediction_logs(db, limit=3)
        wp_status["latest_war_prediction"] = pred_logs[0] if pred_logs else None

        vision_ctx = {
            "detectors": get_audited_detector_registry(),
            "deploy_zone_status": DeployZoneSegmentationAdapter().get_status(),
        }
        game_ctx = {
            "game_data": get_game_data_registry().get_metadata(),
            "strategy_reference_audits": get_external_strategy_reference_audits(),
        }
        return wp_status, vision_ctx, game_ctx

    def run_chief_review(
        self,
        db: Session,
        payload: ChiefReviewRequest,
    ) -> ChiefReviewerReportRead:
        profile: VillageProfile | None = None
        if payload.profile_id is not None:
            profile = db.get(VillageProfile, payload.profile_id)
            if profile is None:
                raise NotFoundError("VillageProfile", payload.profile_id)
        else:
            profile = (
                db.execute(select(VillageProfile).order_by(VillageProfile.updated_at.desc()))
                .scalars()
                .first()
            )

        upgrade_items: list[VillageUpgradeItem] = []
        plan: ProgressionPlanSnapshot | None = None
        if profile is not None:
            upgrade_items = list(
                db.execute(
                    select(VillageUpgradeItem).where(VillageUpgradeItem.profile_id == profile.id)
                )
                .scalars()
                .all()
            )
            plan = (
                db.execute(
                    select(ProgressionPlanSnapshot)
                    .where(ProgressionPlanSnapshot.profile_id == profile.id)
                    .order_by(ProgressionPlanSnapshot.id.desc())
                )
                .scalars()
                .first()
            )

        target_war_id = payload.war_id or (profile.war_id if profile else None)
        war_intel, latest_opt, _ = self._load_module1_context(
            db,
            target_war_id,
            profile=profile,
        )
        m2_ctx = self._load_module2_context(
            db,
            visual_session_id=payload.visual_session_id,
            war_id=target_war_id,
        )
        records = self.memory_agent.list_records(
            db,
            profile_id=profile.id if profile else None,
            war_id=target_war_id,
        )
        patterns = self.memory_agent.extract_patterns(records, profile=profile)
        wp_ctx, vision_adapter_ctx, gd_ctx = self._load_external_integration_context(
            db, war_id=target_war_id
        )

        report, _ = self.chief_reviewer.review(
            profile=profile,
            upgrade_items=upgrade_items,
            plan=plan,
            memory_records=records,
            memory_patterns=patterns,
            war_intel=war_intel,
            latest_opt_run=latest_opt,
            visual_context=m2_ctx,
            war_predictor_context=wp_ctx,
            vision_adapter_context=vision_adapter_ctx,
            game_data_context=gd_ctx,
            use_llm_enrichment=payload.use_llm_enrichment,
        )
        db.add(report)
        db.commit()
        db.refresh(report)
        return self._to_chief_read(report)

    @staticmethod
    def _validate_economy_and_resources(
        profile: VillageProfile,
        upgrade_items: list[VillageUpgradeItem],
        plan: ProgressionPlanSnapshot,
    ) -> AgentExecutionRecord:
        """Deterministic Stage 4 gate: validate non-overlapping builders, owned magic items & bounds."""
        issues: list[str] = []
        evidence: list[str] = []

        # 1. Verify no builder slot double-booking in builder_schedule_json
        for alloc in plan.builder_schedule_json or []:
            slot = alloc.get("builder_slot")
            last_end = float(alloc.get("current_remaining_hours") or 0.0)
            for idx, item in enumerate(alloc.get("assigned_upgrades") or []):
                start_hr = float(item.get("start_hour", 0.0))
                if start_hr + 1e-6 < last_end:
                    issues.append(
                        f"Builder slot {slot} schedule overlap detected on item {item.get('name')}."
                    )
                dur = float(item.get("duration_hours") or 24.0)
                last_end = start_hr + dur
            evidence.append(
                f"Builder slot {slot}: validated {len(alloc.get('assigned_upgrades') or [])} sequential task(s)."
            )

        # 2. Verify Magic Item recommendations only reference owned items (owned_count > 0)
        owned_keys = {k.lower(): int(v) for k, v in (profile.magic_items_json or {}).items() if int(v) > 0}
        for m_rec in plan.magic_item_recommendations_json or []:
            item_name = str(m_rec.get("item_name", ""))
            if owned_keys.get(item_name.lower(), 0) <= 0:
                issues.append(f"Unowned Magic Item '{item_name}' leaked into recommendations.")
        evidence.append(
            f"Verified all {len(plan.magic_item_recommendations_json or [])} Magic Item suggestions exist in user's inventory."
        )

        # 3. Verify storage caps if provided
        if profile.gold is not None and profile.gold_storage_cap is not None and profile.gold > profile.gold_storage_cap:
            evidence.append(
                f"Entered Gold ({profile.gold:,}) exceeds storage cap ({profile.gold_storage_cap:,}); excess may reflect overflow."
            )

        return AgentExecutionRecord(
            agent_id="resource_progression_validator",
            task="Validate builder non-overlap, upgrade levels, storage sanity, and owned-only Magic Item guardrails.",
            input_references=[f"village_profile:{profile.id}", f"progression_plan:{plan.id}", f"items:{len(upgrade_items)}"],
            findings=[
                f"Validated {len(plan.builder_schedule_json or [])} builder slot schedules with zero double-booking."
                if not issues
                else f"Validation detected {len(issues)} structural violation(s)."
            ],
            evidence=evidence,
            recommendations=issues
            or ["Proceed to Chief Reviewer cross-module conflict and trade-off inspection."],
            confidence=0.95 if not issues else 0.4,
            warnings=issues + (["Blueprint marked provisional due to omitted timers/costs."] if plan.is_provisional else []),
            execution_status="FAILED" if issues else ("COMPLETED_WITH_WARNINGS" if plan.is_provisional else "COMPLETED"),
        )

    def orchestrate(
        self,
        db: Session,
        payload: Module3OrchestrateRequest,
    ) -> Module3OrchestrationRunRead:
        """Execute full Module 3 pipeline:
        VILLAGE_PROFILE -> MEMORY_AGENT -> ECONOMY_AGENT -> RESOURCE_AND_PROGRESSION_VALIDATION -> CHIEF_REVIEWER -> VILLAGE_PROGRESSION_BLUEPRINT.
        """
        profile = db.get(VillageProfile, payload.profile_id)
        if profile is None:
            raise NotFoundError("VillageProfile", payload.profile_id)

        target_war_id = payload.war_id or profile.war_id
        if payload.war_id is not None and db.get(War, payload.war_id) is None:
            raise NotFoundError("War", payload.war_id)

        # Stage 1: VILLAGE PROFILE snapshot
        completeness = compute_village_completeness(profile)
        profile_stage_record = AgentExecutionRecord(
            agent_id="village_profile_loader",
            task="Load persisted Village Profile, resource reserves, builders, lab, heroes, magic items, and queue.",
            input_references=[f"village_profile:{profile.id}"],
            findings=[
                f"Loaded {profile.player_name} (TH{profile.town_hall}, {profile.builders_total} builders, completeness {completeness.completeness_pct}%)."
            ],
            evidence=[
                f"Goal={profile.progression_goal}, Preferred Army={profile.preferred_army or 'unspecified'}",
                f"Available builders: {completeness.available_builders_count}/{profile.builders_total}",
            ],
            recommendations=(
                [f"Supply omitted fields ({', '.join(completeness.missing_fields)}) to remove provisional assumptions."]
                if completeness.missing_fields
                else ["Profile inventory complete for deterministic scheduling."]
            ),
            confidence=round(max(0.5, completeness.completeness_pct / 100.0), 2),
            warnings=completeness.warnings,
            execution_status="COMPLETED_WITH_WARNINGS" if completeness.missing_fields else "COMPLETED",
        )

        # Stage 2: MEMORY AGENT
        sync_res: MemorySyncResponse | None = None
        if payload.sync_memories:
            sync_res = self.memory_agent.sync_from_cross_module_records(
                db,
                profile_id=profile.id,
                war_id=target_war_id,
                visual_session_id=payload.visual_session_id,
            )
        records = self.memory_agent.list_records(
            db,
            profile_id=profile.id,
            war_id=target_war_id,
        )
        patterns = self.memory_agent.extract_patterns(records, profile=profile)
        memory_exec = self.memory_agent.execute_agent_step(
            db,
            profile,
            records,
            patterns,
            sync_result=sync_res,
        )

        # Load Module 1 & Module 2 contexts honestly
        war_intel, latest_opt, war_ctx = self._load_module1_context(
            db,
            target_war_id,
            profile=profile,
        )
        m2_ctx = self._load_module2_context(
            db,
            visual_session_id=payload.visual_session_id,
            war_id=target_war_id,
        )
        war_ctx["active_strategy_heroes"] = m2_ctx.get("available_heroes", [])

        # Stage 3: ECONOMY AGENT
        upgrade_items = list(
            db.execute(
                select(VillageUpgradeItem)
                .where(VillageUpgradeItem.profile_id == profile.id)
                .order_by(VillageUpgradeItem.id.asc())
            )
            .scalars()
            .all()
        )
        plan, economy_exec = self.economy_agent.build_progression_plan(
            profile,
            upgrade_items,
            patterns=patterns,
            war_context=war_ctx,
            use_llm_enrichment=payload.use_llm_enrichment,
        )
        db.add(plan)
        db.flush()

        # Stage 4: RESOURCE & PROGRESSION VALIDATION
        validation_exec = self._validate_economy_and_resources(profile, upgrade_items, plan)

        # Stage 5: CHIEF REVIEWER
        wp_ctx, vision_adapter_ctx, gd_ctx = self._load_external_integration_context(
            db, war_id=target_war_id
        )
        report, chief_exec = self.chief_reviewer.review(
            profile=profile,
            upgrade_items=upgrade_items,
            plan=plan,
            memory_records=records,
            memory_patterns=patterns,
            war_intel=war_intel,
            latest_opt_run=latest_opt,
            visual_context=m2_ctx,
            war_predictor_context=wp_ctx,
            vision_adapter_context=vision_adapter_ctx,
            game_data_context=gd_ctx,
            use_llm_enrichment=payload.use_llm_enrichment,
        )
        db.add(report)
        db.flush()

        # Record consolidated AI decision note inside Memory Agent (distinct from outcomes)
        self.memory_agent.create_record(
            db,
            MemoryRecordCreate(
                profile_id=profile.id,
                war_id=target_war_id,
                visual_session_id=m2_ctx.get("session_id"),
                category="AGENT_DECISIONS",
                title=f"Chief Command Run [{report.overall_verdict}]: {profile.player_name} TH{profile.town_hall}",
                source="module_3_chief_reviewer",
                verification_status="AI_RECOMMENDATION",
                confidence=report.confidence,
                content={
                    "progression_plan_id": plan.id,
                    "chief_report_id": report.id,
                    "verdict": report.overall_verdict,
                    "conflicts_count": len(report.conflicts_detected_json or []),
                    "is_provisional": plan.is_provisional,
                    "proposed_only": True,
                },
            ),
        )

        # Stage 6: VILLAGE PROGRESSION BLUEPRINT run record
        run_status = (
            "NEEDS_USER_APPROVAL"
            if report.overall_verdict == "CONFLICTS_DETECTED"
            or (report.decisions_requiring_approval_json or [])
            else (
                "COMPLETED_WITH_WARNINGS"
                if plan.is_provisional or (report.conflicts_detected_json or [])
                else "COMPLETED"
            )
        )
        agent_outputs = [
            profile_stage_record.model_dump(mode="json"),
            memory_exec.model_dump(mode="json"),
            economy_exec.model_dump(mode="json"),
            validation_exec.model_dump(mode="json"),
            chief_exec.model_dump(mode="json"),
        ]
        run = Module3AgentRun(
            profile_id=profile.id,
            war_id=target_war_id,
            visual_session_id=m2_ctx.get("session_id"),
            status=run_status,
            progression_plan_id=plan.id,
            chief_report_id=report.id,
            pipeline_stages_json=[
                "VILLAGE_PROFILE",
                "MEMORY_AGENT",
                "ECONOMY_AGENT",
                "RESOURCE_AND_PROGRESSION_VALIDATION",
                "CHIEF_REVIEWER",
                "VILLAGE_PROGRESSION_BLUEPRINT",
            ],
            agent_outputs_json=agent_outputs,
        )
        db.add(run)
        db.commit()
        db.refresh(run)
        return self._to_orchestration_read(run)

    # ------------------------------------------------------------------
    # Hydrated Workspace
    # ------------------------------------------------------------------

    def get_workspace(self, db: Session, profile_id: int) -> VillageWorkspaceDetail:
        profile = db.get(VillageProfile, profile_id)
        if profile is None:
            raise NotFoundError("VillageProfile", profile_id)

        snapshots = list(
            db.execute(
                select(ResourceSnapshot)
                .where(ResourceSnapshot.profile_id == profile.id)
                .order_by(ResourceSnapshot.id.desc())
            )
            .scalars()
            .all()
        )
        upgrades = list(
            db.execute(
                select(VillageUpgradeItem)
                .where(VillageUpgradeItem.profile_id == profile.id)
                .order_by(VillageUpgradeItem.id.asc())
            )
            .scalars()
            .all()
        )
        latest_plan = (
            db.execute(
                select(ProgressionPlanSnapshot)
                .where(ProgressionPlanSnapshot.profile_id == profile.id)
                .order_by(ProgressionPlanSnapshot.id.desc())
            )
            .scalars()
            .first()
        )
        latest_chief = (
            db.execute(
                select(ChiefReviewerReport)
                .where(ChiefReviewerReport.profile_id == profile.id)
                .order_by(ChiefReviewerReport.id.desc())
            )
            .scalars()
            .first()
        )
        latest_run = (
            db.execute(
                select(Module3AgentRun)
                .where(Module3AgentRun.profile_id == profile.id)
                .order_by(Module3AgentRun.id.desc())
            )
            .scalars()
            .first()
        )
        memories = self.memory_agent.list_records(
            db,
            profile_id=profile.id,
            war_id=profile.war_id,
        )
        patterns = self.memory_agent.extract_patterns(memories, profile=profile)
        _, latest_opt, war_ctx = self._load_module1_context(
            db,
            profile.war_id,
            profile=profile,
        )
        if latest_opt is not None and war_ctx:
            war_ctx["latest_solver_status"] = latest_opt.solver_status
            war_ctx["latest_opt_run_id"] = latest_opt.id
        m2_ctx = self._load_module2_context(
            db,
            visual_session_id=None,
            war_id=profile.war_id,
        )

        return VillageWorkspaceDetail(
            profile=self._to_profile_read(profile),
            linked_war_summary=war_ctx or None,
            linked_visual_session_summary=m2_ctx if m2_ctx.get("present") else None,
            resource_snapshots=[self._to_resource_read(s) for s in snapshots[:10]],
            upgrade_items=[self._to_upgrade_read(u) for u in upgrades],
            latest_plan=self._to_plan_read(latest_plan) if latest_plan else None,
            latest_chief_report=self._to_chief_read(latest_chief) if latest_chief else None,
            latest_orchestration=self._to_orchestration_read(latest_run) if latest_run else None,
            memory_records=[self._to_memory_read(m) for m in memories],
            memory_patterns=patterns,
        )
