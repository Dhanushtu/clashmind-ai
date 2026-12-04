"""Google OR-Tools CP-SAT War Allocation Optimizer and grounded Explainability Engine."""

import time
from collections import defaultdict

from ortools.sat.python import cp_model

from app.core.exceptions import OptimizationEngineError
from app.optimization.contracts import (
    AlternativeChoice,
    AssignedAttackDetail,
    AssignmentExplanationDetail,
    OptimizerAssessmentInput,
    OptimizerInput,
    OptimizerOutput,
    OptimizerPlayerInput,
    OptimizerTargetInput,
    UnassignedPlayerDetail,
    UnassignedTargetDetail,
    count_unassigned_available_targets,
)

# Scale utility scores from [0.0, 100.0] into exact integer coefficients for CP-SAT.
UTILITY_SCALE = 10_000


class WarAllocationOptimizer:
    """Constraint-based mathematical War Allocation Optimizer powered by OR-Tools CP-SAT."""

    solver_name = "OR-Tools CP-SAT"

    def solve(self, opt_input: OptimizerInput) -> OptimizerOutput:
        """Formulate and solve the binary war assignment problem."""
        opt_input.validate()
        alloc_start_ns = time.perf_counter_ns()

        players_by_id = {p.player_id: p for p in opt_input.players}
        targets_by_id = {t.target_id: t for t in opt_input.targets}
        assessment_map: dict[tuple[int, int], OptimizerAssessmentInput] = {
            (a.player_id, a.target_id): a for a in opt_input.assessments
        }

        active_players = [p for p in opt_input.players if p.remaining_attacks > 0]
        available_targets = [
            t for t in opt_input.targets if t.is_available and t.attack_capacity > 0
        ]

        # Build candidate eligible pairs strictly from verified assessments.
        candidate_pairs: list[tuple[OptimizerPlayerInput, OptimizerTargetInput, OptimizerAssessmentInput]] = []
        for player in active_players:
            for target in available_targets:
                assessment = assessment_map.get((player.player_id, target.target_id))
                if assessment is not None and assessment.is_eligible:
                    candidate_pairs.append((player, target, assessment))

        # Handle zero eligible assignments explicitly when strict full coverage is NOT forced.
        if not candidate_pairs and not opt_input.require_full_target_coverage:
            elapsed_ms = round((time.perf_counter_ns() - alloc_start_ns) / 1_000_000.0, 4)
            unassigned_targets = self._build_unassigned_targets(
                opt_input.targets, {}, assessment_map, active_players
            )
            return OptimizerOutput(
                solver_name=self.solver_name,
                solver_status="NO_ELIGIBLE_ASSIGNMENTS",
                is_optimal=False,
                status_detail=(
                    "No eligible player-target pairs exist among active attackers and available targets. "
                    "Add verified eligible compatibility assessments or check remaining attacks/availability."
                ),
                total_utility=0.0,
                assignments=[],
                unassigned_players=self._build_unassigned_players(
                    opt_input.players, {}, assessment_map, available_targets
                ),
                unassigned_targets=unassigned_targets,
                unassigned_available_target_count=count_unassigned_available_targets(
                    unassigned_targets
                ),
                execution_time_ms=elapsed_ms,
                model_init_time_ms=elapsed_ms,
                solver_solve_time_ms=0.0,
            )

        if not candidate_pairs and opt_input.require_full_target_coverage and not available_targets:
            elapsed_ms = round((time.perf_counter_ns() - alloc_start_ns) / 1_000_000.0, 4)
            return OptimizerOutput(
                solver_name=self.solver_name,
                solver_status="NO_ELIGIBLE_ASSIGNMENTS",
                is_optimal=False,
                status_detail="No available enemy targets with positive attack capacity exist.",
                total_utility=0.0,
                assignments=[],
                unassigned_players=self._build_unassigned_players(
                    opt_input.players, {}, assessment_map, available_targets
                ),
                unassigned_targets=[],
                unassigned_available_target_count=0,
                execution_time_ms=elapsed_ms,
                model_init_time_ms=elapsed_ms,
                solver_solve_time_ms=0.0,
            )

        try:
            model = cp_model.CpModel()
            decision_vars: dict[tuple[int, int], cp_model.IntVar] = {}
            player_vars: dict[int, list[cp_model.IntVar]] = defaultdict(list)
            target_vars: dict[int, list[cp_model.IntVar]] = defaultdict(list)
            obj_vars: list[cp_model.IntVar] = []
            obj_weights: list[int] = []

            for player, target, assessment in candidate_pairs:
                var = model.new_bool_var(f"x_p{player.player_id}_t{target.target_id}")
                pair_key = (player.player_id, target.target_id)
                decision_vars[pair_key] = var
                player_vars[player.player_id].append(var)
                target_vars[target.target_id].append(var)
                obj_vars.append(var)
                obj_weights.append(int(round(assessment.utility_score * UTILITY_SCALE)))

            # Constraint 1: Player remaining attack capacity.
            for player in active_players:
                p_vars = player_vars.get(player.player_id, [])
                if p_vars:
                    model.add(sum(p_vars) <= player.remaining_attacks)

            # Constraint 2: Target configured attack capacity (default 1, or custom cleanup).
            for target in available_targets:
                t_vars = target_vars.get(target.target_id, [])
                if t_vars:
                    model.add(sum(t_vars) <= target.attack_capacity)

                # Optional strict coverage mode (exposes real INFEASIBLE cases when uncovered).
                if opt_input.require_full_target_coverage:
                    if t_vars:
                        model.add(sum(t_vars) >= 1)
                    else:
                        # Target has zero eligible attackers; empty clause lets CP-SAT prove INFEASIBLE.
                        model.add_bool_or([])

            # Objective: Maximize SUM(x[i, j] * U[i, j]).
            if obj_vars:
                model.maximize(cp_model.LinearExpr.weighted_sum(obj_vars, obj_weights))

            solver = cp_model.CpSolver()
            solver.parameters.max_time_in_seconds = float(opt_input.time_limit_seconds)
            solver.parameters.num_search_workers = 1
            solve_start_ns = time.perf_counter_ns()
            model_init_ms = round((solve_start_ns - alloc_start_ns) / 1_000_000.0, 4)

            raw_status = solver.solve(model)
            solve_end_ns = time.perf_counter_ns()
            solver_solve_ms = round((solve_end_ns - solve_start_ns) / 1_000_000.0, 4)
        except Exception as exc:
            raise OptimizationEngineError(
                f"OR-Tools CP-SAT execution failed: {exc}"
            ) from exc

        status_label = self._map_status(raw_status)
        is_optimal = raw_status == cp_model.OPTIMAL

        if raw_status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            elapsed_ms = round((time.perf_counter_ns() - alloc_start_ns) / 1_000_000.0, 4)
            detail = self._diagnose_non_solution_status(
                status_label,
                active_players=active_players,
                available_targets=available_targets,
                target_vars=target_vars,
                require_full_target_coverage=opt_input.require_full_target_coverage,
            )
            unassigned_targets = self._build_unassigned_targets(
                opt_input.targets, {}, assessment_map, active_players
            )
            return OptimizerOutput(
                solver_name=self.solver_name,
                solver_status=status_label,
                is_optimal=False,
                status_detail=detail,
                total_utility=0.0,
                assignments=[],
                unassigned_players=self._build_unassigned_players(
                    opt_input.players, {}, assessment_map, available_targets
                ),
                unassigned_targets=unassigned_targets,
                unassigned_available_target_count=count_unassigned_available_targets(
                    unassigned_targets
                ),
                execution_time_ms=elapsed_ms,
                model_init_time_ms=model_init_ms,
                solver_solve_time_ms=solver_solve_ms,
            )

        selected_pairs: list[tuple[OptimizerPlayerInput, OptimizerTargetInput, OptimizerAssessmentInput]] = []
        player_assigned_targets: dict[int, list[tuple[OptimizerTargetInput, float]]] = defaultdict(list)
        target_assigned_players: dict[int, list[tuple[OptimizerPlayerInput, float]]] = defaultdict(list)

        for (p_id, t_id), var in decision_vars.items():
            if solver.boolean_value(var):
                player = players_by_id[p_id]
                target = targets_by_id[t_id]
                assessment = assessment_map[(p_id, t_id)]
                selected_pairs.append((player, target, assessment))
                player_assigned_targets[p_id].append((target, assessment.utility_score))
                target_assigned_players[t_id].append((player, assessment.utility_score))

        # Stop core allocation clock BEFORE post-hoc explainability prose formatting.
        alloc_end_ns = time.perf_counter_ns()
        elapsed_ms = round((alloc_end_ns - alloc_start_ns) / 1_000_000.0, 4)

        selected_pairs.sort(key=lambda item: (item[1].map_position, -item[2].utility_score, item[0].player_id))

        assignments: list[AssignedAttackDetail] = []
        for player, target, assessment in selected_pairs:
            explanation = self._build_explanation(
                player=player,
                target=target,
                assessment=assessment,
                candidate_pairs=candidate_pairs,
                player_assigned_targets=player_assigned_targets,
                target_assigned_players=target_assigned_players,
                available_targets=available_targets,
                assessment_map=assessment_map,
            )
            summary = (
                f"{player.name} (TH{player.town_hall}) -> #{target.map_position} {target.name} "
                f"(TH{target.town_hall}) | Utility {assessment.utility_score:.2f} | "
                f"{explanation.why_selected}"
            )
            assignments.append(
                AssignedAttackDetail(
                    player_id=player.player_id,
                    player_name=player.name,
                    player_town_hall=player.town_hall,
                    player_remaining_attacks=player.remaining_attacks,
                    target_id=target.target_id,
                    target_position=target.map_position,
                    target_name=target.name,
                    target_town_hall=target.town_hall,
                    target_attack_capacity=target.attack_capacity,
                    utility_score=assessment.utility_score,
                    explanation_summary=summary,
                    explanation=explanation,
                )
            )

        total_utility = round(sum(a.utility_score for a in assignments), 4)
        status_detail = (
            f"OR-Tools CP-SAT confirmed {status_label} allocation with {len(assignments)} "
            f"assignments and total utility {total_utility:.2f}."
        )
        unassigned_targets = self._build_unassigned_targets(
            opt_input.targets,
            {t_id: len(items) for t_id, items in target_assigned_players.items()},
            assessment_map,
            active_players,
        )

        return OptimizerOutput(
            solver_name=self.solver_name,
            solver_status=status_label,
            is_optimal=is_optimal,
            status_detail=status_detail,
            total_utility=total_utility,
            assignments=assignments,
            unassigned_players=self._build_unassigned_players(
                opt_input.players,
                {p_id: len(items) for p_id, items in player_assigned_targets.items()},
                assessment_map,
                available_targets,
            ),
            unassigned_targets=unassigned_targets,
            unassigned_available_target_count=count_unassigned_available_targets(
                unassigned_targets
            ),
            execution_time_ms=elapsed_ms,
            model_init_time_ms=model_init_ms,
            solver_solve_time_ms=solver_solve_ms,
        )

    @staticmethod
    def _map_status(raw_status: int) -> str:
        mapping = {
            cp_model.OPTIMAL: "OPTIMAL",
            cp_model.FEASIBLE: "FEASIBLE",
            cp_model.INFEASIBLE: "INFEASIBLE",
            cp_model.MODEL_INVALID: "MODEL_INVALID",
            cp_model.UNKNOWN: "UNKNOWN",
        }
        return mapping.get(raw_status, "UNKNOWN")

    @staticmethod
    def _diagnose_non_solution_status(
        status_label: str,
        *,
        active_players: list[OptimizerPlayerInput],
        available_targets: list[OptimizerTargetInput],
        target_vars: dict[int, list[cp_model.IntVar]],
        require_full_target_coverage: bool,
    ) -> str:
        if status_label == "INFEASIBLE" and require_full_target_coverage:
            total_supply = sum(p.remaining_attacks for p in active_players)
            uncovered = [
                f"#{t.map_position} {t.name}"
                for t in available_targets
                if not target_vars.get(t.target_id)
            ]
            if uncovered:
                return (
                    "INFEASIBLE under require_full_target_coverage=True: target(s) "
                    + ", ".join(uncovered)
                    + " have zero eligible attackers."
                )
            if total_supply < len(available_targets):
                return (
                    f"INFEASIBLE under require_full_target_coverage=True: total remaining attacks "
                    f"({total_supply}) is less than available targets ({len(available_targets)})."
                )
            return (
                "INFEASIBLE under require_full_target_coverage=True: eligible player-target "
                "bipartite matching cannot cover every available target simultaneously within "
                "player attack capacities."
            )
        return f"Solver terminated with status {status_label}; no feasible assignment returned."

    @staticmethod
    def _build_unassigned_players(
        players: list[OptimizerPlayerInput],
        assigned_counts: dict[int, int],
        assessment_map: dict[tuple[int, int], OptimizerAssessmentInput],
        available_targets: list[OptimizerTargetInput],
    ) -> list[UnassignedPlayerDetail]:
        result: list[UnassignedPlayerDetail] = []
        for player in sorted(players, key=lambda p: (-p.town_hall, p.player_id)):
            used = assigned_counts.get(player.player_id, 0)
            unused = max(0, player.remaining_attacks - used)
            if unused == 0 and player.remaining_attacks > 0:
                continue

            if player.remaining_attacks == 0:
                reason = "0 remaining attacks left."
            else:
                eligible_targets = [
                    t
                    for t in available_targets
                    if (player.player_id, t.target_id) in assessment_map
                    and assessment_map[(player.player_id, t.target_id)].is_eligible
                ]
                if not eligible_targets:
                    reason = "No verified eligible assessments on any available target."
                else:
                    reason = (
                        f"All {len(eligible_targets)} eligible target(s) filled with higher "
                        "global war utility by other players."
                    )

            result.append(
                UnassignedPlayerDetail(
                    player_id=player.player_id,
                    player_name=player.name,
                    town_hall=player.town_hall,
                    remaining_attacks=player.remaining_attacks,
                    assigned_attacks=used,
                    unused_attacks=unused,
                    reason=reason,
                )
            )
        return result

    @staticmethod
    def _build_unassigned_targets(
        targets: list[OptimizerTargetInput],
        assigned_counts: dict[int, int],
        assessment_map: dict[tuple[int, int], OptimizerAssessmentInput],
        active_players: list[OptimizerPlayerInput],
    ) -> list[UnassignedTargetDetail]:
        result: list[UnassignedTargetDetail] = []
        for target in sorted(targets, key=lambda t: t.map_position):
            used = assigned_counts.get(target.target_id, 0)
            if not target.is_available or target.attack_capacity == 0:
                result.append(
                    UnassignedTargetDetail(
                        target_id=target.target_id,
                        map_position=target.map_position,
                        target_name=target.name,
                        town_hall=target.town_hall,
                        is_available=target.is_available,
                        attack_capacity=target.attack_capacity,
                        assigned_attacks=0,
                        uncovered_slots=0,
                        reason="Target marked unavailable or attack_capacity=0.",
                    )
                )
                continue

            uncovered = max(0, target.attack_capacity - used)
            if uncovered == 0:
                continue

            eligible_players = [
                p
                for p in active_players
                if (p.player_id, target.target_id) in assessment_map
                and assessment_map[(p.player_id, target.target_id)].is_eligible
            ]
            if not eligible_players:
                reason = "No active player has an eligible compatibility assessment for this target."
            else:
                reason = (
                    f"{len(eligible_players)} eligible attacker(s) allocated to higher-utility "
                    "assignments or exhausted attack capacity."
                )

            result.append(
                UnassignedTargetDetail(
                    target_id=target.target_id,
                    map_position=target.map_position,
                    target_name=target.name,
                    town_hall=target.town_hall,
                    is_available=target.is_available,
                    attack_capacity=target.attack_capacity,
                    assigned_attacks=used,
                    uncovered_slots=uncovered,
                    reason=reason,
                )
            )
        return result

    @staticmethod
    def _build_explanation(
        *,
        player: OptimizerPlayerInput,
        target: OptimizerTargetInput,
        assessment: OptimizerAssessmentInput,
        candidate_pairs: list[tuple[OptimizerPlayerInput, OptimizerTargetInput, OptimizerAssessmentInput]],
        player_assigned_targets: dict[int, list[tuple[OptimizerTargetInput, float]]],
        target_assigned_players: dict[int, list[tuple[OptimizerPlayerInput, float]]],
        available_targets: list[OptimizerTargetInput],
        assessment_map: dict[tuple[int, int], OptimizerAssessmentInput],
    ) -> AssignmentExplanationDetail:
        th_diff = player.town_hall - target.town_hall
        th_matchup = (
            f"even TH{player.town_hall} vs TH{target.town_hall}"
            if th_diff == 0
            else (
                f"+{th_diff} TH dip (TH{player.town_hall} vs TH{target.town_hall})"
                if th_diff > 0
                else f"{th_diff} TH reach (TH{player.town_hall} vs TH{target.town_hall})"
            )
        )
        reason_part = assessment.eligibility_reason or "Marked eligible in verified assessment"
        verified_part = (
            f"verified by {assessment.verified_by}"
            if assessment.verified_by
            else f"source={assessment.confidence_label or 'manual_verified'}"
        )
        why_eligible = f"{reason_part} ({th_matchup}; {verified_part})."

        # Alternative targets for this player (excluding the selected target).
        player_assigned_ids = {t.target_id for t, _ in player_assigned_targets[player.player_id]}
        alt_targets_raw = [
            (t, a.utility_score)
            for p, t, a in candidate_pairs
            if p.player_id == player.player_id and t.target_id != target.target_id
        ]
        alt_targets_raw.sort(key=lambda item: (-item[1], item[0].map_position))

        alt_targets: list[AlternativeChoice] = []
        higher_unselected_target: tuple[OptimizerTargetInput, float] | None = None
        for alt_t, alt_score in alt_targets_raw:
            if alt_t.target_id in player_assigned_ids:
                outcome_note = f"Also assigned to {player.name} (2nd attack slot)."
            else:
                assigned_here = target_assigned_players.get(alt_t.target_id, [])
                if assigned_here:
                    holders = ", ".join(f"{hp.name} ({hs:.1f})" for hp, hs in assigned_here)
                    outcome_note = f"Slot filled by {holders}."
                else:
                    outcome_note = "Unassigned due to player attack capacity."
                if alt_score > assessment.utility_score and higher_unselected_target is None:
                    higher_unselected_target = (alt_t, alt_score)
            if len(alt_targets) < 2:
                alt_targets.append(
                    AlternativeChoice(
                        entity_id=alt_t.target_id,
                        entity_name=f"#{alt_t.map_position} {alt_t.name}",
                        utility_score=alt_score,
                        outcome_note=outcome_note,
                    )
                )

        # Alternative players for this target (excluding the selected player).
        target_assigned_ids = {p.player_id for p, _ in target_assigned_players[target.target_id]}
        alt_players_raw = [
            (p, a.utility_score)
            for p, t, a in candidate_pairs
            if t.target_id == target.target_id and p.player_id != player.player_id
        ]
        alt_players_raw.sort(key=lambda item: (-item[1], item[0].player_id))

        alt_players: list[AlternativeChoice] = []
        for alt_p, alt_score in alt_players_raw[:2]:
            if alt_p.player_id in target_assigned_ids:
                outcome_note = f"Co-assigned to #{target.map_position} {target.name}."
            else:
                p_targets = player_assigned_targets.get(alt_p.player_id, [])
                if p_targets:
                    t_desc = ", ".join(f"#{pt.map_position} ({ps:.1f})" for pt, ps in p_targets)
                    outcome_note = f"Allocated to {t_desc} for higher combined utility."
                else:
                    outcome_note = "Unassigned (lower utility or capacity exhausted)."
            alt_players.append(
                AlternativeChoice(
                    entity_id=alt_p.player_id,
                    entity_name=alt_p.name,
                    utility_score=alt_score,
                    outcome_note=outcome_note,
                )
            )

        if higher_unselected_target is not None:
            ht, hscore = higher_unselected_target
            holders = target_assigned_players.get(ht.target_id, [])
            holder_desc = ", ".join(f"{hp.name} ({hs:.1f})" for hp, hs in holders) or "global matching"
            why_selected = (
                f"Global optimization allocated #{ht.map_position} {ht.name} ({hscore:.1f}) to "
                f"{holder_desc}, enabling {player.name} to cover #{target.map_position} "
                f"{target.name} ({assessment.utility_score:.1f}) for greater total war utility."
            )
        elif alt_targets:
            best_other_t, best_other_score = alt_targets_raw[0]
            why_selected = (
                f"Selected top remaining utility target ({assessment.utility_score:.1f}) for "
                f"{player.name} ahead of #{best_other_t.map_position} {best_other_t.name} ({best_other_score:.1f})."
            )
        else:
            why_selected = (
                f"Sole verified eligible match for {player.name} among available targets "
                f"(utility {assessment.utility_score:.1f})."
            )

        player_used_total = len(player_assigned_targets[player.player_id])
        target_used_total = len(target_assigned_players[target.target_id])
        applied_constraints = [
            f"Player capacity: {player.name} assigned {player_used_total}/{player.remaining_attacks} remaining attack(s).",
            f"Target capacity: #{target.map_position} {target.name} assigned {target_used_total}/{target.attack_capacity} slot(s) (is_available=True).",
            f"No duplicate assignment: binary x[{player.player_id},{target.target_id}] in {{0, 1}}.",
        ]

        missing_for_player = sum(
            1 for t in available_targets if (player.player_id, t.target_id) not in assessment_map
        )
        missing_info: list[str] = []
        if missing_for_player > 0:
            missing_info.append(
                f"{player.name} lacks verified assessments on {missing_for_player} available target(s)."
            )
        if not player.notes:
            missing_info.append(f"No army/hero notes provided for {player.name}.")
        if not target.base_notes:
            missing_info.append(f"No scout notes provided for #{target.map_position} {target.name}.")

        unverified_assumptions: list[str] = []
        if target.attack_capacity > 1:
            unverified_assumptions.append(
                f"Cleanup capacity={target.attack_capacity} assumes independent additive utility across multiple hits."
            )
        if not assessment.verified_by:
            unverified_assumptions.append(
                "Assessment verifier identity not recorded (verified_by is empty)."
            )

        return AssignmentExplanationDetail(
            why_eligible=why_eligible,
            why_selected=why_selected,
            applied_constraints=applied_constraints,
            alternative_targets_for_player=alt_targets,
            alternative_players_for_target=alt_players,
            verified_inputs=[
                f"Player {player.name}: TH{player.town_hall}, remaining_attacks={player.remaining_attacks}",
                f"Target #{target.map_position} {target.name}: TH{target.town_hall}, capacity={target.attack_capacity}",
                f"Assessment utility_score={assessment.utility_score:.2f}, is_eligible=True",
            ],
            derived_calculations=[
                f"Scaled CP-SAT integer weight={int(round(assessment.utility_score * UTILITY_SCALE))}",
                f"Player slot utilization={player_used_total}/{player.remaining_attacks}",
                f"Target slot utilization={target_used_total}/{target.attack_capacity}",
            ],
            missing_information=missing_info,
            unverified_assumptions=unverified_assumptions,
        )
