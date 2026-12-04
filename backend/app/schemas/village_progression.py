"""Pydantic v2 schemas for Module 3: Chief Command & Village Progression."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

MemoryCategory = Literal[
    "WAR_HISTORY",
    "ATTACK_STRATEGIES",
    "ARMY_CONFIGURATIONS",
    "BASE_ANALYSIS",
    "USER_CONFIRMED_OUTCOMES",
    "VILLAGE_PROGRESSION",
    "UPGRADE_HISTORY",
    "USER_PREFERENCES",
    "AGENT_DECISIONS",
]

ALL_MEMORY_CATEGORIES: tuple[str, ...] = (
    "WAR_HISTORY",
    "ATTACK_STRATEGIES",
    "ARMY_CONFIGURATIONS",
    "BASE_ANALYSIS",
    "USER_CONFIRMED_OUTCOMES",
    "VILLAGE_PROGRESSION",
    "UPGRADE_HISTORY",
    "USER_PREFERENCES",
    "AGENT_DECISIONS",
)

MemoryVerificationStatus = Literal[
    "USER_CONFIRMED_FACT",
    "OBSERVED_OUTCOME",
    "AI_RECOMMENDATION",
    "UNVERIFIED_INFO",
]

ProgressionGoal = Literal[
    "balanced",
    "war_ready",
    "strategic_rush",
    "hero_max",
    "th_push",
]

UpgradeCategory = Literal[
    "defense",
    "hero",
    "lab",
    "army",
    "economy",
    "siege",
    "wall",
]

ResourceType = Literal["gold", "elixir", "dark_elixir", "none", "unknown"]
UpgradePriority = Literal["critical", "high", "medium", "low"]
UpgradeStatus = Literal["queued", "in_progress", "completed"]
ChiefVerdict = Literal[
    "APPROVED",
    "APPROVED_WITH_CONDITIONS",
    "CONFLICTS_DETECTED",
    "INSUFFICIENT_DATA",
]
AgentExecutionStatus = Literal[
    "COMPLETED",
    "COMPLETED_WITH_WARNINGS",
    "NEEDS_USER_APPROVAL",
    "INSUFFICIENT_DATA",
    "DEGRADED",
    "FAILED",
]

_SENSITIVE_KEY_PATTERN = re.compile(
    r"(password|passwd|secret|api_?key|access_?token|refresh_?token|private_?key|bearer|authorization|credential|jwt)",
    re.IGNORECASE,
)
_SENSITIVE_VALUE_PATTERNS = (
    re.compile(r"AIza[0-9A-Za-z\-_]{20,}"),
    re.compile(r"sk-[0-9A-Za-z\-_]{16,}"),
    re.compile(r"gh[pousr]_[0-9A-Za-z]{20,}"),
    re.compile(r"xox[baprs]-[0-9A-Za-z\-]{10,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
)


def assert_no_sensitive_secrets(value: Any, path: str = "payload") -> None:
    """Reject password/API-key/token values from being persisted inside Memory Records."""
    if isinstance(value, dict):
        for raw_key, raw_val in value.items():
            key_str = str(raw_key)
            if _SENSITIVE_KEY_PATTERN.search(key_str):
                raise ValueError(
                    f"Sensitive credential field '{key_str}' is forbidden in Memory records ({path})."
                )
            assert_no_sensitive_secrets(raw_val, f"{path}.{key_str}")
    elif isinstance(value, list):
        for idx, item in enumerate(value):
            assert_no_sensitive_secrets(item, f"{path}[{idx}]")
    elif isinstance(value, str):
        for pattern in _SENSITIVE_VALUE_PATTERNS:
            if pattern.search(value):
                raise ValueError(
                    f"Secret or API token material is forbidden in Memory records ({path})."
                )
        if _SENSITIVE_KEY_PATTERN.search(value) and (":" in value or "=" in value):
            raise ValueError(
                f"Credential key-value pair detected in Memory text ({path}); strip secrets first."
            )


def _normalize_level_map(raw: dict[str, int]) -> dict[str, int]:
    cleaned: dict[str, int] = {}
    for k, v in raw.items():
        name = str(k).strip()
        if not name:
            raise ValueError("Item name cannot be blank.")
        if int(v) < 0:
            raise ValueError(f"Level/count for '{name}' cannot be negative.")
        cleaned[name] = int(v)
    return cleaned


class BuilderAssignmentInput(BaseModel):
    """One active or occupied builder slot in the player's village."""

    builder_slot: int = Field(..., ge=1, le=6)
    task_name: str = Field(..., min_length=1, max_length=100)
    category: UpgradeCategory = "defense"
    remaining_hours: float | None = Field(default=None, ge=0.0, le=24 * 45)
    is_timer_known: bool = True
    notes: str | None = Field(default=None, max_length=250)


