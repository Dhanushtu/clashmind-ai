"""Deterministic War Intelligence reporting endpoint."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.intelligence import WarIntelligenceReport
from app.workflows.war_allocation_workflow import (
    get_module_architecture_status,
    run_intelligence_assessment,
)

router = APIRouter(prefix="/intelligence", tags=["War Intelligence"])


@router.get(
    "/report",
    response_model=WarIntelligenceReport,
    summary="Generate deterministic War Intelligence report from verified inputs",
)
def get_intelligence_report(
    war_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
) -> WarIntelligenceReport:
    """Run the deterministic Module 1 Intelligence Processor against current DB state."""
    return run_intelligence_assessment(db, war_id=war_id)


@router.get(
    "/modules",
    summary="Report implementation status across Modules 1, 2, and 3",
)
def get_module_status() -> list[dict[str, object]]:
    """Expose honest module implementation status and future interface contracts."""
    return [
        {
            "module_id": m.module_id,
            "name": m.name,
            "implemented": m.implemented,
            "status_note": m.status_note,
        }
        for m in get_module_architecture_status()
    ]
