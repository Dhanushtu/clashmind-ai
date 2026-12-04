"""Synthetic adversarial benchmark & repeated monotonic timing evaluator.

Completely isolated from real SQLite war history. Demonstrates global CP-SAT
optimization advantage over max-utility-first greedy selection using a minimal
verifiable 2x2 adversarial matrix:
    Player 1: Target A = 100, Target B = 90
    Player 2: Target A = 95,  Target B = 10
"""

from dataclasses import dataclass
import itertools
import statistics

from app.optimization.contracts import (
    OptimizerAssessmentInput,
    OptimizerInput,
    OptimizerPlayerInput,
    OptimizerTargetInput,
    count_unassigned_available_targets,
)
from app.optimization.cp_sat_optimizer import WarAllocationOptimizer
from app.optimization.greedy_baseline import run_greedy_baseline

SYNTHETIC_BENCHMARK_CLASSIFICATION = "SYNTHETIC ADVERSARIAL BENCHMARK"


def build_synthetic_adversarial_benchmark_input() -> OptimizerInput:
    """Build the 2-player, 2-target adversarial matrix with verified synthetic inputs."""
    players = [
        OptimizerPlayerInput(
            player_id=1,
            name="SYNTH_Player_1",
            town_hall=17,
            remaining_attacks=1,
            notes="Synthetic adversarial benchmark fixture player 1",
        ),
        OptimizerPlayerInput(
            player_id=2,
            name="SYNTH_Player_2",
            town_hall=16,
            remaining_attacks=1,
            notes="Synthetic adversarial benchmark fixture player 2",
        ),
    ]
    targets = [
        OptimizerTargetInput(
            target_id=1,
            map_position=1,
            name="SYNTH_Target_A",
            town_hall=17,
            is_available=True,
            attack_capacity=1,
            base_notes="Synthetic adversarial benchmark target A",
        ),
        OptimizerTargetInput(
            target_id=2,
            map_position=2,
            name="SYNTH_Target_B",
            town_hall=16,
            is_available=True,
            attack_capacity=1,
            base_notes="Synthetic adversarial benchmark target B",
        ),
    ]
    assessments = [
        OptimizerAssessmentInput(
            player_id=1,
            target_id=1,
            utility_score=100.0,
            is_eligible=True,
            eligibility_reason="SYNTHETIC ADVERSARIAL BENCHMARK: verified fixture score",
            confidence_label="synthetic_benchmark",
            verified_by="SYNTHETIC_BENCHMARK_FIXTURE",
        ),
        OptimizerAssessmentInput(
            player_id=1,
            target_id=2,
            utility_score=90.0,
            is_eligible=True,
            eligibility_reason="SYNTHETIC ADVERSARIAL BENCHMARK: verified fixture score",
            confidence_label="synthetic_benchmark",
            verified_by="SYNTHETIC_BENCHMARK_FIXTURE",
        ),
        OptimizerAssessmentInput(
            player_id=2,
            target_id=1,
            utility_score=95.0,
            is_eligible=True,
            eligibility_reason="SYNTHETIC ADVERSARIAL BENCHMARK: verified fixture score",
            confidence_label="synthetic_benchmark",
            verified_by="SYNTHETIC_BENCHMARK_FIXTURE",
        ),
        OptimizerAssessmentInput(
            player_id=2,
            target_id=2,
            utility_score=10.0,
            is_eligible=True,
            eligibility_reason="SYNTHETIC ADVERSARIAL BENCHMARK: verified fixture score",
            confidence_label="synthetic_benchmark",
            verified_by="SYNTHETIC_BENCHMARK_FIXTURE",
        ),
    ]
    return OptimizerInput(players=players, targets=targets, assessments=assessments)


def verify_exhaustive_optimum(opt_input: OptimizerInput) -> float:
    """Independently compute the exact global optimum via exhaustive enumeration."""
    opt_input.validate()
    active_ids = {p.player_id for p in opt_input.players if p.remaining_attacks > 0}
    avail_ids = {
        t.target_id for t in opt_input.targets if t.is_available and t.attack_capacity > 0
    }
    eligible = [
        a
        for a in opt_input.assessments
        if a.is_eligible and a.player_id in active_ids and a.target_id in avail_ids
    ]
    best_utility = 0.0
    for r in range(len(eligible) + 1):
        for subset in itertools.combinations(eligible, r):
            p_counts = {p.player_id: 0 for p in opt_input.players}
            t_counts = {t.target_id: 0 for t in opt_input.targets}
            for edge in subset:
                p_counts[edge.player_id] += 1
                t_counts[edge.target_id] += 1
            if any(p_counts[p.player_id] > p.remaining_attacks for p in opt_input.players):
                continue
            if any(t_counts[t.target_id] > t.attack_capacity for t in opt_input.targets):
                continue
            best_utility = max(
                best_utility, round(sum(edge.utility_score for edge in subset), 4)
            )
    return best_utility


@dataclass(frozen=True)
class TimingSummary:
    """Aggregated high-resolution timing statistics in milliseconds."""

    median_ms: float
    average_ms: float
    min_ms: float
    max_ms: float


