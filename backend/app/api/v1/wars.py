"""Clan War context and synthetic fixture management endpoints."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.war import WarCreate, WarRead
from app.services import war_service

router = APIRouter(prefix="/wars", tags=["Wars"])


@router.get("", response_model=list[WarRead], summary="List Clan War contexts")
def list_wars(db: Session = Depends(get_db)) -> list[WarRead]:
    """Return all wars; initializes a clean default war if none exists yet."""
    wars = war_service.list_wars(db)
    if not wars:
        wars = [war_service.get_or_create_default_war(db)]
    return [WarRead.model_validate(w) for w in wars]


@router.post(
    "",
    response_model=WarRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new Clan War context",
)
def create_war(payload: WarCreate, db: Session = Depends(get_db)) -> WarRead:
    """Create a fresh Clan War context."""
    war = war_service.create_war(db, payload)
    return WarRead.model_validate(war)


@router.post(
    "/synthetic-fixture",
    response_model=WarRead,
    status_code=status.HTTP_201_CREATED,
    summary="Load clearly labelled synthetic 5v5 test fixture war",
)
def load_synthetic_fixture(
    war_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
) -> WarRead:
    """Load synthetic test fixture data into SQLite for verification and demonstration."""
    war = war_service.load_synthetic_fixture_war(db, war_id=war_id)
    return WarRead.model_validate(war)


@router.delete(
    "/{war_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a Clan War context",
)
def delete_war(war_id: int, db: Session = Depends(get_db)) -> None:
    """Delete a war and all associated players, targets, assessments, and optimization runs."""
    war_service.delete_war(db, war_id)
