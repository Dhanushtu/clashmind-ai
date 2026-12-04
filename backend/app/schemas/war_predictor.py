"""Pydantic v2 request and response schemas for War Attack Predictor & Official CoC API Ingestion."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CocApiIngestRequest(BaseModel):
    clan_tag: str = Field(min_length=2, max_length=32)

    @field_validator("clan_tag")
    @classmethod
    def clean_tag(cls, v: str) -> str:
        t = v.strip().upper()
        if not t.startswith("#"):
            t = f"#{t}"
        return t


class VerifiedWarAttackInput(BaseModel):
    """Single verified historical attack observation (used only for verified league/clan logs)."""

    war_key: str = Field(min_length=3, max_length=140)
    clan_tag: str = Field(min_length=2, max_length=40)
    opponent_tag: str = Field(min_length=2, max_length=40)
    war_state: str = Field(default="warEnded", max_length=40)
    war_size: int = Field(default=15, ge=5, le=50)
    attacks_per_member: int = Field(default=2, ge=1, le=2)

    attacker_tag: str = Field(min_length=2, max_length=40)
    attacker_name: str = Field(min_length=1, max_length=120)
    attacker_th: int = Field(ge=1, le=19)
    attacker_map_pos: int = Field(ge=1, le=50)
    attacker_hero_sum: int | None = Field(default=None, ge=0, le=500)
    attacker_exp_level: int | None = Field(default=None, ge=1, le=500)

    defender_tag: str = Field(min_length=2, max_length=40)
    defender_name: str = Field(min_length=1, max_length=120)
    defender_th: int = Field(ge=1, le=19)
    defender_map_pos: int = Field(ge=1, le=50)
    defender_hero_sum: int | None = Field(default=None, ge=0, le=500)

    attack_order: int = Field(ge=1, le=500)
    is_cleanup_attempt: bool = False
    prior_best_stars_on_defender: int = Field(default=0, ge=0, le=3)
    prior_best_destruction_on_defender: float = Field(default=0.0, ge=0.0, le=100.0)

    # Observed historical ground-truth outcome (training label ONLY, excluded from Mode 1 inference)
    stars: int = Field(ge=0, le=3)
    destruction_pct: float = Field(ge=0.0, le=100.0)
    duration_seconds: int | None = Field(default=None, ge=0, le=300)


class VerifiedBatchIngestRequest(BaseModel):
    source_label: str = Field(default="user_verified_import", min_length=3, max_length=64)
    records: list[VerifiedWarAttackInput] = Field(min_length=1, max_length=500)


class HistoricalWarAttackRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    war_key: str
    source: str
    clan_tag: str
    opponent_tag: str
    war_state: str
    war_size: int
    attacker_tag: str
    attacker_name: str
    attacker_th: int
    attacker_map_pos: int
    defender_tag: str
    defender_name: str
    defender_th: int
    defender_map_pos: int
    attack_order: int
    is_cleanup_attempt: bool
    prior_best_stars_on_defender: int
    stars: int
    destruction_pct: float
    duration_seconds: int | None
    recorded_at: datetime


class IngestResultResponse(BaseModel):
    status: str
    source: str
    clan_tag: str | None = None
    war_key: str | None = None
    war_state: str | None = None
    inserted_count: int
    skipped_duplicate_count: int
    total_dataset_rows: int
    distinct_wars: int
    message: str


class WarPredictorTrainRequest(BaseModel):
    notes: str | None = Field(default=None, max_length=500)


class WarPredictorModelRead(BaseModel):
    id: int | None = None
    model_version: str
    mode: str
    status: str
    algorithm: str
    dataset_rows: int
    distinct_wars: int
    positive_rate: float
    feature_names: list[str]
    forbidden_post_attack_features: list[str]
    metrics: dict[str, Any]
    feature_importances: list[dict[str, Any]]
    notes: str | None = None
    trained_at: datetime | None = None


class WarAttackPredictionRequest(BaseModel):
    """Strict Pre-Attack request contract (forbids duration_seconds, destruction_pct, or stars)."""

    model_config = ConfigDict(extra="forbid")

    war_id: int | None = Field(default=None, ge=1)
    mode: Literal["pre_attack", "in_attack_live"] = "pre_attack"
    attacker_tag: str | None = Field(default=None, max_length=40)
    attacker_name: str | None = Field(default=None, max_length=120)
    attacker_th: int = Field(ge=1, le=19)
    attacker_map_pos: int = Field(default=1, ge=1, le=50)
    attacker_hero_sum: int | None = Field(default=None, ge=0, le=500)
    defender_th: int = Field(ge=1, le=19)
    defender_map_pos: int = Field(default=1, ge=1, le=50)
    defender_hero_sum: int | None = Field(default=None, ge=0, le=500)
    war_size: int = Field(default=15, ge=5, le=50)
    attack_order: int = Field(default=1, ge=1, le=200)
    is_cleanup_attempt: bool = False
    prior_best_stars_on_defender: int = Field(default=0, ge=0, le=3)
    prior_best_destruction_on_defender: float = Field(default=0.0, ge=0.0, le=100.0)


class WarAttackPredictionResponse(BaseModel):
    mode: Literal["pre_attack", "in_attack_live"]
    status: Literal["PREDICTED", "INSUFFICIENT_DATA", "NOT_IMPLEMENTED"]
    provenance_tag: str
    three_star_probability: float | None = None
    three_star_probability_pct: float | None = None
    uncertainty_band: str
    confidence_note: str
    model_version: str | None = None
    dataset_rows: int = 0
    distinct_wars: int = 0
    attacker_historical_stats: dict[str, Any] | None = None
    feature_values_used: dict[str, Any] = Field(default_factory=dict)
    top_feature_importances: list[dict[str, Any]] = Field(default_factory=list)
    forbidden_post_attack_excluded: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class WarPredictorStatusRead(BaseModel):
    coc_api_configured: bool
    coc_api_base_url: str
    dataset_rows: int
    distinct_wars: int
    three_star_rate: float | None = None
    min_rows_required: int
    min_wars_required: int
    mode_1_ready: bool
    mode_2_status: Literal["NOT_IMPLEMENTED"] = "NOT_IMPLEMENTED"
    mode_2_note: str
    latest_model: WarPredictorModelRead | None = None
    recent_snapshots_count: int = 0
