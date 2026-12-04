"""Pydantic schemas for Enemy Target management."""

import math
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.config import get_settings


class EnemyTargetBase(BaseModel):
    """Shared validated attributes for an enemy war base target."""

    model_config = ConfigDict(str_strip_whitespace=True)

    map_position: int = Field(..., ge=1, le=50, examples=[1])
    name: str = Field(..., min_length=1, max_length=100, examples=["Enemy #1 Citadel"])
    town_hall: int = Field(..., examples=[17])
    is_available: bool = Field(default=True)
    attack_capacity: int = Field(
        default=1,
        ge=0,
        le=10,
        description="Maximum attack slots allowed on this target (default 1; >1 enables cleanup capacity).",
    )
    stars_earned: int = Field(default=0, ge=0, le=3)
    destruction_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    base_notes: str | None = Field(default=None, max_length=1000)

    @field_validator("town_hall")
    @classmethod
    def validate_town_hall(cls, value: int) -> int:
        settings = get_settings()
        if not (settings.coc_min_town_hall <= value <= settings.coc_max_town_hall):
            raise ValueError(
                f"Enemy Town Hall level must be between {settings.coc_min_town_hall} "
                f"and {settings.coc_max_town_hall} (received {value})."
            )
        return value

    @field_validator("destruction_pct")
    @classmethod
    def validate_destruction_pct(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("destruction_pct must be a finite number between 0 and 100.")
        return round(float(value), 2)


class EnemyTargetCreate(EnemyTargetBase):
    """Request schema for adding an enemy target."""

    war_id: int | None = Field(default=None, gt=0)


class EnemyTargetUpdate(BaseModel):
    """Partial update schema for an enemy target."""

    model_config = ConfigDict(str_strip_whitespace=True)

    map_position: int | None = Field(default=None, ge=1, le=50)
    name: str | None = Field(default=None, min_length=1, max_length=100)
    town_hall: int | None = Field(default=None)
    is_available: bool | None = Field(default=None)
    attack_capacity: int | None = Field(default=None, ge=0, le=10)
    stars_earned: int | None = Field(default=None, ge=0, le=3)
    destruction_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    base_notes: str | None = Field(default=None, max_length=1000)

    @field_validator("town_hall")
    @classmethod
    def validate_town_hall(cls, value: int | None) -> int | None:
        if value is None:
            return None
        settings = get_settings()
        if not (settings.coc_min_town_hall <= value <= settings.coc_max_town_hall):
            raise ValueError(
                f"Enemy Town Hall level must be between {settings.coc_min_town_hall} "
                f"and {settings.coc_max_town_hall} (received {value})."
            )
        return value

    @field_validator("destruction_pct")
    @classmethod
    def validate_destruction_pct(cls, value: float | None) -> float | None:
        if value is None:
            return None
        if not math.isfinite(value):
            raise ValueError("destruction_pct must be a finite number between 0 and 100.")
        return round(float(value), 2)


class EnemyTargetRead(BaseModel):
    """Response schema for a persisted enemy target."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    war_id: int
    map_position: int
    name: str
    town_hall: int
    is_available: bool
    attack_capacity: int
    stars_earned: int
    destruction_pct: float
    base_notes: str | None
    created_at: datetime
    updated_at: datetime