class CurrentResearchInput(BaseModel):
    """Active Laboratory research slot if currently occupied."""

    name: str = Field(..., min_length=1, max_length=100)
    category: Literal["troop", "spell", "siege", "unknown"] = "troop"
    from_level: int | None = Field(default=None, ge=1, le=30)
    to_level: int | None = Field(default=None, ge=1, le=30)
    remaining_hours: float | None = Field(default=None, ge=0.0, le=24 * 45)
    is_timer_known: bool = True


class VillageProfileCreate(BaseModel):
    """Payload for creating a persisted Module 3 Village Profile."""

    player_name: str = Field(..., min_length=1, max_length=80)
    profile_label: str | None = Field(default=None, max_length=120)
    war_id: int | None = Field(default=None, ge=1)
    player_id: int | None = Field(default=None, ge=1)
    town_hall: int = Field(..., ge=1, le=19)
    builders_total: int = Field(default=5, ge=1, le=6)
    builder_assignments: list[BuilderAssignmentInput] = Field(default_factory=list)
    lab_level: int | None = Field(default=None, ge=0, le=16)
    current_research: CurrentResearchInput | None = None
    gold: int | None = Field(default=None, ge=0)
    elixir: int | None = Field(default=None, ge=0)
    dark_elixir: int | None = Field(default=None, ge=0)
    gems: int | None = Field(default=None, ge=0)
    gold_storage_cap: int | None = Field(default=None, ge=0)
    elixir_storage_cap: int | None = Field(default=None, ge=0)
    dark_elixir_storage_cap: int | None = Field(default=None, ge=0)
    hero_levels: dict[str, int] = Field(default_factory=dict)
    troop_levels: dict[str, int] = Field(default_factory=dict)
    spell_levels: dict[str, int] = Field(default_factory=dict)
    siege_levels: dict[str, int] = Field(default_factory=dict)
    building_levels: dict[str, int] = Field(default_factory=dict)
    magic_items: dict[str, int] = Field(default_factory=dict)
    preferred_army: str | None = Field(default=None, max_length=120)
    progression_goal: ProgressionGoal = "balanced"
    notes: str | None = Field(default=None, max_length=1500)

    @field_validator(
        "hero_levels",
        "troop_levels",
        "spell_levels",
        "siege_levels",
        "building_levels",
        "magic_items",
    )
    @classmethod
    def validate_maps(cls, value: dict[str, int]) -> dict[str, int]:
        return _normalize_level_map(value)

    @model_validator(mode="after")
    def validate_builder_slots(self) -> VillageProfileCreate:
        seen_slots: set[int] = set()
        for item in self.builder_assignments:
            if item.builder_slot > self.builders_total:
                raise ValueError(
                    f"Builder slot {item.builder_slot} exceeds builders_total={self.builders_total}."
                )
            if item.builder_slot in seen_slots:
                raise ValueError(
                    f"Builder slot {item.builder_slot} cannot hold two active assignments at the same time."
                )
            seen_slots.add(item.builder_slot)
        return self


