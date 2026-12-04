"""End-to-end API integration tests verifying persistence, optimizer runs, and history."""

from fastapi.testclient import TestClient


def test_full_war_workflow_api_and_history_persistence(api_client: TestClient) -> None:
    # 1. Load clearly-labelled synthetic 5v5 fixture into SQLite via API
    fixture_resp = api_client.post("/api/v1/wars/synthetic-fixture")
    assert fixture_resp.status_code == 201
    war = fixture_resp.json()
    assert war["is_synthetic_fixture"] is True
    war_id = war["id"]

    # 2. Verify intelligence report flags missing pairs honestly
    intel_resp = api_client.get(f"/api/v1/intelligence/report?war_id={war_id}")
    assert intel_resp.status_code == 200
    intel = intel_resp.json()
    assert intel["processor_mode"] == "deterministic"
    assert intel["total_players"] == 5
    assert intel["available_targets"] == 4
    assert intel["unavailable_targets"] == 1
    assert intel["assessment_coverage_pct"] < 100.0
    assert len(intel["missing_assessments"]) > 0

    # 3. Execute actual OR-Tools optimizer endpoint
    opt_resp = api_client.post("/api/v1/optimizer/run", json={"war_id": war_id})
    assert opt_resp.status_code == 200
    opt = opt_resp.json()
    assert opt["solver_status"] == "OPTIMAL"
    assert opt["is_optimal"] is True
    assert opt["total_utility"] == 429.0
    assert opt["assignment_count"] == 5
    assert opt["baseline_comparison"]["greedy_total_utility"] == 347.0
    assert opt["baseline_comparison"]["outperformed_baseline"] is True
    assert opt["baseline_comparison"]["utility_delta"] == 82.0

    # Verify explainability fields are populated from real optimization data
    first_assignment = opt["assignments"][0]
    assert "explanation" in first_assignment
    assert "why_eligible" in first_assignment["explanation"]
    assert "why_selected" in first_assignment["explanation"]
    assert len(first_assignment["explanation"]["applied_constraints"]) >= 3
    assert "NOT an attack success probability" in first_assignment["explanation"]["utility_disclaimer"]

    # 4. Verify optimization history persisted in SQLite
    hist_resp = api_client.get(f"/api/v1/optimizer/history?war_id={war_id}")
    assert hist_resp.status_code == 200
    history = hist_resp.json()
    assert len(history) == 1
    assert history[0]["id"] == opt["run_id"]
    assert history[0]["total_utility"] == 429.0
    assert history[0]["greedy_total_utility"] == 347.0
    assert history[0]["outperformed_baseline"] is True

    # 5. Verify detail endpoint
    detail_resp = api_client.get(f"/api/v1/optimizer/history/{opt['run_id']}")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["solver_status"] == "OPTIMAL"

    # 6. Verify deleting a player preserves historical optimization runs cleanly
    players_list = api_client.get(f"/api/v1/players?war_id={war_id}").json()
    del_resp = api_client.delete(f"/api/v1/players/{players_list[0]['id']}")
    assert del_resp.status_code == 204

    hist_after_delete = api_client.get(f"/api/v1/optimizer/history?war_id={war_id}")
    assert hist_after_delete.status_code == 200
    assert len(hist_after_delete.json()) == 1
    assert hist_after_delete.json()[0]["total_utility"] == 429.0

