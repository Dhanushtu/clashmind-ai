"""Independent deterministic greedy war allocation baseline and comparison helper."""

import time

from app.optimization.contracts import (
    BaselineComparisonDetail,
    GreedyAssignmentItem,
    GreedyOutput,
    OptimizerInput,
    OptimizerOutput,
    count_unassigned_available_targets,
)


def run_greedy_baseline(opt_input: OptimizerInput) -> GreedyOutput:
    """Execute an independent greedy high-utility-first allocation baseline.

    Algorithm:
    1. Consider all eligible assessments where the player has remaining_attacks > 0
       and the target has is_available=True and attack_capacity > 0.
    2. Sort pairs deterministically by (-utility_score, target.map_position, player.player_id).
    3. Greedily assign pairs while respecting player remaining_attacks, target
       attack_capacity, and no duplicate (player, target) assignments.
    """
    opt_input.validate()
    start_ns = time.perf_counter_ns()

    players_by_id = {p.player_id: p for p in opt_input.players}
    targets_by_id = {t.target_id: t for t in opt_input.targets}

    candidates = []
    for assessment in opt_input.assessments:
        if not assessment.is_eligible:
            continue
        player = players_by_id.get(assessment.player_id)
        target = targets_by_id.get(assessment.target_id)
        if player is None or target is None:
            continue
        if player.remaining_attacks <= 0:
            continue
        if not target.is_available or target.attack_capacity <= 0:
            continue
        candidates.append((assessment, player, target))

    candidates.sort(
        key=lambda item: (-item[0].utility_score, item[2].map_position, item[1].player_id)
    )

    player_used: dict[int, int] = {p.player_id: 0 for p in opt_input.players}
    target_used: dict[int, int] = {t.target_id: 0 for t in opt_input.targets}
    assigned_pairs: set[tuple[int, int]] = set()
    selected: list[GreedyAssignmentItem] = []

    for assessment, player, target in candidates:
        pair = (player.player_id, target.target_id)
        if pair in assigned_pairs:
            continue
        if player_used[player.player_id] >= player.remaining_attacks:
            continue
        if target_used[target.target_id] >= target.attack_capacity:
            continue

        assigned_pairs.add(pair)
        player_used[player.player_id] += 1
        target_used[target.target_id] += 1
        selected.append(
            GreedyAssignmentItem(
                player_id=player.player_id,
                player_name=player.name,
                target_id=target.target_id,
                target_position=target.map_position,
                target_name=target.name,
                utility_score=assessment.utility_score,
            )
        )

    unassigned_target_count = count_unassigned_available_targets(
        {
            "is_available": t.is_available,
            "attack_capacity": t.attack_capacity,
            "assigned_attacks": target_used[t.target_id],
        }
        for t in opt_input.targets
    )
    total_utility = round(sum(item.utility_score for item in selected), 4)
    elapsed_ms = round((time.perf_counter_ns() - start_ns) / 1_000_000.0, 4)

    return GreedyOutput(
        algorithm_name="Deterministic Greedy Baseline (Max-Utility-First)",
        total_utility=total_utility,
        assignments=selected,
        unassigned_target_count=unassigned_target_count,
        execution_time_ms=elapsed_ms,
    )


def build_baseline_comparison(
    optimizer_output: OptimizerOutput,
    greedy_output: GreedyOutput,
) -> BaselineComparisonDetail:
    """Compare actual OR-Tools output against independent greedy baseline."""
    opt_feasible = optimizer_output.solver_status in ("OPTIMAL", "FEASIBLE")
    opt_utility = optimizer_output.total_utility if opt_feasible else 0.0
    opt_assignments = len(optimizer_output.assignments) if opt_feasible else 0
    opt_unassigned_targets = count_unassigned_available_targets(
        optimizer_output.unassigned_targets
    )

    utility_delta = round(opt_utility - greedy_output.total_utility, 4)
    if greedy_output.total_utility > 0:
        improvement_pct: float | None = round(
            (utility_delta / greedy_output.total_utility) * 100.0, 2
        )
    else:
        improvement_pct = None

    outperformed = opt_feasible and (opt_utility > greedy_output.total_utility)

    if not opt_feasible:
        verdict = (
            f"Optimizer status {optimizer_output.solver_status}: no valid solver assignment "
            f"produced (Greedy baseline placed {len(greedy_output.assignments)} assignments "
            f"with total utility {greedy_output.total_utility})."
        )
    elif utility_delta > 0:
        verdict = (
            "OR-Tools found a higher-utility feasible global allocation than the greedy baseline "
            "on this benchmark."
            if improvement_pct is None
            else (
                "OR-Tools found a higher-utility feasible global allocation than the greedy baseline "
                f"(+{utility_delta} utility, +{improvement_pct}%)."
            )
        )
    elif utility_delta == 0:
        verdict = (
            "Both algorithms found the same total utility for this dataset. "
            "This result does not establish an optimization advantage for either algorithm."
        )
    else:
        verdict = (
            f"OR-Tools ({optimizer_output.solver_status}) produced {opt_utility} vs Greedy "
            f"{greedy_output.total_utility} (delta {utility_delta})."
        )

    return BaselineComparisonDetail(
        greedy_algorithm=greedy_output.algorithm_name,
        greedy_total_utility=greedy_output.total_utility,
        greedy_assignment_count=len(greedy_output.assignments),
        greedy_unassigned_targets=greedy_output.unassigned_target_count,
        greedy_execution_time_ms=greedy_output.execution_time_ms,
        greedy_assignments=[
            {
                "player_id": item.player_id,
                "player_name": item.player_name,
                "target_id": item.target_id,
                "target_position": item.target_position,
                "target_name": item.target_name,
                "utility_score": item.utility_score,
            }
            for item in greedy_output.assignments
        ],
        optimizer_total_utility=opt_utility,
        optimizer_assignment_count=opt_assignments,
        optimizer_unassigned_targets=opt_unassigned_targets,
        optimizer_execution_time_ms=optimizer_output.execution_time_ms,
        utility_delta=utility_delta,
        utility_improvement_pct=improvement_pct,
        outperformed_baseline=outperformed,
        comparison_verdict=verdict,
    )
