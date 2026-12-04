"""Rigorous mathematical tests for OR-Tools CP-SAT War Allocation Optimizer and Greedy Baseline."""

import itertools
import math

import pytest

from app.core.exceptions import DomainValidationError, OptimizationEngineError
from app.optimization.contracts import (
    OptimizerAssessmentInput,
    OptimizerInput,
    OptimizerPlayerInput,
    OptimizerTargetInput,
)
from app.optimization.cp_sat_optimizer import WarAllocationOptimizer
from app.optimization.greedy_baseline import build_baseline_comparison, run_greedy_baseline
from tests.fixtures.synthetic_war_fixtures import build_synthetic_optimizer_advantage_input


def test_optimizer_beats_greedy_and_matches_exact_bruteforce() -> None:
    opt_input = build_synthetic_optimizer_advantage_input()
    optimizer = WarAllocationOptimizer()

    result = optimizer.solve(opt_input)
    greedy = run_greedy_baseline(opt_input)
    comparison = build_baseline_comparison(result, greedy)

    assert result.solver_status == "OPTIMAL"
    assert result.is_optimal is True
    assert result.total_utility == 165.0
    assert len(result.assignments) == 2
    pair_set = {(a.player_id, a.target_id) for a in result.assignments}
    assert pair_set == {(1, 20), (2, 10)}

    assert greedy.total_utility == 90.0
    assert comparison.outperformed_baseline is True
    assert comparison.utility_delta == 75.0


def test_optimizer_verified_against_exhaustive_search_on_small_scenario() -> None:
    """Independently verify CP-SAT against brute-force enumeration on a 3x3 decimal matrix."""
    players = [
        OptimizerPlayerInput(1, "SYNTH_P1", 17, remaining_attacks=2),
        OptimizerPlayerInput(2, "SYNTH_P2", 16, remaining_attacks=1),
        OptimizerPlayerInput(3, "SYNTH_P3", 15, remaining_attacks=1),
    ]
    targets = [
        OptimizerTargetInput(101, 1, "SYNTH_T1", 17, is_available=True, attack_capacity=1),
        OptimizerTargetInput(102, 2, "SYNTH_T2", 16, is_available=True, attack_capacity=2),
        OptimizerTargetInput(103, 3, "SYNTH_T3", 15, is_available=True, attack_capacity=1),
    ]
    assessments = [
        OptimizerAssessmentInput(1, 101, 91.25, True),
        OptimizerAssessmentInput(1, 102, 84.50, True),
        OptimizerAssessmentInput(1, 103, 72.00, True),
        OptimizerAssessmentInput(2, 101, 88.75, True),
        OptimizerAssessmentInput(2, 102, 60.00, False),  # ineligible
        OptimizerAssessmentInput(2, 103, 75.25, True),
        OptimizerAssessmentInput(3, 102, 81.00, True),
        OptimizerAssessmentInput(3, 103, 79.50, True),
    ]

    # Brute-force enumerate all subsets of eligible edges respecting capacities
    eligible = [a for a in assessments if a.is_eligible]
    best_bruteforce = 0.0
    for r in range(len(eligible) + 1):
        for subset in itertools.combinations(eligible, r):
            p_counts = {p.player_id: 0 for p in players}
            t_counts = {t.target_id: 0 for t in targets}
            valid = True
            for edge in subset:
                p_counts[edge.player_id] += 1
                t_counts[edge.target_id] += 1
            for p in players:
                if p_counts[p.player_id] > p.remaining_attacks:
                    valid = False
            for t in targets:
                if t_counts[t.target_id] > t.attack_capacity:
                    valid = False
            if valid:
                best_bruteforce = max(best_bruteforce, round(sum(e.utility_score for e in subset), 4))

    result = WarAllocationOptimizer().solve(
        OptimizerInput(players=players, targets=targets, assessments=assessments)
    )
    assert result.solver_status == "OPTIMAL"
    assert result.total_utility == best_bruteforce
    # Verify no duplicate (player_id, target_id) assignments even with capacity=2 on T2!
    pairs = [(a.player_id, a.target_id) for a in result.assignments]
    assert len(pairs) == len(set(pairs))


def test_player_and_target_capacities_and_no_duplicates() -> None:
    """Player with 2 attacks hitting target with capacity=2 can hit it at most ONCE."""
    players = [OptimizerPlayerInput(1, "SYNTH_Solo", 17, remaining_attacks=2)]
    targets = [OptimizerTargetInput(10, 1, "SYNTH_CleanupBase", 17, is_available=True, attack_capacity=2)]
    assessments = [OptimizerAssessmentInput(1, 10, 95.0, True)]

    result = WarAllocationOptimizer().solve(
        OptimizerInput(players=players, targets=targets, assessments=assessments)
    )
    assert result.solver_status == "OPTIMAL"
    assert len(result.assignments) == 1
    assert result.total_utility == 95.0
    assert len(result.unassigned_players) == 1
    assert result.unassigned_players[0].unused_attacks == 1
    assert len(result.unassigned_targets) == 1
    assert result.unassigned_targets[0].uncovered_slots == 1


