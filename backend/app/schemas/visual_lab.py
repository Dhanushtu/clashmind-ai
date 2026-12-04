"""Pydantic v2 request and response schemas for Module 2: Visual Counterfactual Attack Lab."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.domain.coc_mechanics import SUPPORTED_BUILDING_CLASSES

ProvenanceTag = Literal[
    "VERIFIED_INPUT",
    "DERIVED_RESULT",
    "HYPOTHETICAL_SCENARIO",
    "MISSING_INFORMATION",
    "LLM_GENERATED_CLAIM",
]

ValidationStatus = Literal[
    "VALID",
    "INVALID",
    "VALID_WITH_WARNINGS",
    "NEEDS_MORE_INFORMATION",
]

ObservationStatus = Literal["CONFIRMED", "PROBABLE", "INFERRED", "UNCERTAIN", "OBSCURED"]
AttackObjectiveType = Literal["3_star_push", "safe_2_star", "th_snipe_blimp", "anti_time_fail"]

TrapClassification = Literal["CONFIRMED_TRAP", "PREDICTED_TRAP_ZONE", "UNKNOWN"]

CounterfactualScenarioType = Literal[
    "entry_blocked",
    "troop_unavailable",
    "tank_removed",
    "opposite_side_entry",
    "avoid_trap_zone",
    "early_cc_trigger",
    "key_defense_active",
    "funnel_fails",
]


class VisualSessionCreate(BaseModel):
    """Create a visual attack-planning session scoped to a War (and optional EnemyTarget)."""

    war_id: int = Field(ge=1)
    enemy_target_id: int | None = Field(default=None, ge=1)
    title: str = Field(min_length=2, max_length=160)
    input_mode: Literal["screenshot", "video", "live_stream"] = "screenshot"
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("title")
    @classmethod
    def clean_title(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Session title must contain at least 2 characters.")
        return cleaned


class MediaAssetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: int
    war_id: int
    media_type: str
    file_uuid: str
    original_filename: str
    mime_type: str
    file_size_bytes: int
    width: int
    height: int
    normalized_width: int
    normalized_height: int
    duration_seconds: float | None
    fps: float | None
    sha256_hex: str
    processing_status: str
    error_message: str | None
    telemetry_json: dict[str, Any]
    is_active: bool
    image_url: str | None = None
    created_at: datetime


class ExtractedVideoFrameRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: int
    media_asset_id: int
    frame_index: int
    timestamp_seconds: float
    width: int
    height: int
    dhash_hex: str
    is_duplicate: bool
    detection_count: int
    image_url: str | None = None
    created_at: datetime


class VideoProcessRequest(BaseModel):
    media_asset_id: int | None = Field(default=None, ge=1)
    sample_fps: float = Field(default=1.0, gt=0.1, le=5.0)
    max_frames: int = Field(default=12, ge=1, le=24)
    dedup_hamming_threshold: int = Field(default=6, ge=0, le=32)


class AnalyzeVisualRequest(BaseModel):
    media_asset_id: int | None = Field(default=None, ge=1)
    include_unclassified_proposals: bool = True
    max_proposals: int = Field(default=16, ge=1, le=40)
    use_multimodal_vision: bool = True
    detector_adapter: Literal["auto", "opencv_honest", "coc_base_rec_yolov8s_apache2"] = "auto"


class ImageTransformRequest(BaseModel):
    rotate_degrees: Literal[0, 90, 180, 270] = 0
    crop_x: float = Field(default=0.0, ge=0.0, lt=1.0)
    crop_y: float = Field(default=0.0, ge=0.0, lt=1.0)
    crop_w: float = Field(default=1.0, gt=0.05, le=1.0)
    crop_h: float = Field(default=1.0, gt=0.05, le=1.0)


class ScoutReportRead(BaseModel):
    id: int
    session_id: int
    war_id: int
    media_asset_id: int | None
    provider_used: str
    analysis_status: str
    report: dict[str, Any]
    created_at: datetime


class DetectorCapabilitiesRead(BaseModel):
    detector_mode: str
    automatic_model_available: bool
    model_name: str
    model_source: str
    model_license: str
    supported_classes: list[str]
    limitations: list[str]
    available_adapters: list[dict[str, Any]] = Field(default_factory=list)
    deploy_zone_status: dict[str, Any] = Field(default_factory=dict)


class SimilarBaseMatchItem(BaseModel):
    reference_id: str
    disparity: float
    similarity_score: float
    matched_defenses_count: int
    query_mappable_count: int
    total_reference_objects: int
    youtube_link: str | None = None


class SimilarBaseSearchResponse(BaseModel):
    session_id: int
    status: str
    dataset_provenance: str
    reference_count: int
    query_mappable_count: int = 0
    matches: list[SimilarBaseMatchItem]
    limitations: list[str]


class DeployZoneAnalysisRead(BaseModel):
    session_id: int
    adapter_status: dict[str, Any]
    mode: str
    provenance_tag: ProvenanceTag
    no_deploy_coverage_pct: float | None = None
    deployable_coverage_pct: float | None = None
    no_deploy_polygons: list[list[list[float]]] = Field(default_factory=list)
    deployable_markers_check: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class DetectionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: int
    war_id: int
    media_asset_id: int | None
    frame_id: int | None
    building_class: str
    label: str
    bbox_x: float
    bbox_y: float
    bbox_w: float
    bbox_h: float
    center_x: float
    center_y: float
    confidence: float
    detection_source: str
    verification_status: str
    observation_status: ObservationStatus = "UNCERTAIN"
    estimated_level: int | None = None
    threat_category: str | None = None
    frame_timestamp_seconds: float | None = None
    is_manual_override: bool
    notes: str | None
    provenance_tag: ProvenanceTag
    created_at: datetime
    updated_at: datetime


class DetectionCreateRequest(BaseModel):
    """Manual or user-assisted building annotation on normalized [0, 1] canvas coordinates."""

    building_class: str = Field(min_length=2, max_length=64)
    label: str | None = Field(default=None, max_length=120)
    bbox_x: float = Field(ge=0.0, lt=1.0)
    bbox_y: float = Field(ge=0.0, lt=1.0)
    bbox_w: float = Field(gt=0.005, le=1.0)
    bbox_h: float = Field(gt=0.005, le=1.0)
    media_asset_id: int | None = Field(default=None, ge=1)
    notes: str | None = Field(default=None, max_length=500)
    estimated_level: int | None = Field(default=None, ge=1, le=25)
    observation_status: ObservationStatus | None = None
    confirm_immediately: bool = True

    @field_validator("building_class")
    @classmethod
    def check_building_class(cls, v: str) -> str:
        norm = v.strip().lower()
        if norm not in SUPPORTED_BUILDING_CLASSES:
            raise ValueError(
                f"Unsupported building_class={v!r}. Supported: {SUPPORTED_BUILDING_CLASSES}"
            )
        return norm

    @model_validator(mode="after")
    def check_bounds(self) -> "DetectionCreateRequest":
        if self.bbox_x + self.bbox_w > 1.001 or self.bbox_y + self.bbox_h > 1.001:
            raise ValueError("Bounding box (x+w, y+h) must fit within normalized [0.0, 1.0] bounds.")
        return self


class DetectionUpdateRequest(BaseModel):
    building_class: str | None = Field(default=None, min_length=2, max_length=64)
    label: str | None = Field(default=None, max_length=120)
    bbox_x: float | None = Field(default=None, ge=0.0, lt=1.0)
    bbox_y: float | None = Field(default=None, ge=0.0, lt=1.0)
    bbox_w: float | None = Field(default=None, gt=0.005, le=1.0)
    bbox_h: float | None = Field(default=None, gt=0.005, le=1.0)
    verification_status: Literal["unverified", "confirmed", "rejected", "needs_classification"] | None = None
    observation_status: ObservationStatus | None = None
    estimated_level: int | None = Field(default=None, ge=1, le=25)
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("building_class")
    @classmethod
    def check_building_class(cls, v: str | None) -> str | None:
        if v is None:
            return None
        norm = v.strip().lower()
        if norm not in SUPPORTED_BUILDING_CLASSES:
            raise ValueError(
                f"Unsupported building_class={v!r}. Supported: {SUPPORTED_BUILDING_CLASSES}"
            )
        return norm


class ConfirmDetectionsRequest(BaseModel):
    detection_ids: list[int] | None = None
    confirmed_by: str = Field(default="player", min_length=1, max_length=80)


class ConfirmedLayoutRead(BaseModel):
    id: int
    session_id: int
    war_id: int
    layout_version: int
    confirmed_by: str
    detection_ids: list[int]
    confirmed_buildings: list[dict[str, Any]]
    created_at: datetime


class AnalyzeVisualResponse(BaseModel):
    session_id: int
    media_asset: MediaAssetRead
    capabilities: DetectorCapabilitiesRead
    detections: list[DetectionRead]
    scout_report: ScoutReportRead | None = None
    disclosure: str


class ThreatCoverageZoneRead(BaseModel):
    detection_id: int
    building_class: str
    label: str
    center_x: float
    center_y: float
    min_range_tiles: float
    max_range_tiles: float
    normalized_min_radius: float
    normalized_max_radius: float
    target_type: str
    threat_weight: float
    provenance_tag: ProvenanceTag
    estimation_note: str


class OverlappingThreatZoneRead(BaseModel):
    zone_id: str
    label: str
    center_x: float
    center_y: float
    radius: float
    overlapping_defenses: list[str]
    combined_threat_score: float
    risk_level: Literal["extreme", "high", "moderate"]
    provenance_tag: ProvenanceTag


class ClanCastleRangeRead(BaseModel):
    available: bool
    status: Literal["confirmed_cc_range", "unverified_cc_provisional", "missing_cc"]
    center_x: float | None = None
    center_y: float | None = None
    trigger_range_tiles: float | None = None
    normalized_radius: float | None = None
    provenance_tag: ProvenanceTag
    note: str


class CandidateEntryZoneRead(BaseModel):
    zone_id: str
    compass_label: str
    entry_x: float
    entry_y: float
    estimated_pressure_score: float
    nearby_defenses: list[str]
    rationale: str
    provenance_tag: ProvenanceTag


class DangerousPathRegionRead(BaseModel):
    region_id: str
    label: str
    center_x: float
    center_y: float
    radius: float
    hazard_drivers: list[str]
    severity: Literal["high", "medium"]
    provenance_tag: ProvenanceTag


class ThreatMapRead(BaseModel):
    id: int
    session_id: int
    war_id: int
    mechanics_version: str
    mechanics_source: str
    coordinate_projection_note: str
    confirmed_building_count: int
    defense_summary: dict[str, Any]
    coverage_zones: list[ThreatCoverageZoneRead]
    overlapping_zones: list[OverlappingThreatZoneRead]
    cc_range: ClanCastleRangeRead
    candidate_entry_zones: list[CandidateEntryZoneRead]
    dangerous_path_regions: list[DangerousPathRegionRead]
    missing_information: list[str]
    created_at: datetime


class TroopEntry(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    quantity: int = Field(ge=1, le=360)
    level: int | None = Field(default=None, ge=1, le=20)

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return v.strip()


class HeroEntry(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    level: int | None = Field(default=None, ge=1, le=120)
    available: bool = True
    equipment: list[str] = Field(default_factory=list, max_length=4)

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return v.strip()


class SpellEntry(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    quantity: int = Field(ge=1, le=15)
    level: int | None = Field(default=None, ge=1, le=20)

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return v.strip()


class SiegeEntry(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    quantity: int = Field(default=1, ge=1, le=3)
    level: int | None = Field(default=None, ge=1, le=10)

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return v.strip()


class ArmyConfigurationUpsertRequest(BaseModel):
    troop_capacity_limit: int = Field(default=320, ge=20, le=400)
    spell_capacity_limit: int = Field(default=11, ge=0, le=20)
    player_town_hall: int | None = Field(default=None, ge=1, le=19)
    target_town_hall: int | None = Field(default=None, ge=1, le=19)
    attack_objective: AttackObjectiveType = "3_star_push"
    troops: list[TroopEntry] = Field(min_length=1, max_length=30)
    heroes: list[HeroEntry] = Field(default_factory=list, max_length=6)
    spells: list[SpellEntry] = Field(default_factory=list, max_length=15)
    siege_machines: list[SiegeEntry] = Field(default_factory=list, max_length=3)
    clan_castle_troops: list[TroopEntry] = Field(default_factory=list, max_length=10)
    strategy_preference: Literal[
        "balanced", "air", "ground", "hybrid", "queen_charge", "smash"
    ] = "balanced"
    notes: str | None = Field(default=None, max_length=800)


class ArmyConfigurationRead(BaseModel):
    id: int
    session_id: int
    war_id: int
    troop_capacity_limit: int
    spell_capacity_limit: int
    player_town_hall: int | None = None
    target_town_hall: int | None = None
    attack_objective: str = "3_star_push"
    troops: list[TroopEntry]
    heroes: list[HeroEntry]
    spells: list[SpellEntry]
    siege_machines: list[SiegeEntry]
    clan_castle_troops: list[TroopEntry]
    strategy_preference: str
    notes: str | None
    computed_troop_housing: int
    computed_spell_housing: int
    unknown_unit_warnings: list[str]
    created_at: datetime
    updated_at: datetime


class Point2D(BaseModel):
    x: float = Field(ge=0.0, le=1.0)
    y: float = Field(ge=0.0, le=1.0)
    label: str | None = None


class TacticalStrategyRead(BaseModel):
    id: int
    session_id: int
    war_id: int
    strategy_code: str
    name: str
    archetype: str
    revision_number: int
    status: str
    generation_mode: str
    provenance_tag: ProvenanceTag
    recommended_army: dict[str, Any]
    entry_point: dict[str, Any]
    funnel_plan: dict[str, Any]
    main_route: list[dict[str, Any]]
    alternative_route: list[dict[str, Any]]
    hero_sequence: list[dict[str, Any]]
    siege_recommendation: str | None
    spell_stages: list[dict[str, Any]]
    deployment_stages: list[dict[str, Any]]
    timing_windows: list[str]
    threats_addressed: list[str]
    known_weaknesses: list[str]
    required_assumptions: list[str]
    supporting_evidence: list[str]
    explanations: dict[str, str]
    created_at: datetime


class StrategyGenerateRequest(BaseModel):
    max_strategies: int = Field(default=3, ge=1, le=4)
    use_llm_enrichment: bool = True


class VisualRedTeamFindingRead(BaseModel):
    id: int
    session_id: int
    strategy_id: int
    war_id: int
    finding_code: str
    category: str
    severity: Literal["critical", "high", "medium", "low"]
    trap_classification: TrapClassification
    affected_route: str
    affected_region: dict[str, Any]
    evidence: list[str]
    risk_explanation: str
    confidence: float
    mitigation: str
    confirmed_status: Literal["confirmed", "hypothetical", "unknown"]
    rejects_strategy: bool
    provenance_tag: ProvenanceTag
    created_at: datetime


class VisualCriticReviewRead(BaseModel):
    id: int
    session_id: int
    strategy_id: int
    war_id: int
    critique_summary: str
    verified_strengths: list[str]
    weaknesses: list[str]
    unsupported_claims: list[str]
    contradictions: list[str]
    missing_evidence: list[str]
    required_corrections: list[str]
    unresolved_uncertainty: list[str]
    review_status: Literal["accept", "revise", "reject"]
    generation_mode: str
    provenance_tag: ProvenanceTag
    created_at: datetime


class ValidationCheckItemRead(BaseModel):
    check_name: str
    passed: bool
    severity: Literal["error", "warning", "info"]
    message: str


class VisualValidationReportRead(BaseModel):
    id: int
    session_id: int
    strategy_id: int
    war_id: int
    status: ValidationStatus
    verdict: Literal["PASS", "WARNING", "FAIL"] = "WARNING"
    checks: list[ValidationCheckItemRead]
    blocking_errors: list[str]
    warnings: list[str]
    missing_requirements: list[str]
    validator_version: str
    created_at: datetime


class VisualStrategyScopedRequest(BaseModel):
    strategy_id: int | None = Field(default=None, ge=1)


class CounterfactualRunRequest(BaseModel):
    baseline_strategy_id: int | None = Field(default=None, ge=1)
    scenario_type: CounterfactualScenarioType
    title: str | None = Field(default=None, max_length=160)
    troop_name: str | None = Field(default=None, max_length=60)
    defense_detection_id: int | None = Field(default=None, ge=1)
    trap_region: dict[str, Any] | None = None
    notes: str | None = Field(default=None, max_length=500)


class VisualCounterfactualRead(BaseModel):
    id: int
    session_id: int
    baseline_strategy_id: int
    war_id: int
    scenario_type: str
    title: str
    parameters: dict[str, Any]
    modified_strategy: dict[str, Any]
    changed_decisions: list[str]
    constraint_recheck: dict[str, Any]
    comparison_delta: dict[str, Any]
    explanation: str
    provenance_tag: ProvenanceTag
    created_at: datetime


class AttackBlueprintRead(BaseModel):
    id: int
    session_id: int
    strategy_id: int
    war_id: int
    media_asset_id: int | None
    blueprint_version: int
    validation_status: str
    layers: dict[str, Any]
    created_at: datetime


class LiveCalloutEventRead(BaseModel):
    id: int
    session_id: int
    strategy_id: int | None
    war_id: int
    event_code: str
    callout_text: str
    related_stage: str
    evidence_source: str
    confidence: float
    processing_mode: str
    is_uncertain: bool
    frame_metrics: dict[str, Any]
    created_at: datetime


class VisualSessionSummary(BaseModel):
    id: int
    war_id: int
    enemy_target_id: int | None
    title: str
    input_mode: str
    status: str
    detector_mode: str
    automatic_model_available: bool
    llm_mode: str
    created_at: datetime
    updated_at: datetime


class OrchestrateRequest(BaseModel):
    max_revisions: int = Field(default=2, ge=1, le=5)
    use_llm_enrichment: bool = True
    run_default_counterfactual: bool = True


class AgentStepLogRead(BaseModel):
    agent_name: str
    stage: str
    status: Literal["COMPLETED", "FAILED", "SKIPPED", "REVISED", "DEGRADED"]
    summary: str
    decisions: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class VisualOrchestrationRunRead(BaseModel):
    id: int
    session_id: int
    war_id: int
    status: str
    max_revisions: int
    revisions_performed: int
    steps: list[AgentStepLogRead]
    final_strategy_id: int | None
    final_validation_status: str | None
    error_summary: str | None
    created_at: datetime


class VisualSessionDetail(BaseModel):
    session: VisualSessionSummary
    war_name: str
    target_label: str | None
    capabilities: DetectorCapabilitiesRead
    llm_status: dict[str, Any]
    active_media: MediaAssetRead | None
    media_assets: list[MediaAssetRead]
    extracted_frames: list[ExtractedVideoFrameRead]
    detections: list[DetectionRead]
    confirmed_layout: ConfirmedLayoutRead | None
    latest_scout_report: ScoutReportRead | None = None
    threat_map: ThreatMapRead | None
    army_config: ArmyConfigurationRead | None
    strategies: list[TacticalStrategyRead]
    red_team_findings: list[VisualRedTeamFindingRead]
    critic_reviews: list[VisualCriticReviewRead]
    validation_reports: list[VisualValidationReportRead]
    counterfactuals: list[VisualCounterfactualRead]
    latest_blueprint: AttackBlueprintRead | None
    latest_orchestration: VisualOrchestrationRunRead | None = None
    live_callouts: list[LiveCalloutEventRead]
