"""Pure domain contracts and strict validation for War Allocation Optimization."""

from collections.abc import Iterable
from dataclasses import dataclass, field
import math
from typing import Any

from app.core.exceptions import DomainValidationError


def is_unassigned_available_target(
    *,
    is_available: bool,
    attack_capacity: int,
    assigned_attacks: int,
) -> bool:
    """Canonical predicate for an unassigned available enemy target.

    Definition:
        is_available == True AND attack_capacity > 0 AND assigned_attacks == 0
    Excludes closed/unavailable targets and targets with zero attack capacity.
    """
    return bool(is_available) and int(attack_capacity) > 0 and int(assigned_attacks) == 0


def count_unassigned_available_targets(targets: Iterable[Any]) -> int:
    """Shared counter applied uniformly across OR-Tools, Greedy, comparison, history, and API."""
    count = 0
    for target in targets:
        if isinstance(target, dict):
            is_avail = bool(target.get("is_available", False))
            cap = int(target.get("attack_capacity", 0))
            assigned = int(target.get("assigned_attacks", 0))
        else:
            is_avail = bool(getattr(target, "is_available", False))
            cap = int(getattr(target, "attack_capacity", 0))
            assigned = int(getattr(target, "assigned_attacks", 0))
        if is_unassigned_available_target(
            is_available=is_avail,
            attack_capacity=cap,
            assigned_attacks=assigned,
        ):
            count += 1
    return count


@dataclass(frozen=True)
class OptimizerPlayerInput:
    """Player input to the mathematical war allocation optimizer."""

    player_id: int
    name: str
    town_hall: int
    remaining_attacks: int
    notes: str | None = None


@dataclass(frozen=True)
class OptimizerTargetInput:
    """Enemy target input to the mathematical war allocation optimizer."""

    target_id: int
    map_position: int
    name: str
    town_hall: int
    is_available: bool
    attack_capacity: int = 1
    base_notes: str | None = None


@dataclass(frozen=True)
class OptimizerAssessmentInput:
    """Verified compatibility assessment between one player and one target."""

    player_id: int
    target_id: int
    utility_score: float
    is_eligible: bool = True
    eligibility_reason: str | None = None
    confidence_label: str | None = None
    verified_by: str | None = None


@dataclass(frozen=True)
class OptimizerInput:
    """Complete input bundle validated before invoking OR-Tools CP-SAT or Greedy."""

    players: list[OptimizerPlayerInput]
    targets: list[OptimizerTargetInput]
    assessments: list[OptimizerAssessmentInput]
    require_full_target_coverage: bool = False
    time_limit_seconds: float = 10.0

    def validate(self) -> None:
        """Verify all mathematical and domain constraints on inputs."""
        if self.time_limit_seconds <= 0 or not math.isfinite(self.time_limit_seconds):
            raise DomainValidationError("time_limit_seconds must be a positive finite number.")

        seen_players: set[int] = set()
        for player in self.players:
            if player.player_id in seen_players:
                raise DomainValidationError(f"Duplicate player_id={player.player_id} in optimizer input.")
            seen_players.add(player.player_id)
            if player.remaining_attacks < 0:
                raise DomainValidationError(
                    f"Player {player.name!r} has negative remaining_attacks={player.remaining_attacks}."
                )

        seen_targets: set[int] = set()
        for target in self.targets:
            if target.target_id in seen_targets:
                raise DomainValidationError(f"Duplicate target_id={target.target_id} in optimizer input.")
            seen_targets.add(target.target_id)
            if target.attack_capacity < 0:
                raise DomainValidationError(
                    f"Target {target.name!r} has negative attack_capacity={target.attack_capacity}."
                )

        seen_pairs: set[tuple[int, int]] = set()
        for assessment in self.assessments:
            pair = (assessment.player_id, assessment.target_id)
            if pair in seen_pairs:
                raise DomainValidationError(
                    f"Duplicate assessment for player_id={assessment.player_id}, target_id={assessment.target_id}."
                )
            seen_pairs.add(pair)
            if not math.isfinite(assessment.utility_score):
                raise DomainValidationError(
                    f"Invalid non-finite utility_score={assessment.utility_score!r} for pair {pair}."
                )
            if not (0.0 <= assessment.utility_score <= 100.0):
                raise DomainValidationError(
                    f"Invalid utility_score={assessment.utility_score} for pair {pair}; "
                    "expected range [0.0, 100.0]."
                )