@dataclass(frozen=True)
class SyntheticBenchmarkResult:
    """Live measured benchmark output for the isolated synthetic adversarial matrix."""

    dataset_classification: str
    isolated_from_war_history: bool
    player_count: int
    target_count: int
    eligible_assignment_count: int
    warmup_runs: int
    repetitions: int

    solver_name: str
    solver_status: str
    optimality_proven: bool
    exhaustive_optimal_utility: float
    independently_verified_optimal: bool

    ortools_total_utility: float
    greedy_total_utility: float
    utility_difference: float
    ortools_unassigned_available_targets: int
    greedy_unassigned_available_targets: int

    ortools_assignments: list[dict[str, object]]
    greedy_assignments: list[dict[str, object]]

    ortools_timing: TimingSummary
    ortools_model_init_timing: TimingSummary
    ortools_solver_only_timing: TimingSummary
    greedy_timing: TimingSummary

    timing_methodology: str
    honest_explanation: str


def _summarize_ms(samples: list[float]) -> TimingSummary:
    return TimingSummary(
        median_ms=round(statistics.median(samples), 4),
        average_ms=round(statistics.mean(samples), 4),
        min_ms=round(min(samples), 4),
        max_ms=round(max(samples), 4),
    )


def run_synthetic_adversarial_benchmark(
    *, warmup_runs: int = 3, repetitions: int = 25
) -> SyntheticBenchmarkResult:
    """Execute warmed multi-repetition benchmark on identical adversarial input snapshots."""
    if warmup_runs < 1 or repetitions < 1:
        raise ValueError("warmup_runs and repetitions must be >= 1.")

    benchmark_input = build_synthetic_adversarial_benchmark_input()
    optimizer = WarAllocationOptimizer()

    # Warm-up passes for both algorithms (excluded from measurements).
    for _ in range(warmup_runs):
        optimizer.solve(benchmark_input)
        run_greedy_baseline(benchmark_input)

    ortools_total_samples: list[float] = []
    ortools_init_samples: list[float] = []
    ortools_solve_samples: list[float] = []
    greedy_samples: list[float] = []

    last_opt = None
    last_greedy = None
    for _ in range(repetitions):
        opt_res = optimizer.solve(benchmark_input)
        greedy_res = run_greedy_baseline(benchmark_input)
        ortools_total_samples.append(opt_res.execution_time_ms)
        ortools_init_samples.append(opt_res.model_init_time_ms)
        ortools_solve_samples.append(opt_res.solver_solve_time_ms)
        greedy_samples.append(greedy_res.execution_time_ms)
        last_opt = opt_res
        last_greedy = greedy_res

    assert last_opt is not None and last_greedy is not None

    exhaustive_best = verify_exhaustive_optimum(benchmark_input)
    optimality_proven = last_opt.solver_status == "OPTIMAL" and last_opt.is_optimal
    independently_verified = (
        optimality_proven and abs(last_opt.total_utility - exhaustive_best) < 1e-4
    )
    utility_diff = round(last_opt.total_utility - last_greedy.total_utility, 4)

    if utility_diff > 0:
        explanation = (
            "OR-Tools found a higher-utility feasible global allocation than the greedy "
            "baseline on this benchmark."
        )
    elif utility_diff == 0:
        explanation = (
            "Both algorithms found the same total utility for this dataset. "
            "This result does not establish an optimization advantage for either algorithm."
        )
    else:
        explanation = (
            f"OR-Tools utility ({last_opt.total_utility}) differed from greedy "
            f"({last_greedy.total_utility}) by {utility_diff}."
        )

    ortools_unassigned = count_unassigned_available_targets(last_opt.unassigned_targets)
    greedy_unassigned = last_greedy.unassigned_target_count

    return SyntheticBenchmarkResult(
        dataset_classification=SYNTHETIC_BENCHMARK_CLASSIFICATION,
        isolated_from_war_history=True,
        player_count=len(benchmark_input.players),
        target_count=len(benchmark_input.targets),
        eligible_assignment_count=sum(
            1 for a in benchmark_input.assessments if a.is_eligible
        ),
        warmup_runs=warmup_runs,
        repetitions=repetitions,
        solver_name=last_opt.solver_name,
        solver_status=last_opt.solver_status,
        optimality_proven=optimality_proven,
        exhaustive_optimal_utility=exhaustive_best,
        independently_verified_optimal=independently_verified,
        ortools_total_utility=last_opt.total_utility,
        greedy_total_utility=last_greedy.total_utility,
        utility_difference=utility_diff,
        ortools_unassigned_available_targets=ortools_unassigned,
        greedy_unassigned_available_targets=greedy_unassigned,
        ortools_assignments=[
            {
                "player_name": a.player_name,
                "target_name": a.target_name,
                "utility_score": a.utility_score,
            }
            for a in last_opt.assignments
        ],
        greedy_assignments=[
            {
                "player_name": g.player_name,
                "target_name": g.target_name,
                "utility_score": g.utility_score,
            }
            for g in last_greedy.assignments
        ],
        ortools_timing=_summarize_ms(ortools_total_samples),
        ortools_model_init_timing=_summarize_ms(ortools_init_samples),
        ortools_solver_only_timing=_summarize_ms(ortools_solve_samples),
        greedy_timing=_summarize_ms(greedy_samples),
        timing_methodology=(
            f"Both algorithms executed on identical in-memory OptimizerInput snapshots on the same machine "
            f"with {warmup_runs} warm-up runs followed by {repetitions} measured repetitions using "
            "time.perf_counter_ns(). Database loading, explainability prose formatting, and frontend rendering are excluded."
        ),
        honest_explanation=explanation,
    )
