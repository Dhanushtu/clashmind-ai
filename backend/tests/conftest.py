"""Pytest fixtures using isolated temporary SQLite databases and clearly labelled synthetic data."""

from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.database.init_db import init_database
from app.database.session import build_engine, get_db
from app.main import create_app


@pytest.fixture()
def isolated_db_session(tmp_path: Path) -> Generator[Session, None, None]:
    """Provide an isolated SQLite database session per test function."""
    db_path = tmp_path / "test_clashmind.db"
    test_engine = build_engine(f"sqlite:///{db_path}")
    init_database(test_engine)
    testing_session_local = sessionmaker(
        bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    session = testing_session_local()
    try:
        yield session
    finally:
        session.close()
        test_engine.dispose()


@pytest.fixture()
def api_client(tmp_path: Path) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient wired to a fresh isolated SQLite file."""
    db_path = tmp_path / "api_test_clashmind.db"
    test_engine = build_engine(f"sqlite:///{db_path}")
    init_database(test_engine)
    testing_session_local = sessionmaker(
        bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False
    )

    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        db = testing_session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
    test_engine.dispose()
