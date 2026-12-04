"""MIT Game-Data & Audited External Reference Endpoints (`/api/v1/game-data`)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.core.exceptions import NotFoundError
from app.domain.coc_game_data import get_game_data_registry
from app.domain.external_strategy_references import get_external_strategy_reference_audits

router = APIRouter(prefix="/game-data", tags=["MIT CoC Game Data & References"])


class ValidateArmyRequest(BaseModel):
    town_hall: int | None = Field(default=None, ge=1, le=19)
    troops: list[dict[str, Any]] = Field(default_factory=list)
    spells: list[dict[str, Any]] = Field(default_factory=list)
    sieges: list[dict[str, Any]] = Field(default_factory=list)


@router.get("/metadata")
def get_game_data_metadata() -> dict[str, Any]:
    """Return MIT clash-of-clans-data version, source attribution, and entity counts."""
    return get_game_data_registry().get_metadata()


@router.get("/town-hall/{town_hall}/limits")
def get_town_hall_limits(town_hall: int) -> dict[str, Any]:
    """Return official army camp housing and spell caps for a given Town Hall (or honest unsupported note)."""
    return get_game_data_registry().get_town_hall_limits(town_hall)


@router.post("/validate-army")
def validate_army_against_game_data(payload: ValidateArmyRequest) -> dict[str, Any]:
    """Validate troops, spells, sieges, and Town Hall unlock requirements against MIT game data."""
    return get_game_data_registry().validate_army_composition(
        troops=payload.troops,
        spells=payload.spells,
        sieges=payload.sieges,
        town_hall=payload.town_hall,
    )


@router.get("/lookup/{name}")
def lookup_game_entity(
    name: str,
    group: str | None = Query(default=None),
) -> dict[str, Any]:
    """Look up a structured troop, spell, hero, equipment, pet, defense, or magic item entry."""
    registry = get_game_data_registry()
    item = registry.lookup(name, group=group)
    if item is None:
        item = registry.lookup_magic_item(name)
    if item is None:
        raise NotFoundError("CoCGameEntity", name)
    return item


@router.get("/upgrade-spec/{name}")
def lookup_upgrade_spec(
    name: str,
    to_level: int | None = Query(default=None, ge=1, le=120),
) -> dict[str, Any]:
    """Look up verified upgrade cost, resource type, duration hours, and TH requirement."""
    spec = get_game_data_registry().get_upgrade_spec(name, to_level=to_level)
    if spec is None:
        raise NotFoundError("CoCUpgradeSpec", name)
    return spec


@router.get("/strategy-references")
def list_external_strategy_reference_audits() -> dict[str, Any]:
    """Return factual provenance/licensing audit records for external strategy repos (e.g. th18-war-hub)."""
    audits = get_external_strategy_reference_audits()
    return {
        "count": len(audits),
        "audits": audits,
    }