class VillageProfileUpdate(BaseModel):
    """Partial update payload for an existing Village Profile."""

    player_name: str | None = Field(default=None, min_length=1, max_length=80)
    profile_label: str | None = Field(default=None, max_length=120)
    war_id: int | None = Field(default=None, ge=1)
    player_id: int | None = Field(default=None, ge=1)
    town_hall: int | None = Field(default=None, ge=1, le=19)
    builders_total: int | None = Field(default=None, ge=1, le=6)
    builder_assignments: list[BuilderAssignmentInput] | None = None
    lab_level: int | None = Field(default=None, ge=0, le=16)
    current_research: CurrentResearchInput | None = None
    clear_current_research: bool = False
    gold: int | None = Field(default=None, ge=0)
    elixir: int | None = Field(default=None, ge=0)
    dark_elixir: int | None = Field(default=None, ge=0)
    gems: int | None = Field(default=None, ge=0)
    gold_storage_cap: int | None = Field(default=None, ge=0)
    elixir_storage_cap: int | None = Field(default=None, ge=0)
    dark_elixir_storage_cap: int | None = Field(default=None, ge=0)
    hero_levels: dict[str, int] | None = None
    troop_levels: dict[str, int] | None = None
    spell_levels: dict[str, int] | None = None
    siege_levels: dict[str, int] | None = None
    building_levels: dict[str, int] | None = None
    magic_items: dict[str, int] | None = None
    preferred_army: str | None = Field(default=None, max_length=120)
    progression_goal: ProgressionGoal | None = None
    notes: str | None = Field(default=None, max_length=1500)

    @field_validator(
        "hero_levels",
        "troop_levels",
        "spell_levels",
        "siege_levels",
        "building_levels",
        "magic_items",
    )
    @classmethod
    def validate_optional_maps(cls, value: dict[str, int] | None) -> dict[str, int] | None:
        if value is None:
            return None
        return _normalize_level_map(value)


class VillageCompletenessStatus(BaseModel):
    """Explicit readiness and missing-field tracker (never fabricates unentered stats)."""

    is_complete_for_planning: bool
    completeness_pct: int
    available_builders_count: int
    busy_builders_count: int
    missing_fields: list[str]
    warnings: list[str]


class VillageProfileRead(BaseModel):
    """Serialized Village Profile with live builder occupancy summary."""

    id: int
    war_id: int | None
    player_id: int | None
    player_name: str
    profile_label: str | None
    town_hall: int
    builders_total: int
    builder_assignments: list[BuilderAssignmentInput]
    lab_level: int | None
    current_research: CurrentResearchInput | None
    gold: int | None
    elixir: int | None
    dark_elixir: int | None
    gems: int | None
    gold_storage_cap: int | None
    elixir_storage_cap: int | None
    dark_elixir_storage_cap: int | None
    hero_levels: dict[str, int]
    troop_levels: dict[str, int]
    spell_levels: dict[str, int]
    siege_levels: dict[str, int]
    building_levels: dict[str, int]
    magic_items: dict[str, int]
    preferred_army: str | None
    progression_goal: ProgressionGoal
    notes: str | None
    completeness: VillageCompletenessStatus
    created_at: datetime
    updated_at: datetime


class ResourceSnapshotCreate(BaseModel):
    """Record current Gold, Elixir, Dark Elixir, and Gems snapshot."""

    profile_id: int = Field(..., ge=1)
    gold: int | None = Field(default=None, ge=0)
    elixir: int | None = Field(default=None, ge=0)
    dark_elixir: int | None = Field(default=None, ge=0)
    gems: int | None = Field(default=None, ge=0)
    notes: str | None = Field(default=None, max_length=400)


class ResourceSnapshotRead(BaseModel):
    """Persisted resource snapshot row."""

    id: int
    profile_id: int
    gold: int | None
    elixir: int | None
    dark_elixir: int | None
    gems: int | None
    captured_source: str
    notes: str | None
    created_at: datetime


