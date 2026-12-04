"""War Allocation Optimization engines, benchmarks, and contracts."""

from app.optimization.benchmark import (
    SyntheticBenchmarkResult,
    TimingSummary,
    build_synthetic_adversarial_benchmark_input,
    run_synthetic_adversarial_benchmark,
    verify_exhaustive_optimum,
)
from app.optimization.contracts import (
    AssignedAttackDetail,
    AssignmentExplanationDetail,
    BaselineComparisonDetail,
    GreedyOutput,
    OptimizerAssessmentInput,
    OptimizerInput,
    OptimizerOutput,
    OptimizerPlayerInput,
    OptimizerTargetInput,
    count_unassigned_available_targets,
    is_unassigned_available_target,
)
from app.optimization.cp_sat_optimizer import WarAllocationOptimizer
from app.optimization.greedy_baseline import build_baseline_comparison, run_greedy_baseline

__all__ = [
    "AssignedAttackDetail",
    "AssignmentExplanationDetail",
    "BaselineComparisonDetail",
    "GreedyOutput",
    "OptimizerAssessmentInput",
    "OptimizerInput",
    "OptimizerOutput",
    "OptimizerPlayerInput",
    "OptimizerTargetInput",
    "SyntheticBenchmarkResult",
    "TimingSummary",
    "WarAllocationOptimizer",
    "build_baseline_comparison",
    "build_synthetic_adversarial_benchmark_input",
    "count_unassigned_available_targets",
    "is_unassigned_available_target",
    "run_greedy_baseline",
    "run_synthetic_adversarial_benchmark",
    "verify_exhaustive_optimum",
]
