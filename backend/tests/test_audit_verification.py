"""Audit verification tests: restart persistence, multi-scenario exact optimality, and defect regressions."""

import itertools
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.database.init_db import init_database
from app.database.session import build_engine, get_db
from app.main import create_app
from app.optimization.contracts import (
    OptimizerAssessmentInput,
    OptimizerInput,
    OptimizerPlayerInput,
    OptimizerTargetInput,
)
from app.optimization.cp_sat_optimizer import WarAllocationOptimizer


def _solve_by_bruteforce(opt_input: OptimizerInput) -> float:
    """Independent exhaustive subset verifier for small war matrices."""
    active_ids = {p.player_id for p in opt_input.players if p.remaining_attacks > 0}
    avail_ids = {
        t.target_id for t in opt_input.targets if t.is_available and t.attack_capacity > 0
    }
    eligible = [
        a
        for a in opt_input.assessments
        if a.is_eligible and a.player_id in active_ids and a.target_id in avail_ids
    ]
    best = 0.0
    for r in range(len(eligible) + 1):
        for subset in itertools.combinations(eligible, r):
            p_used = {p.player_id: 0 for p in opt_input.players}
            t_used = {t.target_id: 0 for t in opt_input.targets}
            for edge in subset:
                p_used[edge.player_id] += 1
                t_used[edge.target_id] += 1
            if any(p_used[p.player_id] > p.remaining_attacks for p in opt_input.players):
                continue
            if any(t_used[t.target_id] > t.attack_capacity for t in opt_input.targets):
                continue
            best = max(best, round(sum(e.utility_score for e in subset), 4))
    return best


@pytest.mark.parametrize(
    "scenario_name,players,targets,assessments",
    [
        (
            "asymmetric_cleanup_vs_fresh",
            [
                OptimizerPlayerInput(1, "SYNTH_A", 17, 2),
                OptimizerPlayerInput(2, "SYNTH_B", 16, 1),
                OptimizerPlayerInput(3, "SYNTH_C", 15, 1),
            ],
            [
                OptimizerTargetInput(10, 1, "SYNTH_T1", 17, True, 1),
                OptimizerTargetInput(11, 2, "SYNTH_T2", 16, True, 2),
                OptimizerTargetInput(12, 3, "SYNTH_T3", 15, False, 1),
            ],
            [
                OptimizerAssessmentInput(1, 10, 88.25, True),
                OptimizerAssessmentInput(1, 11, 79.5, True),
                OptimizerAssessmentInput(1, 12, 99.9, True),  # closed target
                OptimizerAssessmentInput(2, 10, 91.0, True),
                OptimizerAssessmentInput(2, 11, 72.5, True),
                OptimizerAssessmentInput(3, 11, 84.75, True),
            ],
        ),
        (
            "greedy_trap_3x3",
            [
                OptimizerPlayerInput(1, "SYNTH_A", 17, 1),
                OptimizerPlayerInput(2, "SYNTH_B", 16, 1),
                OptimizerPlayerInput(3, "SYNTH_C", 15, 1),
            ],
            [
                OptimizerTargetInput(10, 1, "SYNTH_T1", 17, True, 1),
                OptimizerTargetInput(11, 2, "SYNTH_T2", 16, True, 1),
                OptimizerTargetInput(12, 3, "SYNTH_T3", 15, True, 1),
            ],
            [
                OptimizerAssessmentInput(1, 10, 95.0, True),
                OptimizerAssessmentInput(1, 11, 93.0, True),
                OptimizerAssessmentInput(2, 10, 90.0, True),
                OptimizerAssessmentInput(2, 12, 60.0, False),  # ineligible
                OptimizerAssessmentInput(3, 11, 40.0, True),
                OptimizerAssessmentInput(3, 12, 85.0, True),
            ],
        ),
        (
            "two_attack_double_dip_avoidance",
            [
                OptimizerPlayerInput(1, "SYNTH_A", 17, 2),
                OptimizerPlayerInput(2, "SYNTH_B", 16, 2),
            ],
            [
                OptimizerTargetInput(10, 1, "SYNTH_T1", 17, True, 2),
                OptimizerTargetInput(11, 2, "SYNTH_T2", 16, True, 1),
            ],
            [
                OptimizerAssessmentInput(1, 10, 86.4, True),
                OptimizerAssessmentInput(1, 11, 91.8, True),
                OptimizerAssessmentInput(2, 10, 82.1, True),
                OptimizerAssessmentInput(2, 11, 89.2, True),
            ],
        ),
    ],
)
def test_multiple_small_scenarios_match_exhaustive_optimum(
    scenario_name: str,
    players: list[OptimizerPlayerInput],
    targets: list[OptimizerTargetInput],
    assessments: list[OptimizerAssessmentInput],
) -> None:
    opt_input = OptimizerInput(players=players, targets=targets, assessments=assessments)
    expected_best = _solve_by_bruteforce(opt_input)
    result = WarAllocationOptimizer().solve(opt_input)

    assert result.solver_status == "OPTIMAL", f"Failed optimality in {scenario_name}"
    assert result.is_optimal is True
    assert result.total_utility == pytest.approx(expected_best, abs=1e-4)

    # Verify constraints independently
    pairs = [(a.player_id, a.target_id) for a in result.assignments]
    assert len(pairs) == len(set(pairs))
    for p in players:
        used = sum(1 for a in result.assignments if a.player_id == p.player_id)
        assert used <= p.remaining_attacks
    for t in targets:
        used = sum(1 for a in result.assignments if a.target_id == t.target_id)
        if not t.is_available:
            assert used == 0
        else:
            assert used <= t.attack_capacity


