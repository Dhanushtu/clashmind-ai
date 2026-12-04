"""OR-Tools War Allocation Optimizer and Optimization History endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.optimization.benchmark import run_synthetic_adversarial_benchmark
from app.schemas.optimizer import (
    OptimizationHistoryItem,
    OptimizerRunRequest,
    OptimizerRunResponse,
    RealWarEvaluationResponse,
    SyntheticBenchmarkResponse,
    TimingStatsSchema,
)
from app.services import optimization_service
from app.workflows.war_allocation_workflow import run_war_allocation_workflow

router = APIRouter(prefix="/optimizer", tags=["War Allocation Optimizer"])


@router.post(
    "/run",
    response_model=OptimizerRunResponse,
    summary="Run Google OR-Tools CP-SAT War Allocation Optimizer and Greedy Baseline",
)
def run_optimizer(
    payload: OptimizerRunRequest | None = None,
    db: Session = Depends(get_db),
) -> OptimizerRunResponse:
    """Execute OR-Tools optimization + independent greedy baseline and persist results."""
    request = payload if payload is not None else OptimizerRunRequest()
    return run_war_allocation_workflow(db, request)


@router.get(
    "/history",
    response_model=list[OptimizationHistoryItem],
    summary="List persisted optimization runs",
)
def get_optimizer_history(
    war_id: int | None = Query(default=None, gt=0),
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[OptimizationHistoryItem]:
    """Return historical optimization runs and baseline metrics."""
    runs = optimization_service.list_optimization_history(db, war_id=war_id, limit=limit)
    return [OptimizationHistoryItem.model_validate(r) for r in runs]


@router.get(
    "/history/{run_id}",
    response_model=OptimizationHistoryItem,
    summary="Get a specific persisted optimization run",
)
def get_optimizer_run_detail(
    run_id: int, db: Session = Depends(get_db)
) -> OptimizationHistoryItem:
    """Return full persisted details of one optimization run."""
    run = optimization_service.get_optimization_run(db, run_id)
    return OptimizationHistoryItem.model_validate(run)


@router.get(
    "/evaluation",
    response_model=RealWarEvaluationResponse,
    summary="Evaluate OR-Tools vs Greedy on an actual persisted war",
)
def get_real_war_evaluation(
    war_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
) -> RealWarEvaluationResponse:
    """Return real war evaluation metrics separated from synthetic algorithm benchmarks."""
    return optimization_service.get_real_war_evaluation(db, war_id=war_id)


@router.get(
    "/benchmark/synthetic",
    response_model=SyntheticBenchmarkResponse,
    summary="Execute isolated synthetic adversarial algorithm benchmark",
)
def run_synthetic_benchmark(
    warmup_runs: int = Query(default=3, ge=1, le=20),
    repetitions: int = Query(default=25, ge=5, le=100),
) -> SyntheticBenchmarkResponse:
    """Execute warmed repeated benchmark on the 2x2 adversarial fixture without modifying SQLite history."""
    res = run_synthetic_adversarial_benchmark(
        warmup_runs=warmup_runs, repetitions=repetitions
    )
    return SyntheticBenchmarkResponse(
        dataset_classification=res.dataset_classification,
        isolated_from_war_history=res.isolated_from_war_history,
        player_count=res.player_count,
        target_count=res.target_count,
        eligible_assignment_count=res.eligible_assignment_count,
        warmup_runs=res.warmup_runs,
        repetitions=res.repetitions,
        solver_name=res.solver_name,
        solver_status=res.solver_status,
        optimality_proven=res.optimality_proven,
        exhaustive_optimal_utility=res.exhaustive_optimal_utility,
        independently_verified_optimal=res.independently_verified_optimal,
        ortools_total_utility=res.ortools_total_utility,
        greedy_total_utility=res.greedy_total_utility,
        utility_difference=res.utility_difference,
        ortools_unassigned_available_targets=res.ortools_unassigned_available_targets,
        greedy_unassigned_available_targets=res.greedy_unassigned_available_targets,
        ortools_assignments=res.ortools_assignments,
        greedy_assignments=res.greedy_assignments,
        ortools_timing=TimingStatsSchema(
            median_ms=res.ortools_timing.median_ms,
            average_ms=res.ortools_timing.average_ms,
            min_ms=res.ortools_timing.min_ms,
            max_ms=res.ortools_timing.max_ms,
        ),
        ortools_model_init_timing=TimingStatsSchema(
            median_ms=res.ortools_model_init_timing.median_ms,
            average_ms=res.ortools_model_init_timing.average_ms,
            min_ms=res.ortools_model_init_timing.min_ms,
            max_ms=res.ortools_model_init_timing.max_ms,
        ),
        ortools_solver_only_timing=TimingStatsSchema(
            median_ms=res.ortools_solver_only_timing.median_ms,
            average_ms=res.ortools_solver_only_timing.average_ms,
            min_ms=res.ortools_solver_only_timing.min_ms,
            max_ms=res.ortools_solver_only_timing.max_ms,
        ),
        greedy_timing=TimingStatsSchema(
            median_ms=res.greedy_timing.median_ms,
            average_ms=res.greedy_timing.average_ms,
            min_ms=res.greedy_timing.min_ms,
            max_ms=res.greedy_timing.max_ms,
        ),
        timing_methodology=res.timing_methodology,
        honest_explanation=res.honest_explanation,
    )
