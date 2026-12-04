"""Tests for health endpoint and SQLite database initialization/connectivity."""

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session


def test_health_endpoint_reports_sqlite_connected(api_client: TestClient) -> None:
    resp = api_client.get("/api/v1/health")
    assert resp.status_code == 200
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"
    assert resp.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    body = resp.json()
    assert body["status"] == "healthy"
    assert body["database_connected"] is True
    assert body["database_dialect"] == "sqlite"
    assert body["schema_version"] == "2026_12_05_006_external_integrations_war_predictor"


def test_sqlite_foreign_keys_and_migration_table(isolated_db_session: Session) -> None:
    fk_enabled = isolated_db_session.execute(text("PRAGMA foreign_keys")).scalar()
    assert fk_enabled == 1

    migrations = isolated_db_session.execute(
        text("SELECT version FROM schema_migrations")
    ).scalars().all()
    assert "2026_12_04_001_sprint01_war_intelligence" in migrations
