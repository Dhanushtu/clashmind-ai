"""SQLAlchemy 2.0 persistence models for Module 2: Visual Counterfactual Attack Lab."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base
from app.models.war import utc_now


class VisualSession(Base):
    """Persistent visual attack-planning session scoped strictly to a War (and optional EnemyTarget)."""

    __tablename__ = "visual_analysis_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    war_id: Mapped[int] = mapped_column(
        ForeignKey("wars.id", ondelete="CASCADE"), nullable=False, index=True
    )
    enemy_target_id: Mapped[int | None] = mapped_column(
        ForeignKey("enemy_targets.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    input_mode: Mapped[str] = mapped_column(String(32), default="screenshot", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="created", nullable=False)
    active_media_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    detector_mode: Mapped[str] = mapped_column(
        String(48), default="human_assisted_cv_pipeline", nullable=False
    )
    automatic_model_available: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    llm_mode: Mapped[str] = mapped_column(
        String(48), default="deterministic_baseline", nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    media_assets: Mapped[list["UploadedMediaAsset"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="UploadedMediaAsset.created_at.desc()",
    )
    detections: Mapped[list["BaseDetection"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="BaseDetection.id.asc()",
    )


class UploadedMediaAsset(Base):
    """Metadata for uploaded enemy base screenshots or videos stored safely on local disk."""

    __tablename__ = "uploaded_media_assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("visual_analysis_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    war_id: Mapped[int] = mapped_column(
        ForeignKey("wars.id", ondelete="CASCADE"), nullable=False, index=True
    )
    media_type: Mapped[str] = mapped_column(String(16), nullable=False)  # image | video
    file_uuid: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_relative_path: Mapped[str] = mapped_column(String(512), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    normalized_width: Mapped[int] = mapped_column(Integer, nullable=False)
    normalized_height: Mapped[int] = mapped_column(Integer, nullable=False)
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    fps: Mapped[float | None] = mapped_column(Float, nullable=True)
    sha256_hex: Mapped[str] = mapped_column(String(64), nullable=False)
    processing_status: Mapped[str] = mapped_column(String(32), default="uploaded", nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    telemetry_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    session: Mapped["VisualSession"] = relationship(back_populates="media_assets")
    extracted_frames: Mapped[list["ExtractedVideoFrame"]] = relationship(
        back_populates="media_asset",
        cascade="all, delete-orphan",
        order_by="ExtractedVideoFrame.frame_index.asc()",
    )


class ExtractedVideoFrame(Base):
    """Sampled and deduplicated video frame persisted for video scouting review."""

    __tablename__ = "extracted_video_frames"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("visual_analysis_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    media_asset_id: Mapped[int] = mapped_column(
        ForeignKey("uploaded_media_assets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    war_id: Mapped[int] = mapped_column(
        ForeignKey("wars.id", ondelete="CASCADE"), nullable=False, index=True
    )
    frame_index: Mapped[int] = mapped_column(Integer, nullable=False)
    timestamp_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    stored_relative_path: Mapped[str] = mapped_column(String(512), nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    dhash_hex: Mapped[str] = mapped_column(String(32), nullable=False)
    is_duplicate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    detection_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    media_asset: Mapped["UploadedMediaAsset"] = relationship(back_populates="extracted_frames")


class BaseDetection(Base):
    """Structured normalized detection record separating CV predictions from human confirmation."""

    __tablename__ = "detection_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("visual_analysis_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    war_id: Mapped[int] = mapped_column(
        ForeignKey("wars.id", ondelete="CASCADE"), nullable=False, index=True
    )
    media_asset_id: Mapped[int | None] = mapped_column(
        ForeignKey("uploaded_media_assets.id", ondelete="SET NULL"), nullable=True, index=True
    )
    frame_id: Mapped[int | None] = mapped_column(
        ForeignKey("extracted_video_frames.id", ondelete="SET NULL"), nullable=True
    )
    building_class: Mapped[str] = mapped_column(String(64), nullable=False)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    bbox_x: Mapped[float] = mapped_column(Float, nullable=False)
    bbox_y: Mapped[float] = mapped_column(Float, nullable=False)
    bbox_w: Mapped[float] = mapped_column(Float, nullable=False)
    bbox_h: Mapped[float] = mapped_column(Float, nullable=False)
    center_x: Mapped[float] = mapped_column(Float, nullable=False)
    center_y: Mapped[float] = mapped_column(Float, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    detection_source: Mapped[str] = mapped_column(String(48), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False)
    observation_status: Mapped[str] = mapped_column(String(24), default="UNCERTAIN", nullable=False)
    estimated_level: Mapped[int | None] = mapped_column(Integer, nullable=True)
    threat_category: Mapped[str | None] = mapped_column(String(48), nullable=True)
    frame_timestamp_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_manual_override: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    session: Mapped["VisualSession"] = relationship(back_populates="detections")


class ConfirmedBaseLayout(Base):
    """Frozen snapshot of human-confirmed building detections separated from raw CV predictions."""

    __tablename__ = "user_confirmed_layouts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("visual_analysis_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    war_id: Mapped[int] = mapped_column(
        ForeignKey("wars.id", ondelete="CASCADE"), nullable=False, index=True
    )
    layout_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    confirmed_by: Mapped[str] = mapped_column(String(80), default="player", nullable=False)
    detection_ids_json: Mapped[list[int]] = mapped_column(JSON, default=list, nullable=False)
    confirmed_buildings_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class ThreatMapSnapshot(Base):
    """Spatial threat intelligence map derived from confirmed buildings and versioned mechanics."""

    __tablename__ = "threat_maps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("visual_analysis_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    war_id: Mapped[int] = mapped_column(
        ForeignKey("wars.id", ondelete="CASCADE"), nullable=False, index=True
    )
    mechanics_version: Mapped[str] = mapped_column(String(64), nullable=False)
    mechanics_source: Mapped[str] = mapped_column(String(255), nullable=False)
    coordinate_projection_note: Mapped[str] = mapped_column(Text, nullable=False)
    confirmed_building_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    defense_summary_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    coverage_zones_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    overlapping_zones_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    cc_range_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    candidate_entry_zones_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    dangerous_path_regions_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    missing_information_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class ArmyConfiguration(Base):
    """Player-supplied army inventory: troops, heroes, spells, sieges, and known CC."""

    __tablename__ = "army_configurations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("visual_analysis_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    war_id: Mapped[int] = mapped_column(
        ForeignKey("wars.id", ondelete="CASCADE"), nullable=False, index=True
    )
    troop_capacity_limit: Mapped[int] = mapped_column(Integer, default=320, nullable=False)
    spell_capacity_limit: Mapped[int] = mapped_column(Integer, default=11, nullable=False)
    player_town_hall: Mapped[int | None] = mapped_column(Integer, nullable=True)
    target_town_hall: Mapped[int | None] = mapped_column(Integer, nullable=True)
    attack_objective: Mapped[str] = mapped_column(String(48), default="3_star_push", nullable=False)
    troops_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    heroes_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    spells_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    siege_machines_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    clan_castle_troops_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    strategy_preference: Mapped[str] = mapped_column(String(64), default="balanced", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class TacticalStrategy(Base):
    """Competing grounded attack plan generated by the Battle Tactician Agent."""

    __tablename__ = "tactical_strategies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("visual_analysis_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    war_id: Mapped[int] = mapped_column(
        ForeignKey("wars.id", ondelete="CASCADE"), nullable=False, index=True
    )
    strategy_code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    archetype: Mapped[str] = mapped_column(String(64), nullable=False)
    revision_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="proposed", nullable=False)
    generation_mode: Mapped[str] = mapped_column(String(48), nullable=False)
    provenance_tag: Mapped[str] = mapped_column(String(48), nullable=False)
    recommended_army_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    entry_point_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    funnel_plan_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    main_route_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    alternative_route_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    hero_sequence_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    siege_recommendation: Mapped[str | None] = mapped_column(String(120), nullable=True)
    spell_stages_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    deployment_stages_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    timing_windows_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    threats_addressed_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    known_weaknesses_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    required_assumptions_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    supporting_evidence_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    explanations_json: Mapped[dict[str, str]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class VisualRedTeamFinding(Base):
    """Adversarial risk and predicted-trap finding produced by the Red Team Agent."""

    __tablename__ = "visual_red_team_findings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("visual_analysis_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    strategy_id: Mapped[int] = mapped_column(
        ForeignKey("tactical_strategies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    war_id: Mapped[int] = mapped_column(
        ForeignKey("wars.id", ondelete="CASCADE"), nullable=False, index=True
    )
    finding_code: Mapped[str] = mapped_column(String(64), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    trap_classification: Mapped[str] = mapped_column(String(32), nullable=False)
    affected_route: Mapped[str] = mapped_column(String(120), nullable=False)
    affected_region_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    evidence_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    risk_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    mitigation: Mapped[str] = mapped_column(Text, nullable=False)
    confirmed_status: Mapped[str] = mapped_column(String(32), nullable=False)
    rejects_strategy: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    provenance_tag: Mapped[str] = mapped_column(String(48), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class VisualCriticReview(Base):
    """Independent verification critique checking Scout, Tactician, and Red Team consistency."""

    __tablename__ = "visual_critic_reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("visual_analysis_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    strategy_id: Mapped[int] = mapped_column(
        ForeignKey("tactical_strategies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    war_id: Mapped[int] = mapped_column(
        ForeignKey("wars.id", ondelete="CASCADE"), nullable=False, index=True
    )
    critique_summary: Mapped[str] = mapped_column(Text, nullable=False)
    verified_strengths_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    weaknesses_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    unsupported_claims_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    contradictions_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    missing_evidence_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    required_corrections_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    unresolved_uncertainty_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    review_status: Mapped[str] = mapped_column(String(32), nullable=False)
    generation_mode: Mapped[str] = mapped_column(String(48), nullable=False)
    provenance_tag: Mapped[str] = mapped_column(String(48), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class VisualValidationReport(Base):
    """Deterministic Python validation gate (never overridable by any LLM)."""

    __tablename__ = "visual_validation_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("visual_analysis_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    strategy_id: Mapped[int] = mapped_column(
        ForeignKey("tactical_strategies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    war_id: Mapped[int] = mapped_column(
        ForeignKey("wars.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    checks_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    blocking_errors_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    warnings_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    missing_requirements_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    validator_version: Mapped[str] = mapped_column(String(48), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class VisualCounterfactualScenario(Base):
    """Stored hypothetical counterfactual perturbation and comparison against baseline strategy."""

    __tablename__ = "visual_counterfactual_scenarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("visual_analysis_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    baseline_strategy_id: Mapped[int] = mapped_column(
        ForeignKey("tactical_strategies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    war_id: Mapped[int] = mapped_column(
        ForeignKey("wars.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scenario_type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    parameters_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    modified_strategy_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    changed_decisions_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    constraint_recheck_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    comparison_delta_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    provenance_tag: Mapped[str] = mapped_column(
        String(48), default="HYPOTHETICAL_SCENARIO", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class AttackBlueprint(Base):
    """Structured normalized coordinates for interactive annotated battle blueprint."""

    __tablename__ = "attack_blueprints"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("visual_analysis_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    strategy_id: Mapped[int] = mapped_column(
        ForeignKey("tactical_strategies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    war_id: Mapped[int] = mapped_column(
        ForeignKey("wars.id", ondelete="CASCADE"), nullable=False, index=True
    )
    media_asset_id: Mapped[int | None] = mapped_column(
        ForeignKey("uploaded_media_assets.id", ondelete="SET NULL"), nullable=True
    )
    blueprint_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    validation_status: Mapped[str] = mapped_column(String(32), nullable=False)
    layers_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class LiveCalloutEvent(Base):
    """Advisory live callout emitted from verified screen-share or video frame transitions."""

    __tablename__ = "live_callout_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("visual_analysis_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    strategy_id: Mapped[int | None] = mapped_column(
        ForeignKey("tactical_strategies.id", ondelete="SET NULL"), nullable=True
    )
    war_id: Mapped[int] = mapped_column(
        ForeignKey("wars.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_code: Mapped[str] = mapped_column(String(64), nullable=False)
    callout_text: Mapped[str] = mapped_column(Text, nullable=False)
    related_stage: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_source: Mapped[str] = mapped_column(String(120), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    processing_mode: Mapped[str] = mapped_column(String(64), nullable=False)
    is_uncertain: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    frame_metrics_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class ScoutReportSnapshot(Base):
    """Persisted Scout Intelligence Report tied to a visual session's active base analysis."""

    __tablename__ = "scout_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("visual_analysis_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    war_id: Mapped[int] = mapped_column(
        ForeignKey("wars.id", ondelete="CASCADE"), nullable=False, index=True
    )
    media_asset_id: Mapped[int | None] = mapped_column(
        ForeignKey("uploaded_media_assets.id", ondelete="SET NULL"), nullable=True
    )
    provider_used: Mapped[str] = mapped_column(String(80), nullable=False)
    analysis_status: Mapped[str] = mapped_column(String(48), nullable=False)
    report_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class VisualOrchestrationRun(Base):
    """Structured multi-agent execution ledger tracing Scout->Threat->Tactician->RedTeam->Critic->Validator."""

    __tablename__ = "visual_agent_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("visual_analysis_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    war_id: Mapped[int] = mapped_column(
        ForeignKey("wars.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    max_revisions: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    revisions_performed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    steps_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    final_strategy_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    final_validation_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
