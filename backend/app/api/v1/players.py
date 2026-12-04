"""Allied Clan War Player management endpoints."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.player import PlayerCreate, PlayerRead, PlayerUpdate
from app.services import roster_service

router = APIRouter(prefix="/players", tags=["Players"])


@router.get("", response_model=list[PlayerRead], summary="List war players")
def get_players(
    war_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
) -> list[PlayerRead]:
    """Retrieve players for the active or specified war."""
    players = roster_service.list_players(db, war_id=war_id)
    return [PlayerRead.model_validate(p) for p in players]


@router.post(
    "",
    response_model=PlayerRead,
    status_code=status.HTTP_201_CREATED,
    summary="Add a war player",
)
def create_player(payload: PlayerCreate, db: Session = Depends(get_db)) -> PlayerRead:
    """Create and persist a new allied war player."""
    player = roster_service.create_player(db, payload)
    return PlayerRead.model_validate(player)


@router.patch(
    "/{player_id}",
    response_model=PlayerRead,
    summary="Update a war player",
)
def update_player(
    player_id: int, payload: PlayerUpdate, db: Session = Depends(get_db)
) -> PlayerRead:
    """Update player Town Hall, remaining attacks, or notes."""
    player = roster_service.update_player(db, player_id, payload)
    return PlayerRead.model_validate(player)


@router.delete(
    "/{player_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a war player",
)
def delete_player(player_id: int, db: Session = Depends(get_db)) -> None:
    """Delete a player from the war roster."""
    roster_service.delete_player(db, player_id)
