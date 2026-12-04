"""Pydantic schemas for OR-Tools War Allocation Optimizer, Explainability, and History."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import ProvenanceNote

SolverStatusLiteral = Literal[
    "OPTIMAL",
    "FEASIBLE",
    "INFEASIBLE",
    "NO_ELIGIBLE_ASSIGNMENTS",
    "MODEL_INVALID",
    "UNKNOWN",
    "ERROR",
]


class OptimizerRunRequest(BaseModel):
    """Request schema to execute the OR-Tools War Allocation Optimizer & Greedy Baseline."""

    war_id: int | None = Field(default=None, gt=0)
    require_full_target_coverage: bool = Field(
        default=False,
        description=(
            "When true, enforces every available enemy target with attack_capacity > 0 "
            "receives at least one assignment (will return INFEASIBLE if impossible)."
        ),
    )
    time_limit_seconds: float | None = Field(default=None, gt=0.05, le=60.0)


class AlternativeOption(BaseModel):
    """Alternative eligible player or target not selected in the optimal assignment."""

    entity_id: int
    entity_name: str
    utility_score: float
    outcome_note: str


class AssignmentExplanation(BaseModel):
    """Explainability payload grounded directly in OR-Tools optimization output."""

    why_eligible: str
    why_selected: str
    applied_constraints: list[str]
    alternative_targets_for_player: list[AlternativeOption]
    alternative_players_for_target: list[AlternativeOption]
    utility_disclaimer: str = (
        "Utility score (0-100) reflects verified compatibility assessment weight only — "
        "it is NOT an attack success probability."
    )
    verified_inputs: list[str]
    derived_calculations: list[str]
    missing_information: list[str]
    unverified_assumptions: list[str]


class AssignedAttackRead(BaseModel):
    """Single assigned player-to-target strike with full explainability."""

    player_id: int
    player_name: str
    player_town_hall: int
    player_remaining_attacks: int
    enemy_target_id: int
    target_position: int
    target_name: str
    target_town_hall: int
    target_attack_capacity: int
    utility_score: float
    explanation_summary: str
    explanation: AssignmentExplanation


class UnassignedPlayerRead(BaseModel):
    """Player who has unallocated remaining attacks after optimization."""

    player_id: int
    player_name: str
    town_hall: int
    remaining_attacks: int
    assigned_attacks: int
    unused_attacks: int
    reason: str


class UnassignedTargetRead(BaseModel):
    """Available enemy target with unallocated attack slots after optimization."""

    enemy_target_id: int
    map_position: int
    target_name: str
    town_hall: int
    is_available: bool
    attack_capacity: int
    assigned_attacks: int
    uncovered_slots: int
    reason: str


class GreedyBaselineComparison(BaseModel):
    """Side-by-side comparison of OR-Tools CP-SAT vs independent greedy baseline."""

    greedy_algorithm: str
    greedy_total_utility: float
    greedy_assignment_count: int
    greedy_unassigned_targets: int
    greedy_execution_time_ms: float
    greedy_assignments: list[dict[str, object]]

    optimizer_total_utility: float
    optimizer_assignment_count: int
    optimizer_unassigned_targets: int
    optimizer_execution_time_ms: float

    utility_delta: float
    utility_improvement_pct: float | None
    outperformed_baseline: bool
    comparison_verdict: str


class OptimizerRunResponse(BaseModel):
    """Full persisted response for a War Allocation Optimization execution."""

    run_id: int
    war_id: int
    war_name: str
    created_at: datetime

    solver_name: str
    solver_status: SolverStatusLiteral
    is_optimal: bool
    require_full_target_coverage: bool
    status_detail: str

    total_utility: float
    assignment_count: int
    unassigned_available_target_count: int = 0
    optimizer_execution_time_ms: float
    model_init_time_ms: float = 0.0
    solver_solve_time_ms: float = 0.0
    timing_methodology: str = (
        "Single-run monotonic perf_counter_ns over core allocation; "
        "excludes DB loading, explainability formatting, and UI rendering."
    )

    assignments: list[AssignedAttackRead]
    unassigned_players: list[UnassignedPlayerRead]
    unassigned_targets: list[UnassignedTargetRead]
    baseline_comparison: GreedyBaselineComparison
    provenance_notes: list[ProvenanceNote]


class OptimizationHistoryItem(BaseModel):
    """Summary and inspectable payload for a persisted OptimizationRun."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    war_id: int
    solver_name: str
    solver_status: str
    require_full_target_coverage: bool
    total_utility: float
    assignment_count: int
    unassigned_player_count: int
    unassigned_target_count: int
    optimizer_execution_time_ms: float
    greedy_total_utility: float
    greedy_assignment_count: int
    greedy_unassigned_target_count: int
    greedy_execution_time_ms: float
    utility_delta: float
    outperformed_baseline: bool
    result_payload_json: dict[str, object]
    created_at: datetime


class RealWarEvaluationResponse(BaseModel):
    """Dedicated evaluation view for an actual persisted war (never synthetic benchmark)."""

    war_id: int
    war_name: str
    is_synthetic_fixture_war: bool
    has_runs: bool
    latest_run_id: int | None = None
    solver_name: str | None = None
    solver_status: str | None = None
    optimality_proven: bool = False

    ortools_total_utility: float | None = None
    greedy_total_utility: float | None = None
    utility_difference: float | None = None
    ortools_assignment_count: int | None = None
    greedy_assignment_count: int | None = None
    ortools_unassigned_available_targets: int | None = None
    greedy_unassigned_available_targets: int | None = None

    single_run_ortools_time_ms: float | None = None
    single_run_greedy_time_ms: float | None = None
    timing_methodology_note: str
    honest_explanation: str


class TimingStatsSchema(BaseModel):
    """High-resolution timing summary in milliseconds."""

    median_ms: float
    average_ms: float
    min_ms: float
    max_ms: float


class SyntheticBenchmarkResponse(BaseModel):
    """Isolated synthetic adversarial algorithm benchmark (excluded from war history)."""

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

    ortools_timing: TimingStatsSchema
    ortools_model_init_timing: TimingStatsSchema
    ortools_solver_only_timing: TimingStatsSchema
    greedy_timing: TimingStatsSchema

    timing_methodology: str
    honest_explanation: str