class VillageUpgradeItemCreate(BaseModel):
    """Create a queued, in-progress, or completed village upgrade item."""

    profile_id: int = Field(..., ge=1)
    name: str = Field(..., min_length=1, max_length=100)
    category: UpgradeCategory = "defense"
    from_level: int | None = Field(default=None, ge=0, le=120)
    to_level: int | None = Field(default=None, ge=1, le=120)
    duration_hours: float | None = Field(default=None, ge=0.0, le=24 * 45)
    resource_type: ResourceType = "unknown"
    resource_cost: int | None = Field(default=None, ge=0)
    priority: UpgradePriority = "high"
    status: UpgradeStatus = "queued"
    builder_slot: int | None = Field(default=None, ge=1, le=6)
    notes: str | None = Field(default=None, max_length=400)

    @model_validator(mode="after")
    def validate_levels(self) -> VillageUpgradeItemCreate:
        if (
            self.from_level is not None
            and self.to_level is not None
            and self.to_level <= self.from_level
        ):
            raise ValueError("to_level must be greater than from_level.")
        return self


class VillageUpgradeItemUpdate(BaseModel):
    """Update priority, status, builder slot, timer, or cost of an upgrade item."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    category: UpgradeCategory | None = None
    from_level: int | None = Field(default=None, ge=0, le=120)
    to_level: int | None = Field(default=None, ge=1, le=120)
    duration_hours: float | None = Field(default=None, ge=0.0, le=24 * 45)
    resource_type: ResourceType | None = None
    resource_cost: int | None = Field(default=None, ge=0)
    priority: UpgradePriority | None = None
    status: UpgradeStatus | None = None
    builder_slot: int | None = Field(default=None, ge=1, le=6)
    clear_builder_slot: bool = False
    notes: str | None = Field(default=None, max_length=400)


class VillageUpgradeItemRead(BaseModel):
    """Serialized village upgrade queue item."""

    id: int
    profile_id: int
    name: str
    category: UpgradeCategory
    from_level: int | None
    to_level: int | None
    duration_hours: float | None
    resource_type: ResourceType
    resource_cost: int | None
    priority: UpgradePriority
    status: UpgradeStatus
    builder_slot: int | None
    notes: str | None
    created_at: datetime
    updated_at: datetime


class BuilderSlotAllocation(BaseModel):
    """Conflict-free schedule entry for one builder slot."""

    builder_slot: int
    current_task: str | None = None
    current_remaining_hours: float | None = None
    assigned_upgrades: list[dict[str, Any]] = Field(default_factory=list)
    idle_until_hour: float
    is_provisional: bool = False
    note: str


class LabRecommendation(BaseModel):
    """Laboratory research guidance aligned with preferred army and troop levels."""

    upgrade_name: str
    category: str
    priority: UpgradePriority
    rationale: str
    status: str
    duration_hours: float | None = None
    resource_cost: int | None = None
    resource_type: ResourceType = "unknown"
    is_provisional: bool = False


class HeroRecommendation(BaseModel):
    """Hero progression guidance checking war availability and Dark Elixir competition."""

    hero_name: str
    current_level: int | None = None
    action: str
    war_conflict_risk: Literal["none", "moderate", "high", "unknown"]
    rationale: str


class MagicItemRecommendation(BaseModel):
    """Save-vs-Use recommendation strictly constrained to Magic Items the player owns."""

    item_name: str
    owned_count: int
    verdict: Literal["USE_NOW", "SAVE_FOR_HIGH_VALUE", "HOLD_MISSING_TIMER_INFO"]
    target_upgrade: str | None = None
    opportunity_cost_note: str


class ResourceShortfallSummary(BaseModel):
    """Tracked reserves vs queued demand without inventing unentered resource amounts."""

    gold_available: int | None
    elixir_available: int | None
    dark_elixir_available: int | None
    gems_available: int | None
    queued_gold_cost: int
    queued_elixir_cost: int
    queued_dark_elixir_cost: int
    gold_shortfall: int | None
    elixir_shortfall: int | None
    dark_elixir_shortfall: int | None
    unknown_cost_item_count: int
    resource_notes: list[str]


class SevenDayBlueprintDay(BaseModel):
    """One day inside the 7-day village progression schedule."""

    day_number: int = Field(..., ge=1, le=7)
    focus: str
    builder_actions: list[str]
    lab_action: str
    resource_expectation: str
    is_provisional: bool
    missing_inputs: list[str] = Field(default_factory=list)


class ProgressionPlanRequest(BaseModel):
    """Request parameters to generate and persist an Economy Agent plan."""

    profile_id: int = Field(..., ge=1)
    war_id: int | None = Field(default=None, ge=1)
    use_llm_enrichment: bool = False


class ProgressionPlanRead(BaseModel):
    """Serialized Economy Agent plan and 7-day blueprint."""

    id: int
    profile_id: int
    war_id: int | None
    planning_mode: str
    is_provisional: bool
    economy_summary: str
    builder_schedule: list[BuilderSlotAllocation]
    lab_recommendations: list[LabRecommendation]
    hero_recommendations: list[HeroRecommendation]
    resource_analysis: ResourceShortfallSummary
    magic_item_recommendations: list[MagicItemRecommendation]
    seven_day_blueprint: list[SevenDayBlueprintDay]
    warnings: list[str]
    explanations: list[str]
    created_at: datetime


class MemoryRecordCreate(BaseModel):
    """Create a structured Memory Agent record across any of the 9 supported categories."""

    profile_id: int | None = Field(default=None, ge=1)
    war_id: int | None = Field(default=None, ge=1)
    visual_session_id: int | None = Field(default=None, ge=1)
    category: MemoryCategory
    title: str = Field(..., min_length=2, max_length=140)
    source: str = Field(default="user_input", min_length=2, max_length=80)
    verification_status: MemoryVerificationStatus = "USER_CONFIRMED_FACT"
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    content: dict[str, Any] = Field(default_factory=dict)

    @field_validator("title", "source")
    @classmethod
    def check_strings_clean(cls, value: str) -> str:
        assert_no_sensitive_secrets(value, "memory_text")
        return value.strip()

    @field_validator("content")
    @classmethod
    def check_content_clean(cls, value: dict[str, Any]) -> dict[str, Any]:
        assert_no_sensitive_secrets(value, "content")
        return value


class MemoryRecordUpdate(BaseModel):
    """Inspect, correct, or update verification status of a Memory record."""

    title: str | None = Field(default=None, min_length=2, max_length=140)
    category: MemoryCategory | None = None
    verification_status: MemoryVerificationStatus | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    content: dict[str, Any] | None = None
    correction_note: str | None = Field(default=None, max_length=500)

    @field_validator("title", "correction_note")
    @classmethod
    def check_optional_strings(cls, value: str | None) -> str | None:
        if value is not None:
            assert_no_sensitive_secrets(value, "memory_update_text")
            return value.strip()
        return None

    @field_validator("content")
    @classmethod
    def check_optional_content(cls, value: dict[str, Any] | None) -> dict[str, Any] | None:
        if value is not None:
            assert_no_sensitive_secrets(value, "content")
        return value


class MemoryRecordRead(BaseModel):
    """Persisted Memory Agent record with provenance and verification tags."""

    id: int
    memory_uid: str
    profile_id: int | None
    war_id: int | None
    visual_session_id: int | None
    category: MemoryCategory
    title: str
    source: str
    verification_status: MemoryVerificationStatus
    confidence: float
    content: dict[str, Any]
    user_corrected: bool
    correction_note: str | None
    created_at: datetime
    updated_at: datetime


class MemoryPatternSummary(BaseModel):
    """Deterministic pattern extraction distilled strictly from persisted records."""

    total_records: int
    category_counts: dict[str, int]
    verified_outcome_count: int
    ai_proposal_only_count: int
    inferred_preferred_armies: list[str]
    repeated_risk_warnings: list[str]
    completed_upgrades_count: int
    notes: list[str]


class MemorySyncRequest(BaseModel):
    """Request to index existing Module 1, 2, and 3 records into Memory Agent without overwriting user facts."""

    profile_id: int | None = Field(default=None, ge=1)
    war_id: int | None = Field(default=None, ge=1)
    visual_session_id: int | None = Field(default=None, ge=1)


class MemorySyncResponse(BaseModel):
    """Summary of newly indexed vs already-tracked Memory records."""

    created_count: int
    skipped_existing_count: int
    total_memories: int
    created_memory_uids: list[str]


class ChiefConflictItem(BaseModel):
    """Concrete cross-module or short-vs-long-term conflict surfaced by Chief Reviewer."""

    conflict_id: str
    severity: Literal["high", "medium", "low"]
    modules_involved: list[str]
    title: str
    description: str
    evidence: list[str]


class ChiefTradeoffItem(BaseModel):
    """Balanced short-term war vs long-term economy trade-off analysis."""

    topic: str
    short_term_impact: str
    long_term_impact: str
    recommended_balance: str


class ChiefRecommendationItem(BaseModel):
    """Consolidated action item attributed to a responsible module agent."""

    priority: Literal["critical", "high", "medium", "low"]
    action: str
    rationale: str
    owner_agent: Literal[
        "economy_agent",
        "memory_agent",
        "war_allocation_agent",
        "battle_tactician",
        "player_chief",
    ]


class ChiefApprovalDecision(BaseModel):
    """Decision gate requiring explicit human Chief confirmation."""

    decision_id: str
    prompt: str
    options: list[str]
    default_safe_choice: str
    reason: str


class ChiefReviewRequest(BaseModel):
    """Trigger Chief Reviewer across Modules 1, 2, and 3."""

    profile_id: int | None = Field(default=None, ge=1)
    war_id: int | None = Field(default=None, ge=1)
    visual_session_id: int | None = Field(default=None, ge=1)
    use_llm_enrichment: bool = False


class ChiefReviewerReportRead(BaseModel):
    """Consolidated strategic review spanning Module 1, Module 2, and Module 3."""

    id: int
    profile_id: int | None
    war_id: int | None
    visual_session_id: int | None
    progression_plan_id: int | None
    overall_verdict: ChiefVerdict
    executive_summary: str
    cross_module_inputs: dict[str, Any]
    conflicts_detected: list[ChiefConflictItem]
    unsupported_claims: list[str]
    missing_information: list[str]
    tradeoffs: list[ChiefTradeoffItem]
    recommendations: list[ChiefRecommendationItem]
    decisions_requiring_approval: list[ChiefApprovalDecision]
    confidence: float
    created_at: datetime


class AgentExecutionRecord(BaseModel):
    """Normalized multi-agent output contract shared across Memory, Economy, and Chief Reviewer."""

    agent_id: str
    task: str
    input_references: list[str]
    findings: list[str]
    evidence: list[str]
    recommendations: list[str]
    confidence: float = Field(..., ge=0.0, le=1.0)
    warnings: list[str] = Field(default_factory=list)
    execution_status: AgentExecutionStatus


class Module3OrchestrateRequest(BaseModel):
    """Execute the full Module 3 multi-agent orchestration pipeline."""

    profile_id: int = Field(..., ge=1)
    war_id: int | None = Field(default=None, ge=1)
    visual_session_id: int | None = Field(default=None, ge=1)
    sync_memories: bool = True
    use_llm_enrichment: bool = False


class Module3OrchestrationRunRead(BaseModel):
    """Persisted Module 3 orchestration run tracing all pipeline stages."""

    id: int
    profile_id: int
    war_id: int | None
    visual_session_id: int | None
    status: str
    progression_plan_id: int | None
    chief_report_id: int | None
    pipeline_stages: list[str]
    agent_outputs: list[AgentExecutionRecord]
    created_at: datetime


class VillageWorkspaceDetail(BaseModel):
    """Complete hydrated Module 3 workspace state for the selected village profile."""

    profile: VillageProfileRead
    linked_war_summary: dict[str, Any] | None = None
    linked_visual_session_summary: dict[str, Any] | None = None
    resource_snapshots: list[ResourceSnapshotRead]
    upgrade_items: list[VillageUpgradeItemRead]
    latest_plan: ProgressionPlanRead | None = None
    latest_chief_report: ChiefReviewerReportRead | None = None
    latest_orchestration: Module3OrchestrationRunRead | None = None
    memory_records: list[MemoryRecordRead]
    memory_patterns: MemoryPatternSummary