def test_sqlite_data_and_optimization_history_survive_app_restart(tmp_path: Path) -> None:
    """Verify full SQLite persistence across two separate app/engine lifecycles."""
    db_path = tmp_path / "restart_persistence.db"
    db_url = f"sqlite:///{db_path}"

    # Lifecycle 1: create records, update player, run optimizer, then shut down completely.
    engine1 = build_engine(db_url)
    init_database(engine1)
    session_factory_1 = sessionmaker(bind=engine1, autoflush=False, autocommit=False, expire_on_commit=False)
    app1 = create_app()

    def get_db_1() -> Generator[Session, None, None]:
        db = session_factory_1()
        try:
            yield db
        finally:
            db.close()

    app1.dependency_overrides[get_db] = get_db_1

    with TestClient(app1) as client1:
        fix = client1.post("/api/v1/wars/synthetic-fixture")
        assert fix.status_code == 201
        war_id = fix.json()["id"]

        # Update a player to verify update persistence too
        players = client1.get(f"/api/v1/players?war_id={war_id}").json()
        reserve = next(p for p in players if p["name"] == "SYNTH_ReserveScout")
        upd = client1.patch(f"/api/v1/players/{reserve['id']}", json={"remaining_attacks": 2})
        assert upd.status_code == 200

        run_resp = client1.post("/api/v1/optimizer/run", json={"war_id": war_id})
        assert run_resp.status_code == 200
        run_data = run_resp.json()
        run_id = run_data["run_id"]
        assert run_data["solver_status"] == "OPTIMAL"
        # Regression verification for Defect 1: Target #5 is unavailable, so OR-Tools unassigned available targets == 0
        assert run_data["baseline_comparison"]["optimizer_unassigned_targets"] == 0
        assert run_data["baseline_comparison"]["greedy_unassigned_targets"] == 1

    app1.dependency_overrides.clear()
    engine1.dispose()

    # Lifecycle 2: fresh engine and fresh FastAPI app reading the same SQLite file.
    engine2 = build_engine(db_url)
    init_database(engine2)
    session_factory_2 = sessionmaker(bind=engine2, autoflush=False, autocommit=False, expire_on_commit=False)
    app2 = create_app()

    def get_db_2() -> Generator[Session, None, None]:
        db = session_factory_2()
        try:
            yield db
        finally:
            db.close()

    app2.dependency_overrides[get_db] = get_db_2

    with TestClient(app2) as client2:
        health = client2.get("/api/v1/health")
        assert health.status_code == 200
        assert health.json()["database_connected"] is True

        players_after = client2.get(f"/api/v1/players?war_id={war_id}").json()
        reserve_after = next(p for p in players_after if p["name"] == "SYNTH_ReserveScout")
        assert reserve_after["remaining_attacks"] == 2

        hist = client2.get(f"/api/v1/optimizer/history?war_id={war_id}").json()
        assert len(hist) == 1
        assert hist[0]["id"] == run_id
        assert hist[0]["total_utility"] == 429.0
        assert hist[0]["unassigned_target_count"] == 0
        assert hist[0]["greedy_unassigned_target_count"] == 1

    app2.dependency_overrides.clear()
    engine2.dispose()


def test_missing_assessments_never_fabricated_by_intelligence_or_optimizer(api_client: TestClient) -> None:
    """Players & targets without assessments yield 0% coverage and NO_ELIGIBLE_ASSIGNMENTS."""
    p = api_client.post("/api/v1/players", json={"name": "SYNTH_NoScore", "town_hall": 17, "remaining_attacks": 2})
    t = api_client.post("/api/v1/targets", json={"map_position": 1, "name": "SYNTH_Unassessed", "town_hall": 14})
    assert p.status_code == 201 and t.status_code == 201

    intel = api_client.get("/api/v1/intelligence/report").json()
    assert intel["assessment_coverage_pct"] == 0.0
    assert intel["assessed_active_pairs"] == 0
    assert len(intel["missing_assessments"]) == 1

    opt = api_client.post("/api/v1/optimizer/run", json={}).json()
    assert opt["solver_status"] == "NO_ELIGIBLE_ASSIGNMENTS"
    assert opt["is_optimal"] is False
    assert opt["assignments"] == []
    assert opt["total_utility"] == 0.0
