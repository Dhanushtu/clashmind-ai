"""Comprehensive unit, integration, cross-module, and persistence tests for Module 3."""

from __future__ import annotations

from collections.abc import Generator
from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session, sessionmaker

from app.core.exceptions import LLMProviderError
from app.database.init_db import init_database
from app.database.session import build_engine, get_db
from app.main import create_app
from app.schemas.village_progression import ALL_MEMORY_CATEGORIES


def _sample_png_bytes() -> bytes:
    img = Image.new("RGB", (320, 200), (42, 68, 52))
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_module3_status_and_metadata(api_client: TestClient) -> None:
    meta = api_client.get("/api/v1/village-progression/metadata")
    assert meta.status_code == 200
    body = meta.json()
    assert body["implemented"] is True
    assert set(body["memory_categories"]) == set(ALL_MEMORY_CATEGORIES)
    assert len(body["memory_categories"]) == 9

    modules_resp = api_client.get("/api/v1/intelligence/modules")
    assert modules_resp.status_code == 200
    mod3 = next(m for m in modules_resp.json() if m["module_id"] == "module_3")
    assert mod3["implemented"] is True


def test_village_profile_validation_and_persistence(api_client: TestClient) -> None:
    # Invalid town hall (>19)
    bad_th = api_client.post(
        "/api/v1/village-progression/profiles",
        json={"player_name": "ChiefBad", "town_hall": 22, "builders_total": 5},
    )
    assert bad_th.status_code == 422

    # Duplicate active builder slot assignment
    bad_dup_builder = api_client.post(
        "/api/v1/village-progression/profiles",
        json={
            "player_name": "ChiefDup",
            "town_hall": 13,
            "builders_total": 5,
            "builder_assignments": [
                {"builder_slot": 1, "task_name": "X-Bow", "remaining_hours": 12},
                {"builder_slot": 1, "task_name": "Inferno", "remaining_hours": 24},
            ],
        },
    )
    assert bad_dup_builder.status_code == 422

    # Valid creation with partial inventory checks completeness honestly
    created = api_client.post(
        "/api/v1/village-progression/profiles",
        json={
            "player_name": "ChiefAria",
            "profile_label": "Main TH13",
            "town_hall": 13,
            "builders_total": 5,
            "builder_assignments": [
                {"builder_slot": 1, "task_name": "Scattershot", "category": "defense", "remaining_hours": 18.0}
            ],
            "lab_level": 11,
            "gold": 4_500_000,
            "elixir": 6_000_000,
            "dark_elixir": 90_000,
            "gems": 850,
            "hero_levels": {"Barbarian King": 68, "Archer Queen": 72, "Grand Warden": 45},
            "troop_levels": {"Balloon": 9, "Lava Hound": 6, "Dragon": 8},
            "magic_items": {"Book of Fighting": 1, "Hammer of Heroes": 0},
            "preferred_army": "Queen Charge LaLo",
            "progression_goal": "war_ready",
        },
    )
    assert created.status_code == 201
    prof = created.json()
    assert prof["player_name"] == "ChiefAria"
    assert prof["completeness"]["available_builders_count"] == 4
    assert prof["completeness"]["busy_builders_count"] == 1
    assert prof["completeness"]["missing_fields"] == []

    # Partial update & GET persistence
    patched = api_client.patch(
        f"/api/v1/village-progression/profiles/{prof['id']}",
        json={"gems": 920, "preferred_army": "Hydra"},
    )
    assert patched.status_code == 200
    assert patched.json()["gems"] == 920
    assert patched.json()["preferred_army"] == "Hydra"

    fetched = api_client.get(f"/api/v1/village-progression/profiles/{prof['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["preferred_army"] == "Hydra"

    # 404 check
    assert api_client.get("/api/v1/village-progression/profiles/999999").status_code == 404


def test_resource_snapshots_and_builder_non_overlap_scheduling(api_client: TestClient) -> None:
    prof = api_client.post(
        "/api/v1/village-progression/profiles",
        json={
            "player_name": "ChiefScheduler",
            "town_hall": 12,
            "builders_total": 2,
            "builder_assignments": [
                {"builder_slot": 1, "task_name": "Clan Castle", "category": "army", "remaining_hours": 10.0}
            ],
            "lab_level": 10,
            "gold": 2_000_000,
            "elixir": 1_500_000,
            "dark_elixir": 40_000,
            "hero_levels": {"Archer Queen": 60},
            "troop_levels": {"Electro Dragon": 3, "Balloon": 8},
            "magic_items": {"Book of Fighting": 1, "Book of Heroes": 0, "Hammer of Building": 0},
            "preferred_army": "Electro Dragon",
            "progression_goal": "war_ready",
        },
    ).json()
    pid = prof["id"]

    # Record a fresh resource snapshot and confirm profile balance updates
    snap = api_client.post(
        "/api/v1/village-progression/resources",
        json={"profile_id": pid, "gold": 2_500_000, "elixir": 1_000_000, "dark_elixir": 45_000},
    )
    assert snap.status_code == 201

    # Add active upgrade item on slot 2 -> ok
    u_active = api_client.post(
        "/api/v1/village-progression/upgrades",
        json={
            "profile_id": pid,
            "name": "Army Camp #1",
            "category": "army",
            "from_level": 9,
            "to_level": 10,
            "duration_hours": 48,
            "resource_type": "elixir",
            "resource_cost": 4_000_000,
            "priority": "high",
            "status": "in_progress",
            "builder_slot": 2,
        },
    )
    assert u_active.status_code == 201

    # Double-booking slot 2 simultaneously as in_progress -> 409 Conflict
    u_conflict = api_client.post(
        "/api/v1/village-progression/upgrades",
        json={
            "profile_id": pid,
            "name": "Barracks",
            "category": "army",
            "status": "in_progress",
            "builder_slot": 2,
        },
    )
    assert u_conflict.status_code == 409

    # Add queued upgrades (1 lab matching preferred army, 2 gold defenses, 1 unknown duration)
    for item in [
        {
            "profile_id": pid,
            "name": "Electro Dragon",
            "category": "lab",
            "from_level": 3,
            "to_level": 4,
            "duration_hours": 120,
            "resource_type": "elixir",
            "resource_cost": 6_000_000,
            "priority": "critical",
        },
        {
            "profile_id": pid,
            "name": "Eagle Artillery",
            "category": "defense",
            "from_level": 2,
            "to_level": 3,
            "duration_hours": 96,
            "resource_type": "gold",
            "resource_cost": 9_000_000,
            "priority": "high",
        },
        {
            "profile_id": pid,
            "name": "Air Defense",
            "category": "defense",
            "from_level": 9,
            "to_level": 10,
            "resource_type": "gold",
            "resource_cost": 4_200_000,
            "priority": "medium",
        },
    ]:
        r = api_client.post("/api/v1/village-progression/upgrades", json=item)
        assert r.status_code == 201

    plan_resp = api_client.post(
        "/api/v1/village-progression/economy/plan",
        json={"profile_id": pid},
    )
    assert plan_resp.status_code == 201
    plan = plan_resp.json()

    # Non-overlapping builder interval verification
    for slot in plan["builder_schedule"]:
        prev_end = float(slot["current_remaining_hours"] or 0.0)
        for upg in slot["assigned_upgrades"]:
            assert upg["start_hour"] >= prev_end - 1e-6
            prev_end = upg["start_hour"] + float(upg["duration_hours"] or 24.0)

    # Resource calculations strictly reflect entered Gold/Elixir vs queued costs
    res = plan["resource_analysis"]
    assert res["gold_available"] == 2_500_000
    assert res["queued_gold_cost"] == 13_200_000
    assert res["gold_shortfall"] == 10_700_000
    assert res["elixir_available"] == 1_000_000
    assert res["queued_elixir_cost"] == 6_000_000
    assert res["elixir_shortfall"] == 5_000_000

    # Strict Magic Item ownership check: ONLY owned (>0) items recommended
    magic_names = [m["item_name"] for m in plan["magic_item_recommendations"]]
    assert magic_names == ["Book of Fighting"]
    assert plan["magic_item_recommendations"][0]["verdict"] == "USE_NOW"

    # Air Defense omitted duration -> plan & 7-day blueprint properly flagged provisional
    assert plan["is_provisional"] is True
    assert len(plan["seven_day_blueprint"]) == 7

    # Complete an upgrade item and verify update
    done = api_client.patch(
        f"/api/v1/village-progression/upgrades/{u_active.json()['id']}",
        json={"status": "completed"},
    )
    assert done.status_code == 200
    assert done.json()["status"] == "completed"
    assert done.json()["builder_slot"] is None


def test_economy_missing_data_never_fabricates_stats(api_client: TestClient) -> None:
    prof = api_client.post(
        "/api/v1/village-progression/profiles",
        json={"player_name": "ChiefSparse", "town_hall": 10, "builders_total": 4},
    ).json()
    assert prof["gold"] is None
    assert "gold" in prof["completeness"]["missing_fields"]
    assert prof["completeness"]["is_complete_for_planning"] is False

    plan = api_client.post(
        "/api/v1/village-progression/economy/plan",
        json={"profile_id": prof["id"]},
    ).json()
    assert plan["is_provisional"] is True
    assert plan["resource_analysis"]["gold_available"] is None
    assert plan["resource_analysis"]["gold_shortfall"] is None
    assert plan["magic_item_recommendations"] == []


def test_memory_agent_categories_correction_secret_guard_and_sync(api_client: TestClient) -> None:
    prof = api_client.post(
        "/api/v1/village-progression/profiles",
        json={
            "player_name": "ChiefMemory",
            "town_hall": 14,
            "builders_total": 5,
            "preferred_army": "Super Bowler Smash",
        },
    ).json()
    pid = prof["id"]

    # Reject secret / API key / password payloads
    secret_payload = api_client.post(
        "/api/v1/village-progression/memories",
        json={
            "profile_id": pid,
            "category": "USER_PREFERENCES",
            "title": "Secret Leak Attempt",
            "content": {"gemini_api_key": "AIzaSyFakeSecretValue123456789012345"},
        },
    )
    assert secret_payload.status_code == 422

    secret_token_text = api_client.post(
        "/api/v1/village-progression/memories",
        json={
            "profile_id": pid,
            "category": "AGENT_DECISIONS",
            "title": "Token test",
            "content": {"note": "token sk-abcdefghijklmnopqrstuvwxyz"},
        },
    )
    assert secret_token_text.status_code == 422

    # Enforce outcome vs proposal separation
    bad_outcome_status = api_client.post(
        "/api/v1/village-progression/memories",
        json={
            "profile_id": pid,
            "category": "USER_CONFIRMED_OUTCOMES",
            "title": "Claimed Outcome",
            "verification_status": "AI_RECOMMENDATION",
            "content": {"stars": 3},
        },
    )
    assert bad_outcome_status.status_code == 422

    # Create records across all 9 required categories
    for idx, cat in enumerate(ALL_MEMORY_CATEGORIES):
        verif = (
            "OBSERVED_OUTCOME"
            if cat == "USER_CONFIRMED_OUTCOMES"
            else ("AI_RECOMMENDATION" if cat in ("ATTACK_STRATEGIES", "AGENT_DECISIONS") else "USER_CONFIRMED_FACT")
        )
        r = api_client.post(
            "/api/v1/village-progression/memories",
            json={
                "profile_id": pid,
                "category": cat,
                "title": f"Record {idx + 1} for {cat}",
                "verification_status": verif,
                "content": {"stars": 3} if cat == "USER_CONFIRMED_OUTCOMES" else {"detail": f"entry {cat}"},
            },
        )
        assert r.status_code == 201
        assert r.json()["memory_uid"].startswith("MEM-")

    # User correction + deletion
    listed = api_client.get("/api/v1/village-progression/memories", params={"profile_id": pid}).json()
    target_mem = listed[0]
    corrected = api_client.patch(
        f"/api/v1/village-progression/memories/{target_mem['id']}",
        json={"title": "Corrected Archive Note", "correction_note": "Verified against clan log."},
    )
    assert corrected.status_code == 200
    assert corrected.json()["user_corrected"] is True
    assert corrected.json()["correction_note"] == "Verified against clan log."

    deleted = api_client.delete(f"/api/v1/village-progression/memories/{listed[-1]['id']}")
    assert deleted.status_code == 204

    patterns = api_client.get(
        "/api/v1/village-progression/memories/patterns",
        params={"profile_id": pid},
    ).json()
    assert patterns["verified_outcome_count"] == 1
    assert "Super Bowler Smash" in patterns["inferred_preferred_armies"]


def test_cross_module_chief_reviewer_detects_hero_war_and_lab_conflicts_and_persists(
    api_client: TestClient,
) -> None:
    # 1. Create Module 1 War, Player (with remaining attacks), Target, Assessment & Run
    war = api_client.post(
        "/api/v1/wars",
        json={"name": "Module3 Cross Audit War", "clan_name": "Alpha", "opponent_name": "Omega", "team_size": 15},
    ).json()
    war_id = war["id"]

    player = api_client.post(
        "/api/v1/players",
        json={"war_id": war_id, "name": "ChiefKael", "town_hall": 13, "hero_strength": 85, "remaining_attacks": 2},
    ).json()
    target = api_client.post(
        "/api/v1/targets",
        json={"war_id": war_id, "map_position": 1, "name": "Enemy#1", "town_hall": 13, "is_available": True, "attack_capacity": 1},
    ).json()
    api_client.post(
        "/api/v1/assessments",
        json={"war_id": war_id, "player_id": player["id"], "enemy_target_id": target["id"], "utility_score": 8.5, "is_eligible": True},
    )

    # 2. Create Module 2 Visual Session, Upload Screenshot, Confirm TH & Archer Queen Army, Run Tactician + Red Team
    session_resp = api_client.post(
        "/api/v1/visual-lab/sessions",
        json={"war_id": war_id, "enemy_target_id": target["id"], "title": "Enemy #1 Scout", "input_mode": "screenshot"},
    )
    assert session_resp.status_code == 201
    session = session_resp.json()
    sid = session["id"]
    up_resp = api_client.post(
        f"/api/v1/visual-lab/sessions/{sid}/images",
        files={"file": ("base.png", _sample_png_bytes(), "image/png")},
    )
    assert up_resp.status_code == 201
    det_resp = api_client.post(
        f"/api/v1/visual-lab/sessions/{sid}/detections",
        json={
            "building_class": "town_hall",
            "label": "Town Hall 13",
            "bbox_x": 0.45,
            "bbox_y": 0.45,
            "bbox_w": 0.1,
            "bbox_h": 0.1,
            "observation_status": "CONFIRMED",
        },
    )
    assert det_resp.status_code == 201
    assert (
        api_client.post(f"/api/v1/visual-lab/sessions/{sid}/confirm-detections").status_code
        == 200
    )
    army_resp = api_client.post(
        f"/api/v1/visual-lab/sessions/{sid}/army",
        json={
            "troop_capacity_limit": 300,
            "spell_capacity_limit": 11,
            "player_town_hall": 13,
            "target_town_hall": 13,
            "attack_objective": "3_star_push",
            "troops": [{"name": "Balloon", "quantity": 28}, {"name": "Lava Hound", "quantity": 2}],
            "spells": [{"name": "Rage Spell", "quantity": 3}],
            "heroes": [{"name": "Archer Queen", "level": 75, "available": True}],
        },
    )
    assert army_resp.status_code == 200
    assert api_client.get(f"/api/v1/visual-lab/sessions/{sid}/threat-map").status_code == 200
    strat_resp = api_client.post(
        f"/api/v1/visual-lab/sessions/{sid}/strategies/generate",
        json={"max_strategies": 1, "use_llm_enrichment": False},
    )
    assert strat_resp.status_code == 200

    # 3. Create Module 3 Village Profile linked to same War & Player, queuing Archer Queen & mismatched Lab upgrade
    prof = api_client.post(
        "/api/v1/village-progression/profiles",
        json={
            "player_name": "ChiefKael",
            "war_id": war_id,
            "player_id": player["id"],
            "town_hall": 13,
            "builders_total": 5,
            "lab_level": 11,
            "gold": 5_000_000,
            "elixir": 5_000_000,
            "dark_elixir": 200_000,
            "hero_levels": {"Archer Queen": 74, "Barbarian King": 70},
            "troop_levels": {"Balloon": 9, "Goblin": 7},
            "magic_items": {"Book of Heroes": 1},
            "preferred_army": "Queen Charge LaLo",
            "progression_goal": "war_ready",
        },
    ).json()
    pid = prof["id"]

    u_aq = api_client.post(
        "/api/v1/village-progression/upgrades",
        json={
            "profile_id": pid,
            "name": "Archer Queen",
            "category": "hero",
            "from_level": 74,
            "to_level": 75,
            "duration_hours": 144,
            "resource_type": "dark_elixir",
            "resource_cost": 180_000,
            "priority": "critical",
            "status": "queued",
        },
    )
    assert u_aq.status_code == 201
    u_valk = api_client.post(
        "/api/v1/village-progression/upgrades",
        json={
            "profile_id": pid,
            "name": "Valkyrie",
            "category": "lab",
            "from_level": 7,
            "to_level": 8,
            "duration_hours": 96,
            "resource_type": "dark_elixir",
            "resource_cost": 90_000,
            "priority": "low",
            "status": "queued",
        },
    )
    assert u_valk.status_code == 201

    # 4. Run full orchestrated pipeline
    orch = api_client.post(
        "/api/v1/village-progression/orchestrate",
        json={"profile_id": pid, "war_id": war_id, "visual_session_id": sid},
    )
    assert orch.status_code == 201
    run = orch.json()
    assert run["pipeline_stages"] == [
        "VILLAGE_PROFILE",
        "MEMORY_AGENT",
        "ECONOMY_AGENT",
        "RESOURCE_AND_PROGRESSION_VALIDATION",
        "CHIEF_REVIEWER",
        "VILLAGE_PROGRESSION_BLUEPRINT",
    ]
    assert len(run["agent_outputs"]) == 5
    for rec in run["agent_outputs"]:
        assert {"agent_id", "task", "input_references", "findings", "evidence", "recommendations", "confidence", "warnings", "execution_status"}.issubset(
            rec.keys()
        )

    # 5. Inspect Chief Reviewer report & hydrated workspace
    workspace = api_client.get(f"/api/v1/village-progression/profiles/{pid}/workspace").json()
    report = workspace["latest_chief_report"]
    assert report is not None
    assert report["overall_verdict"] == "CONFLICTS_DETECTED"
    conflict_ids = [c["conflict_id"] for c in report["conflicts_detected"]]
    assert any(cid.startswith("hero_war_conflict_") for cid in conflict_ids)
    assert "lab_army_mismatch" in conflict_ids
    assert len(report["decisions_requiring_approval"]) >= 1
    assert any("Hero" in claim or "outcomes" in claim or "AI recommendations" in claim for claim in report["unsupported_claims"])

    # Synced Module 2 strategy must appear as AI_RECOMMENDATION, NOT confirmed outcome
    strat_memories = [m for m in workspace["memory_records"] if m["category"] == "ATTACK_STRATEGIES"]
    assert len(strat_memories) >= 1
    assert all(m["verification_status"] == "AI_RECOMMENDATION" for m in strat_memories)


def test_economy_and_chief_gemini_test_double_and_error_fallback(
    api_client: TestClient,
    monkeypatch,
) -> None:
    """Mocked AI enrichment test (deterministic fallback when provider raises LLMProviderError)."""
    from app.agents.gemini_provider import GeminiStructuredProvider

    prof = api_client.post(
        "/api/v1/village-progression/profiles",
        json={"player_name": "ChiefMock", "town_hall": 11, "builders_total": 5, "gold": 1_000_000, "elixir": 1_000_000},
    ).json()

    monkeypatch.setattr(GeminiStructuredProvider, "is_configured", lambda self: True)

    def _raise_gemini(self, **kwargs):
        raise LLMProviderError("Simulated Gemini outage in test double")

    monkeypatch.setattr(GeminiStructuredProvider, "generate_structured", _raise_gemini)

    plan_resp = api_client.post(
        "/api/v1/village-progression/economy/plan",
        json={"profile_id": prof["id"], "use_llm_enrichment": True},
    )
    assert plan_resp.status_code == 201
    plan = plan_resp.json()
    assert plan["planning_mode"] == "deterministic_economy_engine"
    assert any("Gemini enrichment fallback" in w for w in plan["warnings"])


def test_module3_sqlite_restart_persistence_and_standalone_chief_review(tmp_path: Path) -> None:
    """Verify Module 3 village data, upgrade plans, memories, and Chief reviews persist across app restart."""
    db_path = tmp_path / "module3_restart.db"
    db_url = f"sqlite:///{db_path}"

    engine1 = build_engine(db_url)
    init_database(engine1)
    sf1 = sessionmaker(bind=engine1, autoflush=False, autocommit=False, expire_on_commit=False)
    app1 = create_app()

    def get_db_1() -> Generator[Session, None, None]:
        db = sf1()
        try:
            yield db
        finally:
            db.close()

    app1.dependency_overrides[get_db] = get_db_1
    with TestClient(app1) as client1:
        prof = client1.post(
            "/api/v1/village-progression/profiles",
            json={
                "player_name": "ChiefRestart",
                "town_hall": 12,
                "builders_total": 5,
                "lab_level": 10,
                "gold": 3_000_000,
                "elixir": 4_000_000,
                "dark_elixir": 80_000,
                "magic_items": {"Book of Building": 1},
                "preferred_army": "Hybrid",
            },
        ).json()
        pid = prof["id"]
        client1.post(
            "/api/v1/village-progression/upgrades",
            json={
                "profile_id": pid,
                "name": "Inferno Tower",
                "category": "defense",
                "duration_hours": 144,
                "resource_type": "gold",
                "resource_cost": 5_000_000,
                "priority": "high",
            },
        )
        client1.post(
            "/api/v1/village-progression/memories",
            json={
                "profile_id": pid,
                "category": "USER_CONFIRMED_OUTCOMES",
                "title": "Hybrid 3-Star #4",
                "verification_status": "OBSERVED_OUTCOME",
                "content": {"stars": 3, "destruction_pct": 100},
            },
        )
        orch = client1.post("/api/v1/village-progression/orchestrate", json={"profile_id": pid})
        assert orch.status_code == 201
        chief_standalone = client1.post(
            "/api/v1/village-progression/chief-review",
            json={"profile_id": pid},
        )
        assert chief_standalone.status_code == 201

    app1.dependency_overrides.clear()
    engine1.dispose()

    engine2 = build_engine(db_url)
    init_database(engine2)
    sf2 = sessionmaker(bind=engine2, autoflush=False, autocommit=False, expire_on_commit=False)
    app2 = create_app()

    def get_db_2() -> Generator[Session, None, None]:
        db = sf2()
        try:
            yield db
        finally:
            db.close()

    app2.dependency_overrides[get_db] = get_db_2
    with TestClient(app2) as client2:
        ws = client2.get(f"/api/v1/village-progression/profiles/{pid}/workspace")
        assert ws.status_code == 200
        body = ws.json()
        assert body["profile"]["player_name"] == "ChiefRestart"
        assert len(body["upgrade_items"]) == 1
        assert body["latest_plan"] is not None
        assert body["latest_chief_report"] is not None
        assert body["latest_orchestration"] is not None
        assert any(m["title"] == "Hybrid 3-Star #4" for m in body["memory_records"])

    app2.dependency_overrides.clear()
    engine2.dispose()