def test_unavailable_and_ineligible_forbidden() -> None:
    players = [OptimizerPlayerInput(1, "SYNTH_P1", 17, remaining_attacks=2)]
    targets = [
        OptimizerTargetInput(10, 1, "SYNTH_Closed", 17, is_available=False, attack_capacity=1),
        OptimizerTargetInput(11, 2, "SYNTH_Open", 17, is_available=True, attack_capacity=1),
    ]
    assessments = [
        OptimizerAssessmentInput(1, 10, 99.0, True),   # target unavailable
        OptimizerAssessmentInput(1, 11, 98.0, False),  # explicitly ineligible
    ]
    result = WarAllocationOptimizer().solve(
        OptimizerInput(players=players, targets=targets, assessments=assessments)
    )
    assert result.solver_status == "NO_ELIGIBLE_ASSIGNMENTS"
    assert result.is_optimal is False
    assert result.assignments == []


def test_insufficient_attacks_and_more_targets_than_players() -> None:
    players = [OptimizerPlayerInput(1, "SYNTH_One", 17, remaining_attacks=1)]
    targets = [
        OptimizerTargetInput(10, 1, "SYNTH_T1", 17, True, 1),
        OptimizerTargetInput(11, 2, "SYNTH_T2", 17, True, 1),
    ]
    assessments = [
        OptimizerAssessmentInput(1, 10, 80.0, True),
        OptimizerAssessmentInput(1, 11, 90.0, True),
    ]
    result = WarAllocationOptimizer().solve(
        OptimizerInput(players=players, targets=targets, assessments=assessments)
    )
    assert result.solver_status == "OPTIMAL"
    assert len(result.assignments) == 1
    assert result.assignments[0].target_id == 11
    assert len(result.unassigned_targets) == 1
    assert result.unassigned_targets[0].target_id == 10


def test_infeasible_allocation_detected_by_ortools() -> None:
    """With require_full_target_coverage=True, Hall bottleneck proves INFEASIBLE."""
    players = [
        OptimizerPlayerInput(1, "SYNTH_P1", 17, remaining_attacks=1),
        OptimizerPlayerInput(2, "SYNTH_P2", 17, remaining_attacks=1),
    ]
    targets = [
        OptimizerTargetInput(10, 1, "SYNTH_T1", 17, True, 1),
        OptimizerTargetInput(11, 2, "SYNTH_T2", 17, True, 1),
    ]
    # Both players are ONLY eligible for Target 1; Target 2 has zero eligible attackers.
    assessments = [
        OptimizerAssessmentInput(1, 10, 90.0, True),
        OptimizerAssessmentInput(2, 10, 85.0, True),
    ]
    result = WarAllocationOptimizer().solve(
        OptimizerInput(
            players=players,
            targets=targets,
            assessments=assessments,
            require_full_target_coverage=True,
        )
    )
    assert result.solver_status == "INFEASIBLE"
    assert result.is_optimal is False
    assert result.assignments == []
    assert "INFEASIBLE" in result.status_detail


def test_invalid_utility_scores_raise_validation_error() -> None:
    players = [OptimizerPlayerInput(1, "SYNTH_P1", 17, remaining_attacks=1)]
    targets = [OptimizerTargetInput(10, 1, "SYNTH_T1", 17, True, 1)]

    for bad_score in (-1.0, 100.1, math.nan, math.inf):
        with pytest.raises(DomainValidationError):
            WarAllocationOptimizer().solve(
                OptimizerInput(
                    players=players,
                    targets=targets,
                    assessments=[OptimizerAssessmentInput(1, 10, bad_score, True)],
                )
            )


def test_solver_internal_error_raises_optimization_engine_error(monkeypatch: pytest.MonkeyPatch) -> None:
    from ortools.sat.python import cp_model

    def broken_solve(*_args, **_kwargs):
        raise RuntimeError("Simulated native solver failure")

    monkeypatch.setattr(cp_model.CpSolver, "solve", broken_solve)
    with pytest.raises(OptimizationEngineError):
        WarAllocationOptimizer().solve(build_synthetic_optimizer_advantage_input())


def test_more_players_than_targets_and_tied_baseline_honesty() -> None:
    """When OR-Tools ties greedy, outperformed_baseline must be False and verdict TIED."""
    players = [
        OptimizerPlayerInput(1, "SYNTH_Strong", 17, remaining_attacks=1),
        OptimizerPlayerInput(2, "SYNTH_Extra1", 16, remaining_attacks=1),
        OptimizerPlayerInput(3, "SYNTH_Extra2", 15, remaining_attacks=1),
    ]
    targets = [OptimizerTargetInput(10, 1, "SYNTH_SoleBase", 17, True, attack_capacity=1)]
    assessments = [
        OptimizerAssessmentInput(1, 10, 92.0, True),
        OptimizerAssessmentInput(2, 10, 75.0, True),
        OptimizerAssessmentInput(3, 10, 60.0, True),
    ]
    opt_input = OptimizerInput(players=players, targets=targets, assessments=assessments)
    result = WarAllocationOptimizer().solve(opt_input)
    greedy = run_greedy_baseline(opt_input)
    comparison = build_baseline_comparison(result, greedy)

    assert result.solver_status == "OPTIMAL"
    assert len(result.assignments) == 1
    assert len(result.unassigned_players) == 2
    assert comparison.outperformed_baseline is False
    assert comparison.utility_delta == 0.0
    assert (
        "Both algorithms found the same total utility for this dataset"
        in comparison.comparison_verdict
    )

