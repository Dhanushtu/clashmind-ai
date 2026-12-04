"""Tests for Vercel Services deployment configuration and serverless runtime defaults."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.services import war_service


def test_vercel_services_config_is_valid_and_ordered() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    vercel_path = repo_root / "vercel.json"
    assert vercel_path.exists()

    config = json.loads(vercel_path.read_text(encoding="utf-8"))

    # Top-level build/runtime keys are invalid in Vercel Services mode.
    forbidden_top_level = {
        "functions",
        "installCommand",
        "buildCommand",
        "devCommand",
        "ignoreCommand",
        "outputDirectory",
        "framework",
    }
    assert forbidden_top_level.isdisjoint(config.keys())

    services = config["services"]
    assert services["backend"]["root"] == "backend"
    assert services["backend"]["framework"] == "fastapi"
    assert services["backend"]["entrypoint"] == "app.main:app"
    assert (repo_root / services["backend"]["root"] / "app" / "main.py").exists()

    assert services["frontend"]["root"] == "frontend"
    assert services["frontend"]["framework"] == "vite"
    assert (repo_root / services["frontend"]["root"] / "package.json").exists()

    rewrites = config["rewrites"]
    assert len(rewrites) >= 2
    assert rewrites[0] == {"source": "/api/(.*)", "destination": {"service": "backend"}}
    assert rewrites[-1] == {"source": "/(.*)", "destination": {"service": "frontend"}}

    headers = config.get("headers", [])
    assert headers and headers[0]["source"] == "/(.*)"
    header_map = {h["key"]: h["value"] for h in headers[0]["headers"]}
    assert header_map["X-Content-Type-Options"] == "nosniff"
    assert header_map["X-Frame-Options"] == "DENY"
    assert header_map["Referrer-Policy"] == "strict-origin-when-cross-origin"


def test_settings_vercel_serverless_defaults_and_overrides(monkeypatch) -> None:
    for key in (
        "VERCEL",
        "VERCEL_ENV",
        "VERCEL_URL",
        "VERCEL_BRANCH_URL",
        "VERCEL_PROJECT_PRODUCTION_URL",
        "DATABASE_URL",
        "VISUAL_MEDIA_DIR",
    ):
        monkeypatch.delenv(key, raising=False)

    local_settings = Settings(_env_file=None)
    assert local_settings.database_url == "sqlite:///./clashmind.db"
    assert local_settings.visual_media_dir == "data/visual_media"

    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("VERCEL_URL", "clashmind-preview.vercel.app")
    monkeypatch.setenv("VERCEL_PROJECT_PRODUCTION_URL", "clashmind.vercel.app")

    vercel_settings = Settings(_env_file=None)
    assert vercel_settings.database_url == "sqlite:////tmp/clashmind.db"
    assert vercel_settings.visual_media_dir == "/tmp/clashmind_visual_media"
    assert "https://clashmind-preview.vercel.app" in vercel_settings.cors_origin_list
    assert "https://clashmind.vercel.app" in vercel_settings.cors_origin_list

    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@host/db")
    monkeypatch.setenv("VISUAL_MEDIA_DIR", "/custom/media")
    override_settings = Settings(_env_file=None)
    assert override_settings.database_url == "postgresql://user:pass@host/db"
    assert override_settings.visual_media_dir == "/custom/media"


def test_bundled_synthetic_fixture_matches_shared_and_loads_without_shared_dir(
    api_client: TestClient,
    monkeypatch,
    tmp_path: Path,
) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    shared_fixture = repo_root / "shared" / "examples" / "synthetic-war-scenario.json"
    bundled_fixture = repo_root / "backend" / "app" / "data" / "synthetic-war-scenario.json"

    assert bundled_fixture.exists()
    assert json.loads(bundled_fixture.read_text(encoding="utf-8")) == json.loads(
        shared_fixture.read_text(encoding="utf-8")
    )

    # Simulate isolated backend root deployment where ../shared is absent.
    monkeypatch.setattr(war_service, "SYNTHETIC_FIXTURE_PATH", tmp_path / "missing.json")
    resp = api_client.post("/api/v1/wars/synthetic-fixture")
    assert resp.status_code == 201
    assert resp.json()["is_synthetic_fixture"] is True
