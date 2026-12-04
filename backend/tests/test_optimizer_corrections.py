"""Tests verifying adversarial benchmark, timing fairness, unassigned target counting, and API consistency."""

from fastapi.testclient import TestClient

from app.optimization.benchmark import (
    SYNTHETIC_BENCHMARK_CLASSIFICATION,
    build_synthetic_adversarial_benchmark_input,
    run_synthetic_adversarial_benchmark,
    verify_exhaustive_optimum,
)
from app.optimization.contracts import (
    OptimizerAssessmentInput,
    OptimizerInput,
    OptimizerPlayerInput,
    OptimizerTargetInput,
    count_unassigned_available_targets,
)
from app.optimization.cp_sat_optimizer import WarAllocationOptimizer
from app.optimization.greedy_baseline import build_baseline_comparison, run_greedy_baseline


def test_adversarial_2x2_benchmark_and_exhaustive_verification() -> None:
    """Verify 2x2 [[100, 90], [95, 10]] produces Greedy=110, OR-Tools=185, Exhaustive=185."""
    benchmark_input = build_synthetic_adversarial_benchmark_input()
    greedy = run_greedy_baseline(benchmark_input)
    ortools = WarAllocationOptimizer().solve(benchmark_input)
    exhaustive = verify_exhaustive_optimum(benchmark_input)

    assert greedy.total_utility == 110.0
    assert {(g.player_id, g.target_id) for g in greedy.assignments} == {(1, 1), (2, 2)}

    assert ortools.solver_status == "OPTIMAL"
    assert ortools.is_optimal is True
    assert ortools.total_utility == 185.0
    assert {(a.player_id, a.target_id) for a in ortools.assignments} == {(1, 2), (2, 1)}

    assert exhaustive == 185.0

    bench = run_synthetic_adversarial_benchmark(warmup_runs=2, repetitions=10)
    assert bench.dataset_classification == SYNTHETIC_BENCHMARK_CLASSIFICATION
    assert bench.isolated_from_war_history is True
    assert bench.player_count == 2
    assert bench.target_count == 2
    assert bench.eligible_assignment_count == 4
    assert bench.ortools_total_utility == 185.0
    assert bench.greedy_total_utility == 110.0
    assert bench.utility_difference == 75.0
    assert bench.optimality_proven is True
    assert bench.independently_verified_optimal is True
    assert bench.ortools_unassigned_available_targets == 0
    assert bench.greedy_unassigned_available_targets == 0
    assert "OR-Tools found a higher-utility feasible global allocation" in bench.honest_explanation

    # Timing statistics sanity checks (real high-res monotonic measurements)
    assert bench.warmup_runs == 2
    assert bench.repetitions == 10
    assert bench.ortools_timing.median_ms > 0.0
    assert bench.ortools_timing.average_ms > 0.0
    assert bench.ortools_model_init_timing.median_ms >= 0.0
    assert bench.ortools_solver_only_timing.median_ms > 0.0
    assert bench.greedy_timing.median_ms >= 0.0
    assert bench.greedy_timing.average_ms >= 0.0


def test_identical_input_passed_to_both_algorithms(monkeypatch) -> None:
    """Confirm benchmark passes identical OptimizerInput snapshots to OR-Tools and Greedy."""
    seen_ortools_inputs: list[OptimizerInput] = []
    seen_greedy_inputs: list[OptimizerInput] = []

    orig_solve = WarAllocationOptimizer.solve
    import app.optimization.benchmark as bench_mod

    orig_greedy = bench_mod.run_greedy_baseline

    def wrapped_solve(self, opt_input: OptimizerInput):
        seen_ortools_inputs.append(opt_input)
        return orig_solve(self, opt_input)

    def wrapped_greedy(opt_input: OptimizerInput):
        seen_greedy_inputs.append(opt_input)
        return orig_greedy(opt_input)

    monkeypatch.setattr(WarAllocationOptimizer, "solve", wrapped_solve)
    monkeypatch.setattr(bench_mod, "run_greedy_baseline", wrapped_greedy)

    run_synthetic_adversarial_benchmark(warmup_runs=1, repetitions=5)
    assert len(seen_ortools_inputs) == 6
    assert len(seen_greedy_inputs) == 6
    for opt_in, greedy_in in zip(seen_ortools_inputs, seen_greedy_inputs):
        assert opt_in == greedy_in


