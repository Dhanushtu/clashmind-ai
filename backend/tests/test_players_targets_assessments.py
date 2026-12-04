"""Tests for Player, EnemyTarget, and CompatibilityAssessment CRUD & validation."""

from fastapi.testclient import TestClient


def test_player_creation_validation_and_crud(api_client: TestClient) -> None:
    # Valid creation
    resp = api_client.post(
        "/api/v1/players",
        json={
            "name": "SYNTH_Ares",
            "player_tag": "#SYNTH1",
            "town_hall": 17,
            "remaining_attacks": 2,
            "notes": "Synthetic test fixture player",
        },
    )
    assert resp.status_code == 201
    created = resp.json()
    assert created["name"] == "SYNTH_Ares"
    assert created["town_hall"] == 17
    assert created["remaining_attacks"] == 2

    # Duplicate player name in same war rejected
    dup = api_client.post(
        "/api/v1/players",
        json={"name": "SYNTH_Ares", "town_hall": 16, "remaining_attacks": 1},
    )
    assert dup.status_code == 409

    # Invalid Town Hall rejected
    bad_th = api_client.post(
        "/api/v1/players",
        json={"name": "SYNTH_InvalidTH", "town_hall": 99, "remaining_attacks": 2},
    )
    assert bad_th.status_code == 422

    # Invalid remaining attacks rejected
    bad_atk = api_client.post(
        "/api/v1/players",
        json={"name": "SYNTH_BadAtk", "town_hall": 15, "remaining_attacks": 5},
    )
    assert bad_atk.status_code == 422

    # Update remaining attacks
    patch_resp = api_client.patch(
        f"/api/v1/players/{created['id']}",
        json={"remaining_attacks": 1},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["remaining_attacks"] == 1

    # List confirms persistence
    list_resp = api_client.get("/api/v1/players")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1


def test_target_creation_and_assessment_validation(api_client: TestClient) -> None:
    p_resp = api_client.post(
        "/api/v1/players",
        json={"name": "SYNTH_P1", "town_hall": 16, "remaining_attacks": 2},
    )
    t_resp = api_client.post(
        "/api/v1/targets",
        json={
            "map_position": 1,
            "name": "SYNTH_Enemy1",
            "town_hall": 16,
            "is_available": True,
            "attack_capacity": 1,
        },
    )
    assert p_resp.status_code == 201
    assert t_resp.status_code == 201
    player_id = p_resp.json()["id"]
    target_id = t_resp.json()["id"]

    # Duplicate map_position rejected
    dup_t = api_client.post(
        "/api/v1/targets",
        json={"map_position": 1, "name": "SYNTH_Dup", "town_hall": 16},
    )
    assert dup_t.status_code == 409

    # Invalid utility scores rejected
    for invalid_score in (-5.0, 105.0):
        bad_a = api_client.post(
            "/api/v1/assessments",
            json={
                "player_id": player_id,
                "enemy_target_id": target_id,
                "utility_score": invalid_score,
                "is_eligible": True,
            },
        )
        assert bad_a.status_code == 422

    # Valid assessment created (201) then upserted (200)
    a1 = api_client.post(
        "/api/v1/assessments",
        json={
            "player_id": player_id,
            "enemy_target_id": target_id,
            "utility_score": 88.5,
            "is_eligible": True,
            "eligibility_reason": "SYNTHETIC_TEST_FIXTURE: Verified matchup",
        },
    )
    assert a1.status_code == 201
    assert a1.json()["utility_score"] == 88.5

    a2 = api_client.post(
        "/api/v1/assessments",
        json={
            "player_id": player_id,
            "enemy_target_id": target_id,
            "utility_score": 91.0,
            "is_eligible": True,
            "eligibility_reason": "SYNTHETIC_TEST_FIXTURE: Updated matchup",
        },
    )
    assert a2.status_code == 200
    assert a2.json()["utility_score"] == 91.0
