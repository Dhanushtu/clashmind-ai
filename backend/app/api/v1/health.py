"""Health check endpoint verifying application readiness and SQLite connectivity."""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import check_database_connectivity, get_db
from app.models.war import War
from app.schemas.common import HealthResponse

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Verify API and SQLite database health",
)
def get_health(response: Response, db: Session = Depends(get_db)) -> HealthResponse:
    """Return live backend health status and verify SQLite connectivity."""
    settings = get_settings()
    db_ok = False
    schema_version: str | None = None
    active_war_id: int | None = None
    dialect = db.bind.dialect.name if db.bind is not None else "unknown"

    try:
        db_ok = check_database_connectivity(db)
        schema_version = db.execute(
            text("SELECT version FROM schema_migrations ORDER BY version DESC LIMIT 1")
        ).scalar()
        active_war_id = db.execute(select(War.id).order_by(War.id.desc())).scalars().first()
    except SQLAlchemyError:
        db_ok = False
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return HealthResponse(
        status="healthy" if db_ok else "degraded",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        database_connected=db_ok,
        database_dialect=dialect,
        schema_version=schema_version,
        active_war_id=active_war_id,
    )