def test_shared_unassigned_available_target_counting_all_cases() -> None:
    """Test all 6 unassigned-target cases identically across shared counter, OR-Tools, and Greedy."""
    # Case 1: Available & unassigned -> 1
    assert count_unassigned_available_targets(
        [{"is_available": True, "attack_capacity": 1, "assigned_attacks": 0}]
    ) == 1
    # Case 2: Unavailable & unassigned -> 0 (excluded)
    assert count_unassigned_available_targets(
        [{"is_available": False, "attack_capacity": 1, "assigned_attacks": 0}]
    ) == 0
    # Case 3: Available & zero capacity -> 0 (excluded)
    assert count_unassigned_available_targets(
        [{"is_available": True, "attack_capacity": 0, "assigned_attacks": 0}]
    ) == 0
    # Case 4: Fully assigned -> 0 (excluded)
    assert count_unassigned_available_targets(
        [{"is_available": True, "attack_capacity": 1, "assigned_attacks": 1}]
    ) == 0

    # Case 5 & 6: Mixed target availability processed identically by OR-Tools and Greedy
    players = [
        OptimizerPlayerInput(1, "SYNTH_P1", 17, remaining_attacks=1),
        OptimizerPlayerInput(2, "SYNTH_P2", 16, remaining_attacks=1),
    ]
    targets = [
        OptimizerTargetInput(10, 1, "SYNTH_AvailAssigned", 17, is_available=True, attack_capacity=1),
        OptimizerTargetInput(11, 2, "SYNTH_CleanupPartial", 16, is_available=True, attack_capacity=2),
        OptimizerTargetInput(12, 3, "SYNTH_AvailUnassigned", 16, is_available=True, attack_capacity=1),
        OptimizerTargetInput(13, 4, "SYNTH_UnavailableClosed", 15, is_available=False, attack_capacity=1),
        OptimizerTargetInput(14, 5, "SYNTH_ZeroCapacity", 15, is_available=True, attack_capacity=0),
    ]
    assessments = [
        OptimizerAssessmentInput(1, 10, 95.0, True),  # Assigned to T10 (fully assigned)
        OptimizerAssessmentInput(2, 11, 88.0, True),  # Assigned to T11 (partial 1/2 cleanup)
        OptimizerAssessmentInput(1, 13, 99.0, True),  # Closed target -> forbidden
        OptimizerAssessmentInput(2, 14, 99.0, True),  # Zero cap -> forbidden
    ]
    opt_input = OptimizerInput(players=players, targets=targets, assessments=assessments)

    opt_res = WarAllocationOptimizer().solve(opt_input)
    greedy_res = run_greedy_baseline(opt_input)
    cmp_res = build_baseline_comparison(opt_res, greedy_res)

    # Only Target 12 is (is_available=True AND attack_capacity>0 AND assigned_attacks==0) => 1
    assert opt_res.unassigned_available_target_count == 1
    assert greedy_res.unassigned_target_count == 1
    assert cmp_res.optimizer_unassigned_targets == 1
    assert cmp_res.greedy_unassigned_targets == 1


def test_evaluation_api_consistency_and_synthetic_isolation(api_client: TestClient) -> None:
    """Verify /optimizer/evaluation matches history/run and benchmark stays isolated from SQLite."""
    # Create a real war where OR-Tools and Greedy tie on utility, plus mixed targets
    w = api_client.post("/api/v1/wars", json={"name": "Audit Tie War", "team_size": 5}).json()
    war_id = w["id"]

    p1 = api_client.post("/api/v1/players", json={"war_id": war_id, "name": "P1", "town_hall": 17, "remaining_attacks": 1}).json()
    t1 = api_client.post("/api/v1/targets", json={"war_id": war_id, "map_position": 1, "name": "Open1", "town_hall": 17, "is_available": True, "attack_capacity": 1}).json()
    t2 = api_client.post("/api/v1/targets", json={"war_id": war_id, "map_position": 2, "name": "Open2", "town_hall": 16, "is_available": True, "attack_capacity": 1}).json()
    api_client.post("/api/v1/targets", json={"war_id": war_id, "map_position": 3, "name": "Closed3", "town_hall": 15, "is_available": False, "attack_capacity": 1})
    api_client.post("/api/v1/targets", json={"war_id": war_id, "map_position": 4, "name": "ZeroCap4", "town_hall": 15, "is_available": True, "attack_capacity": 0})

    api_client.post("/api/v1/assessments", json={"war_id": war_id, "player_id": p1["id"], "enemy_target_id": t1["id"], "utility_score": 92.0, "is_eligible": True})
    api_client.post("/api/v1/assessments", json={"war_id": war_id, "player_id": p1["id"], "enemy_target_id": t2["id"], "utility_score": 80.0, "is_eligible": True})

    run_res = api_client.post("/api/v1/optimizer/run", json={"war_id": war_id}).json()
    assert run_res["unassigned_available_target_count"] == 1
    assert run_res["baseline_comparison"]["optimizer_unassigned_targets"] == 1
    assert run_res["baseline_comparison"]["greedy_unassigned_targets"] == 1

    eval_res = api_client.get(f"/api/v1/optimizer/evaluation?war_id={war_id}").json()
    assert eval_res["has_runs"] is True
    assert eval_res["ortools_total_utility"] == 92.0
    assert eval_res["greedy_total_utility"] == 92.0
    assert eval_res["utility_difference"] == 0.0
    assert eval_res["ortools_unassigned_available_targets"] == 1
    assert eval_res["greedy_unassigned_available_targets"] == 1
    assert (
        eval_res["honest_explanation"]
        == "Both algorithms found the same total utility for this dataset. "
        "This result does not establish an optimization advantage for either algorithm."
    )

    # Call synthetic benchmark endpoint and confirm real war history & wars list stay untouched
    hist_before = api_client.get(f"/api/v1/optimizer/history?war_id={war_id}").json()
    wars_before = api_client.get("/api/v1/wars").json()

    bench_res = api_client.get("/api/v1/optimizer/benchmark/synthetic?warmup_runs=2&repetitions=8")
    assert bench_res.status_code == 200
    bench = bench_res.json()
    assert bench["dataset_classification"] == SYNTHETIC_BENCHMARK_CLASSIFICATION
    assert bench["isolated_from_war_history"] is True
    assert bench["ortools_total_utility"] == 185.0
    assert bench["greedy_total_utility"] == 110.0
    assert bench["independently_verified_optimal"] is True

    hist_after = api_client.get(f"/api/v1/optimizer/history?war_id={war_id}").json()
    wars_after = api_client.get("/api/v1/wars").json()
    assert hist_after == hist_before
    assert wars_after == wars_before
