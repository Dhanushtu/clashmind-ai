"""Pydantic schemas for War context management."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class WarCreate(BaseModel):
    """Request schema for creating a new Clan War context."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(..., min_length=2, max_length=120, examples=["CWL Day 1 vs Titan Forge"])
    clan_name: str = Field(default="Allied Clan", min_length=1, max_length=120)
    opponent_name: str = Field(default="Enemy Clan", min_length=1, max_length=120)
    team_size: int = Field(default=15, ge=5, le=50)
    status: str = Field(default="active", min_length=2, max_length=32)
    is_synthetic_fixture: bool = Field(default=False)


class WarRead(BaseModel):
    """Response schema for a Clan War record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    clan_name: str
    opponent_name: str
    team_size: int
    status: str
    is_synthetic_fixture: bool
    created_at: datetime
    updated_at: datetime