@dataclass(frozen=True)
class AlternativeChoice:
    """Alternative eligible player or target considered during explainability analysis."""

    entity_id: int
    entity_name: str
    utility_score: float
    outcome_note: str


@dataclass(frozen=True)
class AssignmentExplanationDetail:
    """Structured explanation grounded in OR-Tools output and verified inputs."""

    why_eligible: str
    why_selected: str
    applied_constraints: list[str]
    alternative_targets_for_player: list[AlternativeChoice]
    alternative_players_for_target: list[AlternativeChoice]
    verified_inputs: list[str]
    derived_calculations: list[str]
    missing_information: list[str]
    unverified_assumptions: list[str]


@dataclass(frozen=True)
class AssignedAttackDetail:
    """Single selected (player, target) attack assignment."""

    player_id: int
    player_name: str
    player_town_hall: int
    player_remaining_attacks: int
    target_id: int
    target_position: int
    target_name: str
    target_town_hall: int
    target_attack_capacity: int
    utility_score: float
    explanation_summary: str
    explanation: AssignmentExplanationDetail


@dataclass(frozen=True)
class UnassignedPlayerDetail:
    """Player with unused remaining attacks after optimization."""

    player_id: int
    player_name: str
    town_hall: int
    remaining_attacks: int
    assigned_attacks: int
    unused_attacks: int
    reason: str


@dataclass(frozen=True)
class UnassignedTargetDetail:
    """Available target with unfilled attack slots after optimization."""

    target_id: int
    map_position: int
    target_name: str
    town_hall: int
    is_available: bool
    attack_capacity: int
    assigned_attacks: int
    uncovered_slots: int
    reason: str


@dataclass(frozen=True)
class OptimizerOutput:
    """Full result emitted by the OR-Tools CP-SAT War Allocation Optimizer."""

    solver_name: str
    solver_status: str
    is_optimal: bool
    status_detail: str
    total_utility: float
    assignments: list[AssignedAttackDetail] = field(default_factory=list)
    unassigned_players: list[UnassignedPlayerDetail] = field(default_factory=list)
    unassigned_targets: list[UnassignedTargetDetail] = field(default_factory=list)
    unassigned_available_target_count: int = 0
    execution_time_ms: float = 0.0
    model_init_time_ms: float = 0.0
    solver_solve_time_ms: float = 0.0
    timing_methodology: str = (
        "Single-run monotonic perf_counter_ns over core allocation "
        "(candidate filtering, model init, solve, and variable extraction); "
        "excludes DB loading, explainability formatting, and UI rendering."
    )


@dataclass(frozen=True)
class GreedyAssignmentItem:
    """Single assignment made by the independent greedy baseline."""

    player_id: int
    player_name: str
    target_id: int
    target_position: int
    target_name: str
    utility_score: float


@dataclass(frozen=True)
class GreedyOutput:
    """Output emitted by the independent deterministic greedy baseline."""

    algorithm_name: str
    total_utility: float
    assignments: list[GreedyAssignmentItem] = field(default_factory=list)
    unassigned_target_count: int = 0
    execution_time_ms: float = 0.0
    timing_methodology: str = (
        "Single-run monotonic perf_counter_ns over complete greedy allocation "
        "(candidate filtering, deterministic sorting, greedy assignment, and target counting); "
        "excludes DB loading and UI rendering."
    )


@dataclass(frozen=True)
class BaselineComparisonDetail:
    """Verified quantitative comparison between OR-Tools CP-SAT and greedy baseline."""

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
