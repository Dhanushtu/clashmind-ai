"""Pydantic schemas for allied Clan War Player management."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.config import get_settings


class PlayerBase(BaseModel):
    """Shared validated attributes for a war player."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(..., min_length=1, max_length=80, examples=["Ares"])
    player_tag: str | None = Field(default=None, max_length=32, examples=["#2PP98VQ"])
    town_hall: int = Field(..., examples=[17])
    remaining_attacks: int = Field(default=2, examples=[2])
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("town_hall")
    @classmethod
    def validate_town_hall(cls, value: int) -> int:
        settings = get_settings()
        if not (settings.coc_min_town_hall <= value <= settings.coc_max_town_hall):
            raise ValueError(
                f"Town Hall level must be between {settings.coc_min_town_hall} "
                f"and {settings.coc_max_town_hall} (received {value})."
            )
        return value

    @field_validator("remaining_attacks")
    @classmethod
    def validate_remaining_attacks(cls, value: int) -> int:
        settings = get_settings()
        if not (0 <= value <= settings.coc_max_player_attacks):
            raise ValueError(
                f"Remaining attacks must be between 0 and {settings.coc_max_player_attacks} "
                f"(received {value})."
            )
        return value


class PlayerCreate(PlayerBase):
    """Request schema to add a player to a war roster."""

    war_id: int | None = Field(
        default=None,
        gt=0,
        description="Optional war ID; defaults to the active war if omitted.",
    )


class PlayerUpdate(BaseModel):
    """Partial update schema for a war player."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=80)
    player_tag: str | None = Field(default=None, max_length=32)
    town_hall: int | None = Field(default=None)
    remaining_attacks: int | None = Field(default=None)
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("town_hall")
    @classmethod
    def validate_town_hall(cls, value: int | None) -> int | None:
        if value is None:
            return None
        settings = get_settings()
        if not (settings.coc_min_town_hall <= value <= settings.coc_max_town_hall):
            raise ValueError(
                f"Town Hall level must be between {settings.coc_min_town_hall} "
                f"and {settings.coc_max_town_hall} (received {value})."
            )
        return value

    @field_validator("remaining_attacks")
    @classmethod
    def validate_remaining_attacks(cls, value: int | None) -> int | None:
        if value is None:
            return None
        settings = get_settings()
        if not (0 <= value <= settings.coc_max_player_attacks):
            raise ValueError(
                f"Remaining attacks must be between 0 and {settings.coc_max_player_attacks} "
                f"(received {value})."
            )
        return value


class PlayerRead(BaseModel):
    """Response schema for a persisted war player."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    war_id: int
    name: str
    player_tag: str | None
    town_hall: int
    remaining_attacks: int
    notes: str | None
    created_at: datetime
    updated_at: datetime
