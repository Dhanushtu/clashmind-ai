"""SQLAlchemy engine, SQLite pragmas, and FastAPI session dependency."""

from collections.abc import Generator
from typing import Any

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Declarative base for all ClashMind AI ORM models."""


def _configure_sqlite_connection(dbapi_connection: Any, is_memory: bool) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    if not is_memory:
        cursor.execute("PRAGMA journal_mode=WAL")
    cursor.close()


def build_engine(database_url: str | None = None) -> Engine:
    """Create a SQLAlchemy Engine with appropriate SQLite settings."""
    url = database_url or get_settings().database_url
    is_sqlite = url.startswith("sqlite")
    is_memory = ":memory:" in url or "mode=memory" in url

    kwargs: dict[str, Any] = {"future": True}
    if is_sqlite:
        kwargs["connect_args"] = {"check_same_thread": False}
        if is_memory:
            kwargs["poolclass"] = StaticPool

    eng = create_engine(url, **kwargs)
    if is_sqlite:
        @event.listens_for(eng, "connect")
        def _on_connect(dbapi_conn: Any, _connection_record: Any) -> None:
            _configure_sqlite_connection(dbapi_conn, is_memory=is_memory)
    return eng


engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """Yield a transactional SQLAlchemy session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_connectivity(db: Session) -> bool:
    """Verify live database connectivity using a trivial SELECT 1."""
    result = db.execute(text("SELECT 1")).scalar()
    return result == 1
