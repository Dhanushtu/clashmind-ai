"""Verified Player-Target Compatibility Assessment endpoints."""

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.assessment import (
    CompatibilityAssessmentCreate,
    CompatibilityAssessmentRead,
)
from app.services import roster_service

router = APIRouter(prefix="/assessments", tags=["Compatibility Assessments"])


@router.get(
    "",
    response_model=list[CompatibilityAssessmentRead],
    summary="List compatibility assessments",
)
def get_assessments(
    war_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
) -> list[CompatibilityAssessmentRead]:
    """Retrieve all verified compatibility assessments for the active or specified war."""
    records = roster_service.list_assessments(db, war_id=war_id)
    return [CompatibilityAssessmentRead.model_validate(a) for a in records]


@router.post(
    "",
    response_model=CompatibilityAssessmentRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create or update a verified compatibility assessment",
)
def upsert_assessment(
    payload: CompatibilityAssessmentCreate,
    response: Response,
    db: Session = Depends(get_db),
) -> CompatibilityAssessmentRead:
    """Persist a verified compatibility assessment (upserts by player_id + enemy_target_id)."""
    record, created = roster_service.upsert_assessment(db, payload)
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return CompatibilityAssessmentRead.model_validate(record)


@router.delete(
    "/{assessment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a compatibility assessment",
)
def delete_assessment(assessment_id: int, db: Session = Depends(get_db)) -> None:
    """Delete a compatibility assessment by ID."""
    roster_service.delete_assessment(db, assessment_id)
