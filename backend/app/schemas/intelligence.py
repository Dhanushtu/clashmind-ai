"""Pydantic schemas for the Deterministic Intelligence Processing Report."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ProvenanceNote


class MissingPairSummary(BaseModel):
    """Identifies a missing compatibility assessment between an active player and available target."""

    player_id: int
    player_name: str
    player_town_hall: int
    enemy_target_id: int
    target_position: int
    target_name: str
    target_town_hall: int


class PlayerReadinessSummary(BaseModel):
    """Verified readiness summary for one allied player."""

    player_id: int
    player_name: str
    town_hall: int
    remaining_attacks: int
    assessed_target_count: int
    eligible_target_count: int
    has_missing_notes: bool
    status: str


class TargetReadinessSummary(BaseModel):
    """Verified readiness summary for one enemy target."""

    enemy_target_id: int
    map_position: int
    target_name: str
    town_hall: int
    is_available: bool
    attack_capacity: int
    assessed_player_count: int
    eligible_player_count: int
    has_missing_scout_notes: bool
    status: str


class WarIntelligenceReport(BaseModel):
    """Structured war intelligence assessment generated from verified database inputs."""

    war_id: int
    war_name: str
    generated_at: datetime
    processor_name: str
    processor_mode: str
    processor_disclosure: str
    gemini_adapter_status: str

    total_players: int
    active_attackers: int
    total_remaining_attacks: int
    player_town_hall_distribution: dict[str, int]

    total_targets: int
    available_targets: int
    unavailable_targets: int
    total_target_attack_slots: int
    target_town_hall_distribution: dict[str, int]

    attack_capacity_balance: int
    capacity_status: str

    total_possible_active_pairs: int
    assessed_active_pairs: int
    eligible_active_pairs: int
    ineligible_active_pairs: int
    assessment_coverage_pct: float

    players_with_zero_eligible_targets: list[str]
    targets_with_zero_eligible_players: list[str]
    missing_assessments: list[MissingPairSummary]
    missing_information_flags: list[str]

    player_summaries: list[PlayerReadinessSummary]
    target_summaries: list[TargetReadinessSummary]
    provenance_notes: list[ProvenanceNote] = Field(default_factory=list)
