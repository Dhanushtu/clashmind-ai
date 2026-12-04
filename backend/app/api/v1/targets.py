"""Enemy Target base management endpoints."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.target import EnemyTargetCreate, EnemyTargetRead, EnemyTargetUpdate
from app.services import roster_service

router = APIRouter(prefix="/targets", tags=["Enemy Targets"])


@router.get("", response_model=list[EnemyTargetRead], summary="List enemy targets")
def get_targets(
    war_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
) -> list[EnemyTargetRead]:
    """Retrieve enemy targets for the active or specified war."""
    targets = roster_service.list_targets(db, war_id=war_id)
    return [EnemyTargetRead.model_validate(t) for t in targets]


@router.post(
    "",
    response_model=EnemyTargetRead,
    status_code=status.HTTP_201_CREATED,
    summary="Add an enemy target",
)
def create_target(
    payload: EnemyTargetCreate, db: Session = Depends(get_db)
) -> EnemyTargetRead:
    """Create and persist a new enemy war base target."""
    target = roster_service.create_target(db, payload)
    return EnemyTargetRead.model_validate(target)


@router.patch(
    "/{target_id}",
    response_model=EnemyTargetRead,
    summary="Update an enemy target",
)
def update_target(
    target_id: int, payload: EnemyTargetUpdate, db: Session = Depends(get_db)
) -> EnemyTargetRead:
    """Update target availability, cleanup capacity, stars, or scout notes."""
    target = roster_service.update_target(db, target_id, payload)
    return EnemyTargetRead.model_validate(target)


@router.delete(
    "/{target_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an enemy target",
)
def delete_target(target_id: int, db: Session = Depends(get_db)) -> None:
    """Delete an enemy target from the war."""
    roster_service.delete_target(db, target_id)
