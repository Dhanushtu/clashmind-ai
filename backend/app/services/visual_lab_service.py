"""Orchestration & persistence service for Module 2: Visual Counterfactual Attack Lab."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.battle_tactician import BattleTacticianAgent, compute_army_metrics
from app.agents.blueprint_builder import AttackBlueprintBuilder
from app.agents.gemini_provider import GeminiStructuredProvider
from app.agents.live_callout_engine import LiveCalloutEngine
from app.agents.scout_vision_agent import ScoutVisionAgent
from app.agents.threat_engine import ThreatIntelligenceEngine
from app.agents.visual_critic_agent import VisualCriticAgent
from app.agents.visual_counterfactual_engine import VisualCounterfactualEngine
from app.agents.visual_red_team_agent import VisualRedTeamAgent
from app.agents.visual_validator import VisualStrategyValidator
from app.core.exceptions import DomainValidationError, NotFoundError
from app.domain.coc_mechanics import BUILDING_SPECS, SUPPORTED_BUILDING_CLASSES
from app.models.visual_lab import (
    ArmyConfiguration,
    AttackBlueprint,
    BaseDetection,
    ConfirmedBaseLayout,
    ExtractedVideoFrame,
    LiveCalloutEvent,
    ScoutReportSnapshot,
    TacticalStrategy,
    ThreatMapSnapshot,
    UploadedMediaAsset,
    VisualCounterfactualScenario,
    VisualCriticReview,
    VisualOrchestrationRun,
    VisualRedTeamFinding,
    VisualSession,
    VisualValidationReport,
)
from app.models.war import EnemyTarget
from app.schemas.visual_lab import (
    AnalyzeVisualRequest,
    AnalyzeVisualResponse,
    ArmyConfigurationRead,
    ArmyConfigurationUpsertRequest,
    AttackBlueprintRead,
    ConfirmDetectionsRequest,
    ConfirmedLayoutRead,
    CounterfactualRunRequest,
    DeployZoneAnalysisRead,
    DetectionCreateRequest,
    DetectionRead,
    DetectionUpdateRequest,
    DetectorCapabilitiesRead,
    ExtractedVideoFrameRead,
    HeroEntry,
    ImageTransformRequest,
    LiveCalloutEventRead,
    MediaAssetRead,
    OrchestrateRequest,
    ScoutReportRead,
    SiegeEntry,
    SimilarBaseMatchItem,
    SimilarBaseSearchResponse,
    SpellEntry,
    StrategyGenerateRequest,
    TacticalStrategyRead,
    ThreatMapRead,
    TroopEntry,
    VideoProcessRequest,
    VisualCounterfactualRead,
    VisualCriticReviewRead,
    VisualOrchestrationRunRead,
    VisualRedTeamFindingRead,
    VisualSessionCreate,
    VisualSessionDetail,
    VisualSessionSummary,
    VisualValidationReportRead,
)
from app.services.war_service import resolve_war
from app.vision.coc_yolov8_adapter import (
    CocBaseRecognitionYoloAdapter,
    get_audited_detector_registry,
)
from app.vision.deploy_zone_adapter import DeployZoneSegmentationAdapter
from app.vision.detector import (
    HonestOpenCVScoutDetector,
    RawDetectionCandidate,
    build_building_detector,
    suppress_duplicate_detections,
)
from app.vision.similar_base_matcher import SimilarBaseProcrustesMatcher
from app.vision.storage import LocalVisualStorage


def _build_media_read(asset: UploadedMediaAsset, api_prefix: str = "/api/v1") -> MediaAssetRead:
    return MediaAssetRead(
        id=asset.id,
        session_id=asset.session_id,
        war_id=asset.war_id,
        media_type=asset.media_type,
        file_uuid=asset.file_uuid,
        original_filename=asset.original_filename,
        mime_type=asset.mime_type,
        file_size_bytes=asset.file_size_bytes,
        width=asset.width,
        height=asset.height,
        normalized_width=asset.normalized_width,
        normalized_height=asset.normalized_height,
        duration_seconds=asset.duration_seconds,
        fps=asset.fps,
        sha256_hex=asset.sha256_hex,
        processing_status=asset.processing_status,
        error_message=asset.error_message,
        telemetry_json=dict(asset.telemetry_json or {}),
        is_active=asset.is_active,
        image_url=(
            f"{api_prefix}/visual-lab/sessions/{asset.session_id}/media/{asset.id}/file"
            if asset.media_type == "image"
            else None
        ),
        created_at=asset.created_at,
    )


def _build_frame_read(frame: ExtractedVideoFrame, api_prefix: str = "/api/v1") -> ExtractedVideoFrameRead:
    return ExtractedVideoFrameRead(
        id=frame.id,
        session_id=frame.session_id,
        media_asset_id=frame.media_asset_id,
        frame_index=frame.frame_index,
        timestamp_seconds=frame.timestamp_seconds,
        width=frame.width,
        height=frame.height,
        dhash_hex=frame.dhash_hex,
        is_duplicate=frame.is_duplicate,
        detection_count=frame.detection_count,
        image_url=f"{api_prefix}/visual-lab/sessions/{frame.session_id}/frames/{frame.id}/file",
        created_at=frame.created_at,
    )


def _build_detection_read(det: BaseDetection) -> DetectionRead:
    prov: Any = (
        "VERIFIED_INPUT"
        if det.verification_status == "confirmed"
        else ("MISSING_INFORMATION" if det.building_class == "unclassified_structure" else "DERIVED_RESULT")
    )
    return DetectionRead(
        id=det.id,
        session_id=det.session_id,
        war_id=det.war_id,
        media_asset_id=det.media_asset_id,
        frame_id=det.frame_id,
        building_class=det.building_class,
        label=det.label,
        bbox_x=det.bbox_x,
        bbox_y=det.bbox_y,
        bbox_w=det.bbox_w,
        bbox_h=det.bbox_h,
        center_x=det.center_x,
        center_y=det.center_y,
        confidence=det.confidence,
        detection_source=det.detection_source,
        verification_status=det.verification_status,
        observation_status=(
            "CONFIRMED"
            if det.verification_status == "confirmed"
            else getattr(det, "observation_status", "UNCERTAIN")
        ),
        estimated_level=getattr(det, "estimated_level", None),
        threat_category=getattr(det, "threat_category", None),
        frame_timestamp_seconds=getattr(det, "frame_timestamp_seconds", None),
        is_manual_override=det.is_manual_override,
        notes=det.notes,
        provenance_tag=prov,
        created_at=det.created_at,
        updated_at=det.updated_at,
    )


def _build_threat_map_read(snap: ThreatMapSnapshot) -> ThreatMapRead:
    return ThreatMapRead(
        id=snap.id,
        session_id=snap.session_id,
        war_id=snap.war_id,
        mechanics_version=snap.mechanics_version,
        mechanics_source=snap.mechanics_source,
        coordinate_projection_note=snap.coordinate_projection_note,
        confirmed_building_count=snap.confirmed_building_count,
        defense_summary=dict(snap.defense_summary_json or {}),
        coverage_zones=list(snap.coverage_zones_json or []),
        overlapping_zones=list(snap.overlapping_zones_json or []),
        cc_range=dict(snap.cc_range_json or {}),
        candidate_entry_zones=list(snap.candidate_entry_zones_json or []),
        dangerous_path_regions=list(snap.dangerous_path_regions_json or []),
        missing_information=list(snap.missing_information_json or []),
        created_at=snap.created_at,
    )


def _build_army_read(army: ArmyConfiguration) -> ArmyConfigurationRead:
    t_space, s_space, warnings = compute_army_metrics(army)
    return ArmyConfigurationRead(
        id=army.id,
        session_id=army.session_id,
        war_id=army.war_id,
        troop_capacity_limit=army.troop_capacity_limit,
        spell_capacity_limit=army.spell_capacity_limit,
        player_town_hall=getattr(army, "player_town_hall", None),
        target_town_hall=getattr(army, "target_town_hall", None),
        attack_objective=getattr(army, "attack_objective", "3_star_push"),
        troops=[TroopEntry.model_validate(x) for x in (army.troops_json or [])],
        heroes=[HeroEntry.model_validate(x) for x in (army.heroes_json or [])],
        spells=[SpellEntry.model_validate(x) for x in (army.spells_json or [])],
        siege_machines=[SiegeEntry.model_validate(x) for x in (army.siege_machines_json or [])],
        clan_castle_troops=[TroopEntry.model_validate(x) for x in (army.clan_castle_troops_json or [])],
        strategy_preference=army.strategy_preference,
        notes=army.notes,
        computed_troop_housing=t_space,
        computed_spell_housing=s_space,
        unknown_unit_warnings=warnings,
        created_at=army.created_at,
        updated_at=army.updated_at,
    )


def _build_strategy_read(s: TacticalStrategy) -> TacticalStrategyRead:
    return TacticalStrategyRead.model_validate(
        {
            "id": s.id,
            "session_id": s.session_id,
            "war_id": s.war_id,
            "strategy_code": s.strategy_code,
            "name": s.name,
            "archetype": s.archetype,
            "revision_number": s.revision_number,
            "status": s.status,
            "generation_mode": s.generation_mode,
            "provenance_tag": s.provenance_tag,
            "recommended_army": dict(s.recommended_army_json or {}),
            "entry_point": dict(s.entry_point_json or {}),
            "funnel_plan": dict(s.funnel_plan_json or {}),
            "main_route": list(s.main_route_json or []),
            "alternative_route": list(s.alternative_route_json or []),
            "hero_sequence": list(s.hero_sequence_json or []),
            "siege_recommendation": s.siege_recommendation,
            "spell_stages": list(s.spell_stages_json or []),
            "deployment_stages": list(s.deployment_stages_json or []),
            "timing_windows": list(s.timing_windows_json or []),
            "threats_addressed": list(s.threats_addressed_json or []),
            "known_weaknesses": list(s.known_weaknesses_json or []),
            "required_assumptions": list(s.required_assumptions_json or []),
            "supporting_evidence": list(s.supporting_evidence_json or []),
            "explanations": dict(s.explanations_json or {}),
            "created_at": s.created_at,
        }
    )


def _build_finding_read(f: VisualRedTeamFinding) -> VisualRedTeamFindingRead:
    return VisualRedTeamFindingRead.model_validate(
        {
            "id": f.id,
            "session_id": f.session_id,
            "strategy_id": f.strategy_id,
            "war_id": f.war_id,
            "finding_code": f.finding_code,
            "category": f.category,
            "severity": f.severity,
            "trap_classification": f.trap_classification,
            "affected_route": f.affected_route,
            "affected_region": dict(f.affected_region_json or {}),
            "evidence": list(f.evidence_json or []),
            "risk_explanation": f.risk_explanation,
            "confidence": f.confidence,
            "mitigation": f.mitigation,
            "confirmed_status": f.confirmed_status,
            "rejects_strategy": f.rejects_strategy,
            "provenance_tag": f.provenance_tag,
            "created_at": f.created_at,
        }
    )


def _build_critic_read(c: VisualCriticReview) -> VisualCriticReviewRead:
    return VisualCriticReviewRead.model_validate(
        {
            "id": c.id,
            "session_id": c.session_id,
            "strategy_id": c.strategy_id,
            "war_id": c.war_id,
            "critique_summary": c.critique_summary,
            "verified_strengths": list(c.verified_strengths_json or []),
            "weaknesses": list(c.weaknesses_json or []),
            "unsupported_claims": list(c.unsupported_claims_json or []),
            "contradictions": list(c.contradictions_json or []),
            "missing_evidence": list(c.missing_evidence_json or []),
            "required_corrections": list(c.required_corrections_json or []),
            "unresolved_uncertainty": list(c.unresolved_uncertainty_json or []),
            "review_status": c.review_status,
            "generation_mode": c.generation_mode,
            "provenance_tag": c.provenance_tag,
            "created_at": c.created_at,
        }
    )


def _build_validation_read(v: VisualValidationReport) -> VisualValidationReportRead:
    verdict = "PASS" if v.status == "VALID" else ("FAIL" if v.status == "INVALID" else "WARNING")
    return VisualValidationReportRead.model_validate(
        {
            "id": v.id,
            "session_id": v.session_id,
            "strategy_id": v.strategy_id,
            "war_id": v.war_id,
            "status": v.status,
            "verdict": verdict,
            "checks": list(v.checks_json or []),
            "blocking_errors": list(v.blocking_errors_json or []),
            "warnings": list(v.warnings_json or []),
            "missing_requirements": list(v.missing_requirements_json or []),
            "validator_version": v.validator_version,
            "created_at": v.created_at,
        }
    )


def _build_scout_report_read(rep: ScoutReportSnapshot) -> ScoutReportRead:
    return ScoutReportRead(
        id=rep.id,
        session_id=rep.session_id,
        war_id=rep.war_id,
        media_asset_id=rep.media_asset_id,
        provider_used=rep.provider_used,
        analysis_status=rep.analysis_status,
        report=dict(rep.report_json or {}),
        created_at=rep.created_at,
    )


def _build_orchestration_read(run: VisualOrchestrationRun) -> VisualOrchestrationRunRead:
    return VisualOrchestrationRunRead(
        id=run.id,
        session_id=run.session_id,
        war_id=run.war_id,
        status=run.status,
        max_revisions=run.max_revisions,
        revisions_performed=run.revisions_performed,
        steps=list(run.steps_json or []),
        final_strategy_id=run.final_strategy_id,
        final_validation_status=run.final_validation_status,
        error_summary=run.error_summary,
        created_at=run.created_at,
    )


def _build_counterfactual_read(cf: VisualCounterfactualScenario) -> VisualCounterfactualRead:
    return VisualCounterfactualRead.model_validate(
        {
            "id": cf.id,
            "session_id": cf.session_id,
            "baseline_strategy_id": cf.baseline_strategy_id,
            "war_id": cf.war_id,
            "scenario_type": cf.scenario_type,
            "title": cf.title,
            "parameters": dict(cf.parameters_json or {}),
            "modified_strategy": dict(cf.modified_strategy_json or {}),
            "changed_decisions": list(cf.changed_decisions_json or []),
            "constraint_recheck": dict(cf.constraint_recheck_json or {}),
            "comparison_delta": dict(cf.comparison_delta_json or {}),
            "explanation": cf.explanation,
            "provenance_tag": cf.provenance_tag,
            "created_at": cf.created_at,
        }
    )


class VisualLabService:
    """Complete stateful service coordinating all Module 2 visual intelligence workflows."""

    def __init__(
        self,
        *,
        storage: LocalVisualStorage | None = None,
        gemini_provider: GeminiStructuredProvider | None = None,
    ) -> None:
        self.storage = storage or LocalVisualStorage()
        self.gemini = gemini_provider or GeminiStructuredProvider()
        self.detector = build_building_detector()
        self.scout_agent = ScoutVisionAgent(detector=self.detector, gemini_provider=self.gemini)
        self.threat_engine = ThreatIntelligenceEngine()
        self.tactician = BattleTacticianAgent(self.gemini)
        self.red_team = VisualRedTeamAgent()
        self.critic = VisualCriticAgent(self.gemini)
        self.validator = VisualStrategyValidator()
        self.counterfactual_engine = VisualCounterfactualEngine()
        self.blueprint_builder = AttackBlueprintBuilder()
        self.live_engine = LiveCalloutEngine(self.storage)
        self.similar_base_matcher = SimilarBaseProcrustesMatcher()
        self.deploy_zone_adapter = DeployZoneSegmentationAdapter()

    def _get_session_or_404(self, db: Session, session_id: int) -> VisualSession:
        session = db.get(VisualSession, session_id)
        if session is None:
            raise NotFoundError("VisualSession", session_id)
        return session

    def get_capabilities(self) -> DetectorCapabilitiesRead:
        caps = self.detector.get_capabilities()
        return DetectorCapabilitiesRead(
            detector_mode=caps.detector_mode,
            automatic_model_available=caps.automatic_model_available,
            model_name=caps.model_name,
            model_source=caps.model_source,
            model_license=caps.model_license,
            supported_classes=caps.supported_classes,
            limitations=caps.limitations,
            available_adapters=get_audited_detector_registry(),
            deploy_zone_status=self.deploy_zone_adapter.get_status(),
        )

    def _resolve_detector_for_request(self, adapter_name: str):
        if adapter_name == "opencv_honest":
            return HonestOpenCVScoutDetector()
        if adapter_name == "coc_base_rec_yolov8s_apache2":
            adapter = CocBaseRecognitionYoloAdapter()
            avail, reason = adapter.is_available()
            if not avail:
                raise DomainValidationError(
                    f"Requested Apache-2.0 YOLOv8s detector adapter is unavailable: {reason}"
                )
            return adapter
        return self.detector

    def create_session(self, db: Session, payload: VisualSessionCreate) -> VisualSessionSummary:
        war = resolve_war(db, payload.war_id)
        if payload.enemy_target_id is not None:
            target = db.get(EnemyTarget, payload.enemy_target_id)
            if target is None:
                raise NotFoundError("EnemyTarget", payload.enemy_target_id)
            if target.war_id != war.id:
                raise DomainValidationError(
                    f"Cross-war isolation error: EnemyTarget {target.id} belongs to war_id={target.war_id}, not war_id={war.id}."
                )

        caps = self.detector.get_capabilities()
        p_status = self.gemini.provider_status()
        session = VisualSession(
            war_id=war.id,
            enemy_target_id=payload.enemy_target_id,
            title=payload.title,
            input_mode=payload.input_mode,
            status="created",
            detector_mode=caps.detector_mode,
            automatic_model_available=caps.automatic_model_available,
            llm_mode=p_status.mode,
            notes=payload.notes,
        )
        db.add(session)
        db.commit()
        db.refresh(session)
        return VisualSessionSummary(
            id=session.id,
            war_id=session.war_id,
            enemy_target_id=session.enemy_target_id,
            title=session.title,
            input_mode=session.input_mode,
            status=session.status,
            detector_mode=session.detector_mode,
            automatic_model_available=session.automatic_model_available,
            llm_mode=session.llm_mode,
            created_at=session.created_at,
            updated_at=session.updated_at,
        )

    def list_sessions(self, db: Session, war_id: int | None = None) -> list[VisualSessionSummary]:
        stmt = select(VisualSession).order_by(VisualSession.created_at.desc(), VisualSession.id.desc())
        if war_id is not None:
            stmt = stmt.where(VisualSession.war_id == war_id)
        rows = db.scalars(stmt).all()
        return [
            VisualSessionSummary(
                id=s.id,
                war_id=s.war_id,
                enemy_target_id=s.enemy_target_id,
                title=s.title,
                input_mode=s.input_mode,
                status=s.status,
                detector_mode=s.detector_mode,
                automatic_model_available=s.automatic_model_available,
                llm_mode=s.llm_mode,
                created_at=s.created_at,
                updated_at=s.updated_at,
            )
            for s in rows
        ]

    def get_session_detail(self, db: Session, session_id: int) -> VisualSessionDetail:
        session = self._get_session_or_404(db, session_id)
        war = resolve_war(db, session.war_id)
        target = db.get(EnemyTarget, session.enemy_target_id) if session.enemy_target_id else None

        media_rows = db.scalars(
            select(UploadedMediaAsset)
            .where(UploadedMediaAsset.session_id == session.id)
            .order_by(UploadedMediaAsset.created_at.desc(), UploadedMediaAsset.id.desc())
        ).all()
        active_media = next(
            (m for m in media_rows if m.id == session.active_media_id),
            next((m for m in media_rows if m.is_active), media_rows[0] if media_rows else None),
        )
        frames = db.scalars(
            select(ExtractedVideoFrame)
            .where(ExtractedVideoFrame.session_id == session.id)
            .order_by(ExtractedVideoFrame.frame_index.asc())
        ).all()
        detections = db.scalars(
            select(BaseDetection)
            .where(BaseDetection.session_id == session.id)
            .order_by(BaseDetection.id.asc())
        ).all()
        confirmed_layout = db.scalar(
            select(ConfirmedBaseLayout)
            .where(ConfirmedBaseLayout.session_id == session.id)
            .order_by(ConfirmedBaseLayout.id.desc())
        )
        threat_snap = db.scalar(
            select(ThreatMapSnapshot)
            .where(ThreatMapSnapshot.session_id == session.id)
            .order_by(ThreatMapSnapshot.id.desc())
        )
        army = db.scalar(
            select(ArmyConfiguration)
            .where(ArmyConfiguration.session_id == session.id)
            .order_by(ArmyConfiguration.id.desc())
        )
        strategies = db.scalars(
            select(TacticalStrategy)
            .where(TacticalStrategy.session_id == session.id)
            .order_by(TacticalStrategy.id.desc())
        ).all()
        findings = db.scalars(
            select(VisualRedTeamFinding)
            .where(VisualRedTeamFinding.session_id == session.id)
            .order_by(VisualRedTeamFinding.id.desc())
        ).all()
        critics = db.scalars(
            select(VisualCriticReview)
            .where(VisualCriticReview.session_id == session.id)
            .order_by(VisualCriticReview.id.desc())
        ).all()
        validations = db.scalars(
            select(VisualValidationReport)
            .where(VisualValidationReport.session_id == session.id)
            .order_by(VisualValidationReport.id.desc())
        ).all()
        counterfactuals = db.scalars(
            select(VisualCounterfactualScenario)
            .where(VisualCounterfactualScenario.session_id == session.id)
            .order_by(VisualCounterfactualScenario.id.desc())
        ).all()
        latest_blueprint = db.scalar(
            select(AttackBlueprint)
            .where(AttackBlueprint.session_id == session.id)
            .order_by(AttackBlueprint.id.desc())
        )
        callouts = db.scalars(
            select(LiveCalloutEvent)
            .where(LiveCalloutEvent.session_id == session.id)
            .order_by(LiveCalloutEvent.id.desc())
            .limit(40)
        ).all()
        latest_scout = db.scalar(
            select(ScoutReportSnapshot)
            .where(ScoutReportSnapshot.session_id == session.id)
            .order_by(ScoutReportSnapshot.id.desc())
        )
        latest_orch = db.scalar(
            select(VisualOrchestrationRun)
            .where(VisualOrchestrationRun.session_id == session.id)
            .order_by(VisualOrchestrationRun.id.desc())
        )

        p_status = self.gemini.provider_status()
        return VisualSessionDetail(
            session=VisualSessionSummary(
                id=session.id,
                war_id=session.war_id,
                enemy_target_id=session.enemy_target_id,
                title=session.title,
                input_mode=session.input_mode,
                status=session.status,
                detector_mode=session.detector_mode,
                automatic_model_available=session.automatic_model_available,
                llm_mode=session.llm_mode,
                created_at=session.created_at,
                updated_at=session.updated_at,
            ),
            war_name=f"{war.name} ({war.clan_name} vs {war.opponent_name})",
            target_label=(f"#{target.map_position} {target.name} (TH{target.town_hall})" if target else None),
            capabilities=self.get_capabilities(),
            llm_status={
                "configured": p_status.configured,
                "mode": p_status.mode,
                "model": p_status.model,
                "note": p_status.note,
            },
            active_media=_build_media_read(active_media) if active_media else None,
            media_assets=[_build_media_read(m) for m in media_rows],
            extracted_frames=[_build_frame_read(f) for f in frames],
            detections=[_build_detection_read(d) for d in detections],
            confirmed_layout=(
                ConfirmedLayoutRead(
                    id=confirmed_layout.id,
                    session_id=confirmed_layout.session_id,
                    war_id=confirmed_layout.war_id,
                    layout_version=confirmed_layout.layout_version,
                    confirmed_by=confirmed_layout.confirmed_by,
                    detection_ids=list(confirmed_layout.detection_ids_json or []),
                    confirmed_buildings=list(confirmed_layout.confirmed_buildings_json or []),
                    created_at=confirmed_layout.created_at,
                )
                if confirmed_layout
                else None
            ),
            latest_scout_report=_build_scout_report_read(latest_scout) if latest_scout else None,
            threat_map=_build_threat_map_read(threat_snap) if threat_snap else None,
            army_config=_build_army_read(army) if army else None,
            strategies=[_build_strategy_read(s) for s in strategies],
            red_team_findings=[_build_finding_read(f) for f in findings],
            critic_reviews=[_build_critic_read(c) for c in critics],
            validation_reports=[_build_validation_read(v) for v in validations],
            counterfactuals=[_build_counterfactual_read(cf) for cf in counterfactuals],
            latest_blueprint=(
                AttackBlueprintRead(
                    id=latest_blueprint.id,
                    session_id=latest_blueprint.session_id,
                    strategy_id=latest_blueprint.strategy_id,
                    war_id=latest_blueprint.war_id,
                    media_asset_id=latest_blueprint.media_asset_id,
                    blueprint_version=latest_blueprint.blueprint_version,
                    validation_status=latest_blueprint.validation_status,
                    layers=dict(latest_blueprint.layers_json or {}),
                    created_at=latest_blueprint.created_at,
                )
                if latest_blueprint
                else None
            ),
            latest_orchestration=_build_orchestration_read(latest_orch) if latest_orch else None,
            live_callouts=[
                LiveCalloutEventRead(
                    id=ev.id,
                    session_id=ev.session_id,
                    strategy_id=ev.strategy_id,
                    war_id=ev.war_id,
                    event_code=ev.event_code,
                    callout_text=ev.callout_text,
                    related_stage=ev.related_stage,
                    evidence_source=ev.evidence_source,
                    confidence=ev.confidence,
                    processing_mode=ev.processing_mode,
                    is_uncertain=ev.is_uncertain,
                    frame_metrics=dict(ev.frame_metrics_json or {}),
                    created_at=ev.created_at,
                )
                for ev in callouts
            ],
        )

    def upload_screenshot(
        self,
        db: Session,
        *,
        session_id: int,
        raw_bytes: bytes,
        original_filename: str | None,
    ) -> MediaAssetRead:
        session = self._get_session_or_404(db, session_id)
        stored = self.storage.save_screenshot(
            session_id=session.id,
            raw_bytes=raw_bytes,
            original_filename=original_filename,
        )
        # Deactivate prior image assets so replace flow is clean while keeping history.
        prior_images = db.scalars(
            select(UploadedMediaAsset).where(
                UploadedMediaAsset.session_id == session.id,
                UploadedMediaAsset.media_type == "image",
                UploadedMediaAsset.is_active.is_(True),
            )
        ).all()
        for prev in prior_images:
            prev.is_active = False

        asset = UploadedMediaAsset(
            session_id=session.id,
            war_id=session.war_id,
            media_type="image",
            file_uuid=stored.file_uuid,
            original_filename=stored.original_filename,
            stored_relative_path=stored.stored_relative_path,
            mime_type=stored.mime_type,
            file_size_bytes=stored.file_size_bytes,
            width=stored.width,
            height=stored.height,
            normalized_width=stored.normalized_width,
            normalized_height=stored.normalized_height,
            sha256_hex=stored.sha256_hex,
            processing_status="ready",
            telemetry_json=stored.telemetry,
            is_active=True,
        )
        db.add(asset)
        db.flush()
        session.active_media_id = asset.id
        session.input_mode = "screenshot"
        session.status = "media_uploaded"
        db.commit()
        db.refresh(asset)
        return _build_media_read(asset)

    def upload_video(
        self,
        db: Session,
        *,
        session_id: int,
        raw_bytes: bytes,
        original_filename: str | None,
    ) -> MediaAssetRead:
        session = self._get_session_or_404(db, session_id)
        stored = self.storage.save_video(
            session_id=session.id,
            raw_bytes=raw_bytes,
            original_filename=original_filename,
        )
        prior_videos = db.scalars(
            select(UploadedMediaAsset).where(
                UploadedMediaAsset.session_id == session.id,
                UploadedMediaAsset.media_type == "video",
                UploadedMediaAsset.is_active.is_(True),
            )
        ).all()
        for prev in prior_videos:
            prev.is_active = False

        asset = UploadedMediaAsset(
            session_id=session.id,
            war_id=session.war_id,
            media_type="video",
            file_uuid=stored.file_uuid,
            original_filename=stored.original_filename,
            stored_relative_path=stored.stored_relative_path,
            mime_type=stored.mime_type,
            file_size_bytes=stored.file_size_bytes,
            width=stored.width,
            height=stored.height,
            normalized_width=stored.width,
            normalized_height=stored.height,
            duration_seconds=stored.duration_seconds,
            fps=stored.fps,
            sha256_hex=stored.sha256_hex,
            processing_status="uploaded",
            telemetry_json=stored.telemetry,
            is_active=True,
        )
        db.add(asset)
        db.flush()
        session.active_media_id = asset.id
        session.input_mode = "video"
        session.status = "media_uploaded"
        db.commit()
        db.refresh(asset)
        return _build_media_read(asset)

    def process_video_frames(
        self,
        db: Session,
        *,
        session_id: int,
        payload: VideoProcessRequest,
    ) -> list[ExtractedVideoFrameRead]:
        session = self._get_session_or_404(db, session_id)
        stmt = select(UploadedMediaAsset).where(
            UploadedMediaAsset.session_id == session.id,
            UploadedMediaAsset.media_type == "video",
        )
        if payload.media_asset_id is not None:
            stmt = stmt.where(UploadedMediaAsset.id == payload.media_asset_id)
        asset = db.scalar(stmt.order_by(UploadedMediaAsset.id.desc()))
        if asset is None:
            raise NotFoundError("VideoAsset", payload.media_asset_id or "latest")

        asset.processing_status = "processing"
        db.commit()
        try:
            extracted = self.storage.extract_video_frames(
                session_id=session.id,
                video_relative_path=asset.stored_relative_path,
                sample_fps=payload.sample_fps,
                max_frames=payload.max_frames,
                dedup_hamming_threshold=payload.dedup_hamming_threshold,
            )
            # Replace previous frames for this video asset cleanly.
            old_frames = db.scalars(
                select(ExtractedVideoFrame).where(ExtractedVideoFrame.media_asset_id == asset.id)
            ).all()
            for old in old_frames:
                db.delete(old)

            saved_rows: list[ExtractedVideoFrame] = []
            for item in extracted:
                row = ExtractedVideoFrame(
                    session_id=session.id,
                    media_asset_id=asset.id,
                    war_id=session.war_id,
                    frame_index=item.frame_index,
                    timestamp_seconds=item.timestamp_seconds,
                    stored_relative_path=item.stored_relative_path,
                    width=item.width,
                    height=item.height,
                    dhash_hex=item.dhash_hex,
                    is_duplicate=item.is_duplicate,
                    detection_count=0,
                )
                db.add(row)
                saved_rows.append(row)

            asset.processing_status = "ready"
            db.commit()
            for row in saved_rows:
                db.refresh(row)
            return [_build_frame_read(r) for r in saved_rows]
        except Exception as exc:
            asset.processing_status = "failed"
            asset.error_message = str(exc)
            db.commit()
            raise

    def get_media_file_path(self, db: Session, session_id: int, asset_id: int) -> tuple[Path, str]:
        self._get_session_or_404(db, session_id)
        asset = db.get(UploadedMediaAsset, asset_id)
        if asset is None or asset.session_id != session_id:
            raise NotFoundError("UploadedMediaAsset", asset_id)
        return self.storage.resolve_safe_path(asset.stored_relative_path), asset.mime_type

    def get_frame_file_path(self, db: Session, session_id: int, frame_id: int) -> tuple[Path, str]:
        self._get_session_or_404(db, session_id)
        frame = db.get(ExtractedVideoFrame, frame_id)
        if frame is None or frame.session_id != session_id:
            raise NotFoundError("ExtractedVideoFrame", frame_id)
        return self.storage.resolve_safe_path(frame.stored_relative_path), "image/jpeg"

    def transform_screenshot(
        self,
        db: Session,
        *,
        session_id: int,
        asset_id: int,
        payload: ImageTransformRequest,
    ) -> MediaAssetRead:
        session = self._get_session_or_404(db, session_id)
        src_asset = db.get(UploadedMediaAsset, asset_id)
        if src_asset is None or src_asset.session_id != session.id or src_asset.media_type != "image":
            raise NotFoundError("UploadedMediaAsset", asset_id)

        stored = self.storage.transform_screenshot(
            session_id=session.id,
            source_relative_path=src_asset.stored_relative_path,
            original_filename=f"cropped_{src_asset.original_filename}",
            rotate_degrees=payload.rotate_degrees,
            crop_x=payload.crop_x,
            crop_y=payload.crop_y,
            crop_w=payload.crop_w,
            crop_h=payload.crop_h,
        )
        prior_images = db.scalars(
            select(UploadedMediaAsset).where(
                UploadedMediaAsset.session_id == session.id,
                UploadedMediaAsset.media_type == "image",
                UploadedMediaAsset.is_active.is_(True),
            )
        ).all()
        for prev in prior_images:
            prev.is_active = False

        asset = UploadedMediaAsset(
            session_id=session.id,
            war_id=session.war_id,
            media_type="image",
            file_uuid=stored.file_uuid,
            original_filename=stored.original_filename,
            stored_relative_path=stored.stored_relative_path,
            mime_type=stored.mime_type,
            file_size_bytes=stored.file_size_bytes,
            width=stored.width,
            height=stored.height,
            normalized_width=stored.normalized_width,
            normalized_height=stored.normalized_height,
            sha256_hex=stored.sha256_hex,
            processing_status="ready",
            telemetry_json=stored.telemetry,
            is_active=True,
        )
        db.add(asset)
        db.flush()
        session.active_media_id = asset.id
        db.commit()
        db.refresh(asset)
        return _build_media_read(asset)

    def _save_scout_report(
        self,
        db: Session,
        *,
        session: VisualSession,
        media_asset_id: int | None,
        report_dict: dict[str, Any],
    ) -> ScoutReportSnapshot:
        row = ScoutReportSnapshot(
            session_id=session.id,
            war_id=session.war_id,
            media_asset_id=media_asset_id,
            provider_used=str(report_dict.get("provider_used", "opencv_roi_proposer")),
            analysis_status=str(report_dict.get("analysis_status", "OK")),
            report_json=report_dict,
        )
        db.add(row)
        db.flush()
        return row

    def get_latest_scout_report(self, db: Session, session_id: int) -> ScoutReportRead:
        session = self._get_session_or_404(db, session_id)
        rep = db.scalar(
            select(ScoutReportSnapshot)
            .where(ScoutReportSnapshot.session_id == session.id)
            .order_by(ScoutReportSnapshot.id.desc())
        )
        if rep is None:
            dets = db.scalars(select(BaseDetection).where(BaseDetection.session_id == session.id)).all()
            report_dict = self.scout_agent.build_scout_report(detections=dets)
            rep = self._save_scout_report(
                db, session=session, media_asset_id=session.active_media_id, report_dict=report_dict
            )
            db.commit()
            db.refresh(rep)
        return _build_scout_report_read(rep)

    def analyze_visual_input(
        self,
        db: Session,
        *,
        session_id: int,
        payload: AnalyzeVisualRequest,
    ) -> AnalyzeVisualResponse:
        session = self._get_session_or_404(db, session_id)
        if payload.media_asset_id is not None:
            asset = db.get(UploadedMediaAsset, payload.media_asset_id)
            if asset is None or asset.session_id != session.id:
                raise NotFoundError("UploadedMediaAsset", payload.media_asset_id)
        else:
            asset = db.scalar(
                select(UploadedMediaAsset)
                .where(UploadedMediaAsset.session_id == session.id, UploadedMediaAsset.is_active.is_(True))
                .order_by(UploadedMediaAsset.id.desc())
            )
        if asset is None:
            raise DomainValidationError("Upload a screenshot or video first before running Scout analysis.")

        selected_detector = self._resolve_detector_for_request(payload.detector_adapter)
        sel_caps = selected_detector.get_capabilities()
        caps = self.get_capabilities()
        if payload.detector_adapter != "auto":
            caps = DetectorCapabilitiesRead(
                detector_mode=sel_caps.detector_mode,
                automatic_model_available=sel_caps.automatic_model_available,
                model_name=sel_caps.model_name,
                model_source=sel_caps.model_source,
                model_license=sel_caps.model_license,
                supported_classes=sel_caps.supported_classes,
                limitations=sel_caps.limitations,
                available_adapters=caps.available_adapters,
                deploy_zone_status=caps.deploy_zone_status,
            )
        annotated_candidates: list[tuple[RawDetectionCandidate, int | None, float | None]] = []
        vision_payload: dict[str, Any] | None = None
        provider_used = caps.detector_mode
        provider_error: str | None = None
        image_passed = False
        frame_sources: list[dict[str, Any]] = []

        if asset.media_type == "image":
            bgr = self.storage.decode_image_path(asset.stored_relative_path)
            result = self.scout_agent.analyze_image(
                bgr,
                include_unclassified_proposals=payload.include_unclassified_proposals,
                max_proposals=payload.max_proposals,
                use_multimodal_vision=payload.use_multimodal_vision,
                detector_override=selected_detector,
            )
            vision_payload = result["vision_payload"]
            provider_used = result["provider_used"]
            provider_error = result["provider_error"]
            image_passed = bool(result["image_passed_to_model"])
            for cand in result["candidates"]:
                annotated_candidates.append((cand, None, None))
        else:
            frames = db.scalars(
                select(ExtractedVideoFrame)
                .where(
                    ExtractedVideoFrame.media_asset_id == asset.id,
                    ExtractedVideoFrame.is_duplicate.is_(False),
                )
                .order_by(ExtractedVideoFrame.frame_index.asc())
            ).all()
            if not frames:
                raise DomainValidationError("Process video frames before running multi-frame Scout analysis.")

            collected_by_key: list[tuple[RawDetectionCandidate, int | None, float | None]] = []
            for frame in frames[:6]:
                bgr = self.storage.decode_image_path(frame.stored_relative_path)
                res = self.scout_agent.analyze_image(
                    bgr,
                    include_unclassified_proposals=payload.include_unclassified_proposals,
                    max_proposals=payload.max_proposals,
                    use_multimodal_vision=payload.use_multimodal_vision,
                    detector_override=selected_detector,
                )
                if vision_payload is None and res["vision_payload"] is not None:
                    vision_payload = res["vision_payload"]
                provider_used = res["provider_used"]
                if res["provider_error"] and not provider_error:
                    provider_error = res["provider_error"]
                image_passed = image_passed or bool(res["image_passed_to_model"])

                frame_cands: list[RawDetectionCandidate] = res["candidates"]
                frame.detection_count = len(frame_cands)
                frame_sources.append(
                    {
                        "frame_id": frame.id,
                        "frame_index": frame.frame_index,
                        "timestamp_seconds": frame.timestamp_seconds,
                        "detection_count": len(frame_cands),
                    }
                )
                for c in frame_cands:
                    collected_by_key.append((c, frame.id, frame.timestamp_seconds))

            deduped = suppress_duplicate_detections([item[0] for item in collected_by_key])[: payload.max_proposals]
            for c in deduped:
                matched = next((item for item in collected_by_key if item[0] == c), (c, frames[0].id, frames[0].timestamp_seconds))
                annotated_candidates.append((c, matched[1], matched[2]))

        # Remove ONLY previous unconfirmed automatic proposals; NEVER wipe user manual/confirmed detections!
        existing_auto = db.scalars(
            select(BaseDetection).where(
                BaseDetection.session_id == session.id,
                BaseDetection.is_manual_override.is_(False),
                BaseDetection.verification_status != "confirmed",
            )
        ).all()
        for row in existing_auto:
            db.delete(row)

        for cand, cand_frame_id, cand_ts in annotated_candidates:
            spec = BUILDING_SPECS.get(cand.building_class)
            db.add(
                BaseDetection(
                    session_id=session.id,
                    war_id=session.war_id,
                    media_asset_id=asset.id,
                    frame_id=cand_frame_id,
                    building_class=cand.building_class,
                    label=cand.label,
                    bbox_x=cand.bbox_x,
                    bbox_y=cand.bbox_y,
                    bbox_w=cand.bbox_w,
                    bbox_h=cand.bbox_h,
                    center_x=cand.center_x,
                    center_y=cand.center_y,
                    confidence=cand.confidence,
                    detection_source=cand.detection_source,
                    verification_status=cand.verification_status,
                    observation_status=cand.observation_status,
                    estimated_level=cand.estimated_level,
                    threat_category=cand.threat_category or (spec.category if spec else "unclassified"),
                    frame_timestamp_seconds=cand_ts,
                    is_manual_override=False,
                    notes=(
                        f"{cand.notes or ''} [frame @{cand_ts:.2f}s]"
                        if cand_ts is not None
                        else cand.notes
                    ),
                )
            )

        session.status = "analyzed"
        db.flush()
        all_dets = db.scalars(
            select(BaseDetection).where(BaseDetection.session_id == session.id).order_by(BaseDetection.id.asc())
        ).all()

        report_dict = self.scout_agent.build_scout_report(
            detections=all_dets,
            vision_payload=vision_payload,
            provider_used=provider_used,
            provider_error=provider_error,
            image_passed_to_model=image_passed,
            frame_sources=frame_sources,
        )
        rep_row = self._save_scout_report(
            db,
            session=session,
            media_asset_id=asset.id,
            report_dict=report_dict,
        )

        db.commit()
        db.refresh(rep_row)

        if provider_used.startswith("gemini_vision:"):
            disclosure = (
                f"Multimodal Vision Scout ({provider_used}) inspected actual image pixels and extracted "
                f"{len(annotated_candidates)} structure observation(s) tagged PROBABLE/UNCERTAIN awaiting human review."
            )
        elif caps.automatic_model_available:
            disclosure = "Automatic trained CoC classifier active: verify detections before locking plan."
        elif provider_error:
            disclosure = (
                f"{provider_error} Returned {len(annotated_candidates)} structural OpenCV ROI proposal(s) (`unclassified_structure`)."
            )
        else:
            disclosure = (
                "No multimodal API key or trained CoC weights configured; Scout ran OpenCV HSV/gradient structural "
                f"decomposition and returned {len(annotated_candidates)} discrete ROI proposal(s) (`unclassified_structure`) "
                "for human labeling."
            )

        return AnalyzeVisualResponse(
            session_id=session.id,
            media_asset=_build_media_read(asset),
            capabilities=caps,
            detections=[_build_detection_read(d) for d in all_dets],
            scout_report=_build_scout_report_read(rep_row),
            disclosure=disclosure,
        )

    def list_detections(self, db: Session, session_id: int) -> list[DetectionRead]:
        self._get_session_or_404(db, session_id)
        rows = db.scalars(
            select(BaseDetection).where(BaseDetection.session_id == session_id).order_by(BaseDetection.id.asc())
        ).all()
        return [_build_detection_read(r) for r in rows]

    def create_manual_detection(
        self, db: Session, *, session_id: int, payload: DetectionCreateRequest
    ) -> DetectionRead:
        session = self._get_session_or_404(db, session_id)
        media_id = payload.media_asset_id or session.active_media_id
        if media_id is not None:
            asset = db.get(UploadedMediaAsset, media_id)
            if asset is None or asset.session_id != session.id:
                raise NotFoundError("UploadedMediaAsset", media_id)

        cx = round(min(1.0, payload.bbox_x + payload.bbox_w / 2.0), 4)
        cy = round(min(1.0, payload.bbox_y + payload.bbox_h / 2.0), 4)
        display_label = payload.label.strip() if payload.label else payload.building_class.replace("_", " ").title()
        ver_status = (
            "needs_classification"
            if payload.building_class == "unclassified_structure"
            else ("confirmed" if payload.confirm_immediately else "unverified")
        )
        obs_status = (
            payload.observation_status
            if payload.observation_status is not None
            else (
                "UNCERTAIN"
                if payload.building_class == "unclassified_structure"
                else ("CONFIRMED" if payload.confirm_immediately else "PROBABLE")
            )
        )
        spec = BUILDING_SPECS.get(payload.building_class)
        det = BaseDetection(
            session_id=session.id,
            war_id=session.war_id,
            media_asset_id=media_id,
            building_class=payload.building_class,
            label=display_label,
            bbox_x=round(payload.bbox_x, 4),
            bbox_y=round(payload.bbox_y, 4),
            bbox_w=round(payload.bbox_w, 4),
            bbox_h=round(payload.bbox_h, 4),
            center_x=cx,
            center_y=cy,
            confidence=1.0,
            detection_source="user_manual",
            verification_status=ver_status,
            observation_status=obs_status,
            estimated_level=payload.estimated_level,
            threat_category=spec.category if spec else "unclassified",
            is_manual_override=True,
            notes=payload.notes,
        )
        db.add(det)
        db.flush()
        all_dets = db.scalars(select(BaseDetection).where(BaseDetection.session_id == session.id)).all()
        self._save_scout_report(
            db,
            session=session,
            media_asset_id=media_id,
            report_dict=self.scout_agent.build_scout_report(detections=all_dets, provider_used="user_manual+scout"),
        )
        db.commit()
        db.refresh(det)
        return _build_detection_read(det)

    def update_detection(
        self,
        db: Session,
        *,
        session_id: int,
        detection_id: int,
        payload: DetectionUpdateRequest,
    ) -> DetectionRead:
        session = self._get_session_or_404(db, session_id)
        det = db.get(BaseDetection, detection_id)
        if det is None or det.session_id != session.id:
            raise NotFoundError("BaseDetection", detection_id)

        bx = payload.bbox_x if payload.bbox_x is not None else det.bbox_x
        by = payload.bbox_y if payload.bbox_y is not None else det.bbox_y
        bw = payload.bbox_w if payload.bbox_w is not None else det.bbox_w
        bh = payload.bbox_h if payload.bbox_h is not None else det.bbox_h
        if bx + bw > 1.001 or by + bh > 1.001:
            raise DomainValidationError("Updated bounding box exceeds [0.0, 1.0] bounds.")

        if payload.building_class is not None:
            det.building_class = payload.building_class
            if payload.label is None or not payload.label.strip():
                det.label = payload.building_class.replace("_", " ").title()
        if payload.label is not None and payload.label.strip():
            det.label = payload.label.strip()
        det.bbox_x = round(bx, 4)
        det.bbox_y = round(by, 4)
        det.bbox_w = round(bw, 4)
        det.bbox_h = round(bh, 4)
        det.center_x = round(bx + bw / 2.0, 4)
        det.center_y = round(by + bh / 2.0, 4)

        if payload.verification_status is not None:
            det.verification_status = payload.verification_status
            if payload.verification_status == "confirmed":
                det.observation_status = "CONFIRMED"
        elif payload.building_class is not None and payload.building_class != "unclassified_structure":
            det.verification_status = "confirmed"
            det.observation_status = "CONFIRMED"
            det.confidence = 1.0

        if payload.observation_status is not None:
            det.observation_status = payload.observation_status
        if payload.estimated_level is not None:
            det.estimated_level = payload.estimated_level
        spec = BUILDING_SPECS.get(det.building_class)
        det.threat_category = spec.category if spec else det.threat_category

        if payload.notes is not None:
            det.notes = payload.notes
        det.detection_source = "user_corrected"
        det.is_manual_override = True

        db.flush()
        all_dets = db.scalars(select(BaseDetection).where(BaseDetection.session_id == session.id)).all()
        self._save_scout_report(
            db,
            session=session,
            media_asset_id=session.active_media_id,
            report_dict=self.scout_agent.build_scout_report(detections=all_dets, provider_used="user_verified+scout"),
        )
        db.commit()
        db.refresh(det)
        return _build_detection_read(det)

    def delete_detection(self, db: Session, *, session_id: int, detection_id: int) -> None:
        session = self._get_session_or_404(db, session_id)
        det = db.get(BaseDetection, detection_id)
        if det is None or det.session_id != session.id:
            raise NotFoundError("BaseDetection", detection_id)
        db.delete(det)
        db.commit()

    def confirm_detections(
        self,
        db: Session,
        *,
        session_id: int,
        payload: ConfirmDetectionsRequest,
    ) -> ConfirmedLayoutRead:
        session = self._get_session_or_404(db, session_id)
        dets = db.scalars(
            select(BaseDetection).where(BaseDetection.session_id == session.id).order_by(BaseDetection.id.asc())
        ).all()

        if payload.detection_ids is not None:
            id_set = set(payload.detection_ids)
            missing_ids = id_set - {d.id for d in dets}
            if missing_ids:
                raise DomainValidationError(f"Detection IDs {sorted(missing_ids)} do not belong to session {session_id}.")
            targets = [d for d in dets if d.id in id_set]
        else:
            targets = [d for d in dets if d.building_class != "unclassified_structure" and d.verification_status != "rejected"]

        confirmed_rows: list[BaseDetection] = []
        for d in targets:
            if d.building_class == "unclassified_structure":
                raise DomainValidationError(
                    f"Cannot confirm detection id={d.id} while building_class is still 'unclassified_structure'."
                )
            d.verification_status = "confirmed"
            d.observation_status = "CONFIRMED"
            confirmed_rows.append(d)

        if not confirmed_rows:
            raise DomainValidationError(
                "No classified building detections available to confirm. Label or add at least one building first."
            )

        prev_layout = db.scalar(
            select(ConfirmedBaseLayout)
            .where(ConfirmedBaseLayout.session_id == session.id)
            .order_by(ConfirmedBaseLayout.layout_version.desc())
        )
        next_ver = (prev_layout.layout_version + 1) if prev_layout else 1
        snapshot = ConfirmedBaseLayout(
            session_id=session.id,
            war_id=session.war_id,
            layout_version=next_ver,
            confirmed_by=payload.confirmed_by,
            detection_ids_json=[d.id for d in confirmed_rows],
            confirmed_buildings_json=[
                {
                    "detection_id": d.id,
                    "building_class": d.building_class,
                    "label": d.label,
                    "center_x": d.center_x,
                    "center_y": d.center_y,
                    "bbox": {"x": d.bbox_x, "y": d.bbox_y, "w": d.bbox_w, "h": d.bbox_h},
                    "detection_source": d.detection_source,
                }
                for d in confirmed_rows
            ],
        )
        db.add(snapshot)
        session.status = "detections_confirmed"
        db.flush()
        self._save_scout_report(
            db,
            session=session,
            media_asset_id=session.active_media_id,
            report_dict=self.scout_agent.build_scout_report(
                detections=dets, provider_used="user_verified+scout"
            ),
        )
        db.commit()
        db.refresh(snapshot)
        return ConfirmedLayoutRead(
            id=snapshot.id,
            session_id=snapshot.session_id,
            war_id=snapshot.war_id,
            layout_version=snapshot.layout_version,
            confirmed_by=snapshot.confirmed_by,
            detection_ids=list(snapshot.detection_ids_json or []),
            confirmed_buildings=list(snapshot.confirmed_buildings_json or []),
            created_at=snapshot.created_at,
        )

    def generate_threat_map(self, db: Session, session_id: int) -> ThreatMapRead:
        session = self._get_session_or_404(db, session_id)
        dets = db.scalars(
            select(BaseDetection).where(BaseDetection.session_id == session.id).order_by(BaseDetection.id.asc())
        ).all()
        computed = self.threat_engine.build_threat_map(dets)
        snap = ThreatMapSnapshot(
            session_id=session.id,
            war_id=session.war_id,
            mechanics_version=computed["mechanics_version"],
            mechanics_source=computed["mechanics_source"],
            coordinate_projection_note=computed["coordinate_projection_note"],
            confirmed_building_count=computed["confirmed_building_count"],
            defense_summary_json=computed["defense_summary"],
            coverage_zones_json=computed["coverage_zones"],
            overlapping_zones_json=computed["overlapping_zones"],
            cc_range_json=computed["cc_range"],
            candidate_entry_zones_json=computed["candidate_entry_zones"],
            dangerous_path_regions_json=computed["dangerous_path_regions"],
            missing_information_json=computed["missing_information"],
        )
        db.add(snap)
        db.commit()
        db.refresh(snap)
        return _build_threat_map_read(snap)

    def get_latest_threat_map(self, db: Session, session_id: int) -> ThreatMapRead:
        self._get_session_or_404(db, session_id)
        snap = db.scalar(
            select(ThreatMapSnapshot)
            .where(ThreatMapSnapshot.session_id == session_id)
            .order_by(ThreatMapSnapshot.id.desc())
        )
        if snap is None:
            return self.generate_threat_map(db, session_id)
        return _build_threat_map_read(snap)

    def upsert_army_configuration(
        self,
        db: Session,
        *,
        session_id: int,
        payload: ArmyConfigurationUpsertRequest,
    ) -> ArmyConfigurationRead:
        session = self._get_session_or_404(db, session_id)
        army = ArmyConfiguration(
            session_id=session.id,
            war_id=session.war_id,
            troop_capacity_limit=payload.troop_capacity_limit,
            spell_capacity_limit=payload.spell_capacity_limit,
            player_town_hall=payload.player_town_hall,
            target_town_hall=payload.target_town_hall,
            attack_objective=payload.attack_objective,
            troops_json=[t.model_dump() for t in payload.troops],
            heroes_json=[h.model_dump() for h in payload.heroes],
            spells_json=[s.model_dump() for s in payload.spells],
            siege_machines_json=[sm.model_dump() for sm in payload.siege_machines],
            clan_castle_troops_json=[c.model_dump() for c in payload.clan_castle_troops],
            strategy_preference=payload.strategy_preference,
            notes=payload.notes,
        )
        # Validate troop/spell limits cleanly before committing if wildly exceeded?
        # Store honestly and let compute_army_metrics + Validator flag over-capacity cleanly so UI can see diagnostics too,
        # OR enforce strict capacity limits? Let's reject negative/empty (already Pydantic) and let UI inspect totals + Validator catch over-capacity!
        db.add(army)
        db.commit()
        db.refresh(army)
        return _build_army_read(army)

    def _require_army(self, db: Session, session_id: int) -> ArmyConfiguration:
        army = db.scalar(
            select(ArmyConfiguration)
            .where(ArmyConfiguration.session_id == session_id)
            .order_by(ArmyConfiguration.id.desc())
        )
        if army is None:
            raise DomainValidationError(
                "Configure player's available Army Configuration first before generating or validating strategies."
            )
        return army

    def _ensure_threat_dict(self, db: Session, session_id: int) -> dict[str, Any]:
        snap = self.generate_threat_map(db, session_id)
        return {
            "mechanics_version": snap.mechanics_version,
            "defense_summary": snap.defense_summary,
            "coverage_zones": [z.model_dump() for z in snap.coverage_zones],
            "overlapping_zones": [o.model_dump() for o in snap.overlapping_zones],
            "cc_range": snap.cc_range.model_dump(),
            "candidate_entry_zones": [e.model_dump() for e in snap.candidate_entry_zones],
            "dangerous_path_regions": [r.model_dump() for r in snap.dangerous_path_regions],
            "missing_information": snap.missing_information,
        }

    def generate_strategies(
        self,
        db: Session,
        *,
        session_id: int,
        payload: StrategyGenerateRequest,
    ) -> list[TacticalStrategyRead]:
        session = self._get_session_or_404(db, session_id)
        war = resolve_war(db, session.war_id)
        target = db.get(EnemyTarget, session.enemy_target_id) if session.enemy_target_id else None
        army = self._require_army(db, session.id)
        dets = db.scalars(select(BaseDetection).where(BaseDetection.session_id == session.id)).all()
        threat_dict = self._ensure_threat_dict(db, session.id)

        proposals = self.tactician.generate_strategies(
            detections=dets,
            threat_map=threat_dict,
            army=army,
            war=war,
            target=target,
            max_strategies=payload.max_strategies,
            use_llm_enrichment=payload.use_llm_enrichment,
        )

        saved: list[TacticalStrategy] = []
        for p in proposals:
            row = TacticalStrategy(
                session_id=session.id,
                war_id=session.war_id,
                strategy_code=p["strategy_code"],
                name=p["name"],
                archetype=p["archetype"],
                revision_number=p["revision_number"],
                status=p["status"],
                generation_mode=p["generation_mode"],
                provenance_tag=p["provenance_tag"],
                recommended_army_json=p["recommended_army"],
                entry_point_json=p["entry_point"],
                funnel_plan_json=p["funnel_plan"],
                main_route_json=p["main_route"],
                alternative_route_json=p["alternative_route"],
                hero_sequence_json=p["hero_sequence"],
                siege_recommendation=p["siege_recommendation"],
                spell_stages_json=p["spell_stages"],
                deployment_stages_json=p["deployment_stages"],
                timing_windows_json=p["timing_windows"],
                threats_addressed_json=p["threats_addressed"],
                known_weaknesses_json=p["known_weaknesses"],
                required_assumptions_json=p["required_assumptions"],
                supporting_evidence_json=p["supporting_evidence"],
                explanations_json=p["explanations"],
            )
            db.add(row)
            saved.append(row)

        session.status = "planned"
        db.commit()
        for row in saved:
            db.refresh(row)
        return [_build_strategy_read(s) for s in saved]

    def _resolve_strategy(
        self, db: Session, session_id: int, strategy_id: int | None
    ) -> TacticalStrategy:
        if strategy_id is not None:
            strat = db.get(TacticalStrategy, strategy_id)
            if strat is None or strat.session_id != session_id:
                raise NotFoundError("TacticalStrategy", strategy_id)
            return strat
        strat = db.scalar(
            select(TacticalStrategy)
            .where(TacticalStrategy.session_id == session_id)
            .order_by(TacticalStrategy.id.desc())
        )
        if strat is None:
            raise DomainValidationError("Generate at least one tactical strategy first.")
        return strat

    def run_red_team(
        self, db: Session, *, session_id: int, strategy_id: int | None = None
    ) -> list[VisualRedTeamFindingRead]:
        session = self._get_session_or_404(db, session_id)
        strat = self._resolve_strategy(db, session.id, strategy_id)
        army = self._require_army(db, session.id)
        dets = db.scalars(select(BaseDetection).where(BaseDetection.session_id == session.id)).all()
        threat_dict = self._ensure_threat_dict(db, session.id)

        old_findings = db.scalars(
            select(VisualRedTeamFinding).where(VisualRedTeamFinding.strategy_id == strat.id)
        ).all()
        for old in old_findings:
            db.delete(old)

        items = self.red_team.evaluate_strategy(
            strategy=strat,
            detections=dets,
            threat_map=threat_dict,
            army=army,
        )
        saved: list[VisualRedTeamFinding] = []
        for item in items:
            row = VisualRedTeamFinding(
                session_id=session.id,
                strategy_id=strat.id,
                war_id=session.war_id,
                finding_code=item["finding_code"],
                category=item["category"],
                severity=item["severity"],
                trap_classification=item["trap_classification"],
                affected_route=item["affected_route"],
                affected_region_json=item["affected_region"],
                evidence_json=item["evidence"],
                risk_explanation=item["risk_explanation"],
                confidence=item["confidence"],
                mitigation=item["mitigation"],
                confirmed_status=item["confirmed_status"],
                rejects_strategy=item["rejects_strategy"],
                provenance_tag=item["provenance_tag"],
            )
            db.add(row)
            saved.append(row)
        db.commit()
        for r in saved:
            db.refresh(r)
        return [_build_finding_read(r) for r in saved]

    def run_critic_review(
        self, db: Session, *, session_id: int, strategy_id: int | None = None
    ) -> VisualCriticReviewRead:
        session = self._get_session_or_404(db, session_id)
        strat = self._resolve_strategy(db, session.id, strategy_id)
        army = self._require_army(db, session.id)
        dets = db.scalars(select(BaseDetection).where(BaseDetection.session_id == session.id)).all()
        threat_dict = self._ensure_threat_dict(db, session.id)
        findings = db.scalars(
            select(VisualRedTeamFinding).where(VisualRedTeamFinding.strategy_id == strat.id)
        ).all()
        if not findings:
            self.run_red_team(db, session_id=session.id, strategy_id=strat.id)
            findings = db.scalars(
                select(VisualRedTeamFinding).where(VisualRedTeamFinding.strategy_id == strat.id)
            ).all()
        cfs = db.scalars(
            select(VisualCounterfactualScenario).where(
                VisualCounterfactualScenario.baseline_strategy_id == strat.id
            )
        ).all()

        result = self.critic.review_strategy(
            strategy=strat,
            detections=dets,
            threat_map=threat_dict,
            army=army,
            red_team_findings=findings,
            counterfactuals=cfs,
        )
        review = VisualCriticReview(
            session_id=session.id,
            strategy_id=strat.id,
            war_id=session.war_id,
            critique_summary=result["critique_summary"],
            verified_strengths_json=result["verified_strengths"],
            weaknesses_json=result["weaknesses"],
            unsupported_claims_json=result["unsupported_claims"],
            contradictions_json=result["contradictions"],
            missing_evidence_json=result["missing_evidence"],
            required_corrections_json=result["required_corrections"],
            unresolved_uncertainty_json=result["unresolved_uncertainty"],
            review_status=result["review_status"],
            generation_mode=result["generation_mode"],
            provenance_tag=result["provenance_tag"],
        )
        db.add(review)
        db.commit()
        db.refresh(review)
        return _build_critic_read(review)

    def validate_strategy(
        self, db: Session, *, session_id: int, strategy_id: int | None = None
    ) -> VisualValidationReportRead:
        session = self._get_session_or_404(db, session_id)
        strat = self._resolve_strategy(db, session.id, strategy_id)
        army = self._require_army(db, session.id)
        dets = db.scalars(select(BaseDetection).where(BaseDetection.session_id == session.id)).all()
        findings = db.scalars(
            select(VisualRedTeamFinding).where(VisualRedTeamFinding.strategy_id == strat.id)
        ).all()

        result = self.validator.validate(
            session_id=session.id,
            war_id=session.war_id,
            strategy=strat,
            detections=dets,
            army=army,
            red_team_findings=findings,
        )
        report = VisualValidationReport(
            session_id=session.id,
            strategy_id=strat.id,
            war_id=session.war_id,
            status=result["status"],
            checks_json=result["checks"],
            blocking_errors_json=result["blocking_errors"],
            warnings_json=result["warnings"],
            missing_requirements_json=result["missing_requirements"],
            validator_version=result["validator_version"],
        )
        if result["status"] in {"VALID", "VALID_WITH_WARNINGS"}:
            session.status = "validated"
        db.add(report)
        db.commit()
        db.refresh(report)
        return _build_validation_read(report)

    def revise_strategy(
        self, db: Session, *, session_id: int, strategy_id: int | None = None
    ) -> TacticalStrategyRead:
        session = self._get_session_or_404(db, session_id)
        strat = self._resolve_strategy(db, session.id, strategy_id)
        threat_dict = self._ensure_threat_dict(db, session.id)
        last_critic = db.scalar(
            select(VisualCriticReview)
            .where(VisualCriticReview.strategy_id == strat.id)
            .order_by(VisualCriticReview.id.desc())
        )
        corrections = list(last_critic.required_corrections_json or []) if last_critic else [
            "Re-anchor entry vector using latest threat map."
        ]
        revised_data = self.tactician.revise_strategy_from_feedback(
            strategy=strat,
            threat_map=threat_dict,
            corrections=corrections,
        )
        new_strat = TacticalStrategy(
            session_id=session.id,
            war_id=session.war_id,
            strategy_code=revised_data["strategy_code"],
            name=revised_data["name"],
            archetype=revised_data["archetype"],
            revision_number=revised_data["revision_number"],
            status="revised",
            generation_mode=revised_data["generation_mode"],
            provenance_tag=revised_data["provenance_tag"],
            recommended_army_json=revised_data["recommended_army"],
            entry_point_json=revised_data["entry_point"],
            funnel_plan_json=revised_data["funnel_plan"],
            main_route_json=revised_data["main_route"],
            alternative_route_json=revised_data["alternative_route"],
            hero_sequence_json=revised_data["hero_sequence"],
            siege_recommendation=revised_data["siege_recommendation"],
            spell_stages_json=revised_data["spell_stages"],
            deployment_stages_json=revised_data["deployment_stages"],
            timing_windows_json=revised_data["timing_windows"],
            threats_addressed_json=revised_data["threats_addressed"],
            known_weaknesses_json=revised_data["known_weaknesses"],
            required_assumptions_json=revised_data["required_assumptions"],
            supporting_evidence_json=revised_data["supporting_evidence"],
            explanations_json=revised_data["explanations"],
        )
        db.add(new_strat)
        db.commit()
        db.refresh(new_strat)
        return _build_strategy_read(new_strat)

    def run_counterfactual(
        self,
        db: Session,
        *,
        session_id: int,
        payload: CounterfactualRunRequest,
    ) -> VisualCounterfactualRead:
        session = self._get_session_or_404(db, session_id)
        strat = self._resolve_strategy(db, session.id, payload.baseline_strategy_id)
        army = self._require_army(db, session.id)
        dets = db.scalars(select(BaseDetection).where(BaseDetection.session_id == session.id)).all()
        threat_dict = self._ensure_threat_dict(db, session.id)

        if payload.defense_detection_id is not None:
            def_row = db.get(BaseDetection, payload.defense_detection_id)
            if def_row is None or def_row.session_id != session.id:
                raise DomainValidationError(
                    f"defense_detection_id={payload.defense_detection_id} does not belong to session {session.id}."
                )

        sim = self.counterfactual_engine.simulate(
            strategy=strat,
            detections=dets,
            threat_map=threat_dict,
            army=army,
            scenario_type=payload.scenario_type,
            title=payload.title,
            troop_name=payload.troop_name,
            defense_detection_id=payload.defense_detection_id,
            trap_region=payload.trap_region,
            notes=payload.notes,
        )
        row = VisualCounterfactualScenario(
            session_id=session.id,
            baseline_strategy_id=strat.id,
            war_id=session.war_id,
            scenario_type=sim["scenario_type"],
            title=sim["title"],
            parameters_json=sim["parameters"],
            modified_strategy_json=sim["modified_strategy"],
            changed_decisions_json=sim["changed_decisions"],
            constraint_recheck_json=sim["constraint_recheck"],
            comparison_delta_json=sim["comparison_delta"],
            explanation=sim["explanation"],
            provenance_tag=sim["provenance_tag"],
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        return _build_counterfactual_read(row)

    def find_similar_bases(
        self,
        db: Session,
        session_id: int,
        *,
        top_k: int = 5,
    ) -> SimilarBaseSearchResponse:
        self._get_session_or_404(db, session_id)
        dets = db.scalars(
            select(BaseDetection)
            .where(
                BaseDetection.session_id == session_id,
                BaseDetection.verification_status != "rejected",
            )
            .order_by(BaseDetection.id.asc())
        ).all()
        confirmed = [d for d in dets if d.verification_status == "confirmed"]
        source_dets = confirmed if confirmed else dets
        res = self.similar_base_matcher.find_similar_bases(
            [
                {
                    "building_class": d.building_class,
                    "center_x": d.center_x,
                    "center_y": d.center_y,
                }
                for d in source_dets
            ],
            top_k=top_k,
        )
        return SimilarBaseSearchResponse(
            session_id=session_id,
            status=str(res["status"]),
            dataset_provenance=str(res["dataset_provenance"]),
            reference_count=int(res["reference_count"]),
            query_mappable_count=int(res.get("query_mappable_count", 0)),
            matches=[SimilarBaseMatchItem(**m) for m in res.get("matches", [])],
            limitations=list(res.get("limitations", [])),
        )

    def analyze_deploy_zone(
        self,
        db: Session,
        session_id: int,
    ) -> DeployZoneAnalysisRead:
        session = self._get_session_or_404(db, session_id)
        adapter_status = self.deploy_zone_adapter.get_status()
        dets = db.scalars(
            select(BaseDetection)
            .where(
                BaseDetection.session_id == session_id,
                BaseDetection.verification_status != "rejected",
            )
            .order_by(BaseDetection.id.asc())
        ).all()
        latest_strat = db.scalar(
            select(TacticalStrategy)
            .where(TacticalStrategy.session_id == session_id)
            .order_by(TacticalStrategy.id.desc())
        )
        markers: list[tuple[float, float]] = []
        if latest_strat is not None:
            entry = dict(latest_strat.entry_point_json or {})
            if entry.get("x") is not None and entry.get("y") is not None:
                markers.append((float(entry["x"]), float(entry["y"])))
            for pt in (latest_strat.main_route_json or [])[:1]:
                if pt.get("x") is not None and pt.get("y") is not None:
                    markers.append((float(pt["x"]), float(pt["y"])))

        if adapter_status.get("model_available") and session.active_media_id is not None:
            asset = db.get(UploadedMediaAsset, session.active_media_id)
            if asset is not None and asset.media_type == "image":
                bgr = self.storage.decode_image_path(asset.stored_relative_path)
                dz = self.deploy_zone_adapter.analyze_image_onnx(bgr)
                return DeployZoneAnalysisRead(
                    session_id=session_id,
                    adapter_status=adapter_status,
                    mode=str(dz["mode"]),
                    provenance_tag=dz["provenance_tag"],
                    no_deploy_coverage_pct=dz.get("no_deploy_coverage_pct"),
                    deployable_coverage_pct=dz.get("deployable_coverage_pct"),
                    no_deploy_polygons=list(dz.get("no_deploy_polygons", [])),
                    deployable_markers_check=[],
                    warnings=list(dz.get("warnings", [])),
                )

        confirmed_or_mapped = [d for d in dets if d.verification_status == "confirmed"] or dets
        dz = self.deploy_zone_adapter.estimate_from_confirmed_buildings(
            [
                {
                    "building_class": d.building_class,
                    "bbox_x": d.bbox_x,
                    "bbox_y": d.bbox_y,
                    "bbox_w": d.bbox_w,
                    "bbox_h": d.bbox_h,
                }
                for d in confirmed_or_mapped
            ],
            marker_points=markers,
        )
        return DeployZoneAnalysisRead(
            session_id=session_id,
            adapter_status=adapter_status,
            mode=str(dz["mode"]),
            provenance_tag=dz["provenance_tag"],
            no_deploy_coverage_pct=dz.get("no_deploy_coverage_pct"),
            deployable_coverage_pct=dz.get("deployable_coverage_pct"),
            no_deploy_polygons=list(dz.get("no_deploy_polygons", [])),
            deployable_markers_check=list(dz.get("deployable_markers_check", [])),
            warnings=list(dz.get("warnings", [])),
        )

    def build_and_save_blueprint(
        self,
        db: Session,
        *,
        session_id: int,
        strategy_id: int | None = None,
    ) -> AttackBlueprintRead:
        session = self._get_session_or_404(db, session_id)
        strat = self._resolve_strategy(db, session.id, strategy_id)
        dets = db.scalars(select(BaseDetection).where(BaseDetection.session_id == session.id)).all()
        threat_dict = self._ensure_threat_dict(db, session.id)
        findings = db.scalars(
            select(VisualRedTeamFinding).where(VisualRedTeamFinding.strategy_id == strat.id)
        ).all()
        if not findings:
            self.run_red_team(db, session_id=session.id, strategy_id=strat.id)
            findings = db.scalars(
                select(VisualRedTeamFinding).where(VisualRedTeamFinding.strategy_id == strat.id)
            ).all()

        val_report = db.scalar(
            select(VisualValidationReport)
            .where(VisualValidationReport.strategy_id == strat.id)
            .order_by(VisualValidationReport.id.desc())
        )
        if val_report is None:
            army = db.scalar(
                select(ArmyConfiguration)
                .where(ArmyConfiguration.session_id == session.id)
                .order_by(ArmyConfiguration.id.desc())
            )
            if army is not None:
                self.validate_strategy(db, session_id=session.id, strategy_id=strat.id)
                val_report = db.scalar(
                    select(VisualValidationReport)
                    .where(VisualValidationReport.strategy_id == strat.id)
                    .order_by(VisualValidationReport.id.desc())
                )

        dz_markers: list[tuple[float, float]] = []
        entry_pt = dict(strat.entry_point_json or {})
        if entry_pt.get("x") is not None and entry_pt.get("y") is not None:
            dz_markers.append((float(entry_pt["x"]), float(entry_pt["y"])))
        deploy_zone = self.deploy_zone_adapter.estimate_from_confirmed_buildings(
            [
                {
                    "building_class": d.building_class,
                    "bbox_x": d.bbox_x,
                    "bbox_y": d.bbox_y,
                    "bbox_w": d.bbox_w,
                    "bbox_h": d.bbox_h,
                }
                for d in dets
            ],
            marker_points=dz_markers,
        )
        layers = self.blueprint_builder.build_layers(
            detections=dets,
            threat_map=threat_dict,
            strategy=strat,
            red_team_findings=findings,
            validation_report=val_report,
            deploy_zone=deploy_zone,
        )
        prev_bp = db.scalar(
            select(AttackBlueprint)
            .where(AttackBlueprint.session_id == session.id, AttackBlueprint.strategy_id == strat.id)
            .order_by(AttackBlueprint.blueprint_version.desc())
        )
        next_ver = (prev_bp.blueprint_version + 1) if prev_bp else 1
        bp = AttackBlueprint(
            session_id=session.id,
            strategy_id=strat.id,
            war_id=session.war_id,
            media_asset_id=session.active_media_id,
            blueprint_version=next_ver,
            validation_status=layers["validation_status"],
            layers_json=layers,
        )
        db.add(bp)
        db.commit()
        db.refresh(bp)
        return AttackBlueprintRead(
            id=bp.id,
            session_id=bp.session_id,
            strategy_id=bp.strategy_id,
            war_id=bp.war_id,
            media_asset_id=bp.media_asset_id,
            blueprint_version=bp.blueprint_version,
            validation_status=bp.validation_status,
            layers=dict(bp.layers_json or {}),
            created_at=bp.created_at,
        )

    def process_and_persist_live_frame(
        self,
        db: Session,
        *,
        session_id: int,
        raw_bytes: bytes,
        previous_dhash: str | None,
        stage_cursor: int,
        strategy_id: int | None = None,
    ) -> tuple[LiveCalloutEventRead, str, int]:
        session = self._get_session_or_404(db, session_id)
        strat = None
        try:
            strat = self._resolve_strategy(db, session.id, strategy_id)
        except DomainValidationError:
            strat = None

        dets = db.scalars(select(BaseDetection).where(BaseDetection.session_id == session.id)).all()
        threat_snap = db.scalar(
            select(ThreatMapSnapshot)
            .where(ThreatMapSnapshot.session_id == session.id)
            .order_by(ThreatMapSnapshot.id.desc())
        )
        threat_dict = (
            {
                "overlapping_zones": list(threat_snap.overlapping_zones_json or []),
                "cc_range": dict(threat_snap.cc_range_json or {}),
            }
            if threat_snap
            else None
        )

        ev = self.live_engine.process_live_frame(
            raw_bytes=raw_bytes,
            previous_dhash=previous_dhash,
            stage_cursor=stage_cursor,
            strategy=strat,
            detections=dets,
            threat_map=threat_dict,
        )
        ev["frame_metrics"]["deploy_zone_mode"] = self.deploy_zone_adapter.get_status()["mode"]
        row = LiveCalloutEvent(
            session_id=session.id,
            strategy_id=strat.id if strat else None,
            war_id=session.war_id,
            event_code=ev["event_code"],
            callout_text=ev["callout_text"],
            related_stage=ev["related_stage"],
            evidence_source=ev["evidence_source"],
            confidence=ev["confidence"],
            processing_mode=ev["processing_mode"],
            is_uncertain=ev["is_uncertain"],
            frame_metrics_json=ev["frame_metrics"],
        )
        session.input_mode = "live_stream"
        session.status = "live_active"
        db.add(row)
        db.commit()
        db.refresh(row)
        read_obj = LiveCalloutEventRead(
            id=row.id,
            session_id=row.session_id,
            strategy_id=row.strategy_id,
            war_id=row.war_id,
            event_code=row.event_code,
            callout_text=row.callout_text,
            related_stage=row.related_stage,
            evidence_source=row.evidence_source,
            confidence=row.confidence,
            processing_mode=row.processing_mode,
            is_uncertain=row.is_uncertain,
            frame_metrics=dict(row.frame_metrics_json or {}),
            created_at=row.created_at,
        )
        return read_obj, ev["dhash"], int(ev["next_stage_cursor"])

    def update_session_status(self, db: Session, session_id: int, status_value: str) -> None:
        session = db.get(VisualSession, session_id)
        if session is not None:
            session.status = status_value
            db.commit()

    def orchestrate_pipeline(
        self,
        db: Session,
        *,
        session_id: int,
        payload: OrchestrateRequest,
    ) -> VisualOrchestrationRunRead:
        """Execute full chained workflow: Scout -> Threat -> Tactician -> Red Team -> Critic <-> Revision -> Validator -> Blueprint."""
        session = self._get_session_or_404(db, session_id)
        steps: list[dict[str, Any]] = []
        revisions_done = 0
        final_strategy_id: int | None = None
        final_val_status: str | None = None
        err_summary: str | None = None

        # Step 1: Scout Vision / Base Report
        dets = db.scalars(select(BaseDetection).where(BaseDetection.session_id == session.id)).all()
        active_media = db.scalar(
            select(UploadedMediaAsset)
            .where(UploadedMediaAsset.session_id == session.id, UploadedMediaAsset.is_active.is_(True))
            .order_by(UploadedMediaAsset.id.desc())
        )
        if not dets and active_media is not None:
            try:
                res = self.analyze_visual_input(
                    db,
                    session_id=session.id,
                    payload=AnalyzeVisualRequest(use_multimodal_vision=payload.use_llm_enrichment),
                )
                steps.append(
                    {
                        "agent_name": "Scout Agent",
                        "stage": "SCOUT",
                        "status": "COMPLETED",
                        "summary": res.disclosure,
                        "decisions": [f"Recorded {len(res.detections)} detection/ROI records."],
                        "errors": [],
                    }
                )
            except Exception as exc:
                steps.append(
                    {
                        "agent_name": "Scout Agent",
                        "stage": "SCOUT",
                        "status": "FAILED",
                        "summary": f"Scout analysis failed: {exc}",
                        "decisions": [],
                        "errors": [str(exc)],
                    }
                )
        else:
            rep = self.get_latest_scout_report(db, session.id)
            steps.append(
                {
                    "agent_name": "Scout Agent",
                    "stage": "SCOUT",
                    "status": "COMPLETED",
                    "summary": f"Using {len(dets)} stored detection(s); provider={rep.provider_used}.",
                    "decisions": [f"Confirmed={rep.report.get('confirmed_count', 0)}, Probable={rep.report.get('probable_count', 0)}"],
                    "errors": [],
                }
            )

        # Step 2: Threat Intelligence Engine
        threat = self.generate_threat_map(db, session.id)
        steps.append(
            {
                "agent_name": "Threat Intelligence Engine",
                "stage": "THREAT_INTELLIGENCE",
                "status": "COMPLETED",
                "summary": f"Mapped {threat.confirmed_building_count} confirmed structures & {len(threat.overlapping_zones)} overlap core(s).",
                "decisions": [f"Top entry candidate: {threat.candidate_entry_zones[0].compass_label if threat.candidate_entry_zones else 'none'}"],
                "errors": threat.missing_information[:2],
            }
        )

        # Step 3: Check Army Configuration prerequisite
        army = db.scalar(
            select(ArmyConfiguration)
            .where(ArmyConfiguration.session_id == session.id)
            .order_by(ArmyConfiguration.id.desc())
        )
        if army is None:
            err_summary = "Army Configuration is missing; configure actual troops, heroes, and spells before planning."
            for agent_lbl, stg in (
                ("Battle Tactician Agent", "TACTICIAN"),
                ("Red Team Agent", "RED_TEAM"),
                ("Critic Agent", "CRITIC"),
                ("Strategy Validator", "VALIDATOR"),
                ("Blueprint Builder", "BLUEPRINT"),
            ):
                steps.append(
                    {
                        "agent_name": agent_lbl,
                        "stage": stg,
                        "status": "SKIPPED",
                        "summary": err_summary,
                        "decisions": [],
                        "errors": ["Missing ArmyConfiguration"],
                    }
                )
            run_row = VisualOrchestrationRun(
                session_id=session.id,
                war_id=session.war_id,
                status="BLOCKED_MISSING_ARMY",
                max_revisions=payload.max_revisions,
                revisions_performed=0,
                steps_json=steps,
                final_strategy_id=None,
                final_validation_status=None,
                error_summary=err_summary,
            )
            db.add(run_row)
            db.commit()
            db.refresh(run_row)
            return _build_orchestration_read(run_row)

        # Step 3: Battle Tactician
        strats = self.generate_strategies(
            db,
            session_id=session.id,
            payload=StrategyGenerateRequest(max_strategies=3, use_llm_enrichment=payload.use_llm_enrichment),
        )
        active_strat = strats[0]
        final_strategy_id = active_strat.id
        steps.append(
            {
                "agent_name": "Battle Tactician Agent",
                "stage": "TACTICIAN",
                "status": "COMPLETED",
                "summary": f"Generated {len(strats)} base-specific plan(s); lead plan: {active_strat.name}.",
                "decisions": [f"Entry: {active_strat.entry_point.get('compass')}", f"Siege: {active_strat.siege_recommendation}"],
                "errors": [],
            }
        )

        # Step 4-5: Red Team -> Critic -> Bounded Revision Loop
        for attempt in range(payload.max_revisions + 1):
            findings = self.run_red_team(db, session_id=session.id, strategy_id=active_strat.id)
            steps.append(
                {
                    "agent_name": "Red Team Agent",
                    "stage": "RED_TEAM",
                    "status": "COMPLETED",
                    "summary": f"Identified {len(findings)} adversarial finding(s) on strategy #{active_strat.id}.",
                    "decisions": [f"{f.finding_code} ({f.severity})" for f in findings[:3]],
                    "errors": [],
                }
            )
            critic = self.run_critic_review(db, session_id=session.id, strategy_id=active_strat.id)
            steps.append(
                {
                    "agent_name": "Critic Agent",
                    "stage": "CRITIC",
                    "status": "COMPLETED",
                    "summary": critic.critique_summary,
                    "decisions": [f"Review verdict: {critic.review_status}"],
                    "errors": critic.contradictions[:2],
                }
            )
            if critic.review_status in {"revise", "reject"} and attempt < payload.max_revisions and not critic.contradictions:
                active_strat = self.revise_strategy(db, session_id=session.id, strategy_id=active_strat.id)
                final_strategy_id = active_strat.id
                revisions_done += 1
                steps.append(
                    {
                        "agent_name": "Battle Tactician Agent",
                        "stage": "REVISION",
                        "status": "REVISED",
                        "summary": f"Revised strategy to {active_strat.name} addressing Critic feedback.",
                        "decisions": [f"Revision #{active_strat.revision_number}"],
                        "errors": [],
                    }
                )
            else:
                break

        # Step 6: Deterministic Strategy Validator (never overridden by LLM!)
        val = self.validate_strategy(db, session_id=session.id, strategy_id=active_strat.id)
        final_val_status = val.status
        steps.append(
            {
                "agent_name": "Strategy Validator",
                "stage": "VALIDATOR",
                "status": "FAILED" if val.status == "INVALID" else "COMPLETED",
                "summary": f"Deterministic verdict: {val.verdict} ({val.status}).",
                "decisions": val.blocking_errors[:2] or [f"Verified {len(val.checks)} hard constraints."],
                "errors": val.blocking_errors,
            }
        )

        # Step 7: Optional Counterfactual comparison
        if payload.run_default_counterfactual:
            cf = self.run_counterfactual(
                db,
                session_id=session.id,
                payload=CounterfactualRunRequest(
                    baseline_strategy_id=active_strat.id,
                    scenario_type="opposite_side_entry",
                ),
            )
            steps.append(
                {
                    "agent_name": "Counterfactual Engine",
                    "stage": "COUNTERFACTUAL",
                    "status": "COMPLETED",
                    "summary": cf.title,
                    "decisions": cf.changed_decisions[:2],
                    "errors": [],
                }
            )

        # Step 8: Annotated Attack Blueprint
        bp = self.build_and_save_blueprint(db, session_id=session.id, strategy_id=active_strat.id)
        steps.append(
            {
                "agent_name": "Blueprint Builder",
                "stage": "BLUEPRINT",
                "status": "COMPLETED",
                "summary": f"Generated Blueprint v{bp.blueprint_version} ({bp.validation_status}).",
                "decisions": [f"Overlays built for {len(bp.layers.get('buildings', []))} building(s)."],
                "errors": [],
            }
        )

        run_row = VisualOrchestrationRun(
            session_id=session.id,
            war_id=session.war_id,
            status="COMPLETED" if val.status != "INVALID" else "VALIDATION_FAILED",
            max_revisions=payload.max_revisions,
            revisions_performed=revisions_done,
            steps_json=steps,
            final_strategy_id=final_strategy_id,
            final_validation_status=final_val_status,
            error_summary=err_summary,
        )
        db.add(run_row)
        db.commit()
        db.refresh(run_row)
        return _build_orchestration_read(run_row)
