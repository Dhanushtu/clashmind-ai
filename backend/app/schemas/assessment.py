"""Pydantic schemas for Player-Target Compatibility Assessments."""

import math
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CompatibilityAssessmentCreate(BaseModel):
    """Request schema to create or update a verified player-target compatibility assessment."""

    model_config = ConfigDict(str_strip_whitespace=True)

    war_id: int | None = Field(default=None, gt=0)
    player_id: int = Field(..., gt=0)
    enemy_target_id: int = Field(..., gt=0)
    utility_score: float = Field(
        ...,
        description="Verified assignment utility score in [0, 100]. NOT a guaranteed probability.",
    )
    is_eligible: bool = Field(default=True)
    eligibility_reason: str | None = Field(default=None, max_length=255)
    confidence_label: str | None = Field(default="manual_verified", max_length=64)
    verified_by: str | None = Field(default=None, max_length=80)
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("utility_score")
    @classmethod
    def validate_utility_score(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("utility_score must be a finite number.")
        if not (0.0 <= value <= 100.0):
            raise ValueError(f"utility_score must be between 0.0 and 100.0 (received {value}).")
        return round(float(value), 4)


class CompatibilityAssessmentRead(BaseModel):
    """Response schema for a persisted compatibility assessment."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    war_id: int
    player_id: int
    enemy_target_id: int
    utility_score: float
    is_eligible: bool
    eligibility_reason: str | None
    confidence_label: str | None
    verified_by: str | None
    notes: str | None
    created_at: datetime
    updated_at: datetime
