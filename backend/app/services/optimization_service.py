"""Service layer executing OR-Tools optimization, greedy baseline, and SQLite persistence."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.models.war import AttackAssignment, OptimizationRun
from app.optimization.contracts import (
    OptimizerAssessmentInput,
    OptimizerInput,
    OptimizerPlayerInput,
    OptimizerTargetInput,
    count_unassigned_available_targets,
)
from app.optimization.cp_sat_optimizer import WarAllocationOptimizer
from app.optimization.greedy_baseline import build_baseline_comparison, run_greedy_baseline
from app.schemas.common import ProvenanceNote
from app.schemas.optimizer import (
    AlternativeOption,
    AssignedAttackRead,
    AssignmentExplanation,
    GreedyBaselineComparison,
    OptimizerRunRequest,
    OptimizerRunResponse,
    RealWarEvaluationResponse,
    UnassignedPlayerRead,
    UnassignedTargetRead,
)
from app.services.war_service import build_shared_war_state, resolve_war

logger = get_logger("clashmind.optimization_service")


def execute_and_persist_optimization(
    db: Session, request: OptimizerRunRequest
) -> OptimizerRunResponse:
    """Run OR-Tools CP-SAT + Greedy Baseline against live DB state and persist results."""
    state = build_shared_war_state(db, request.war_id)
    settings = get_settings()
    time_limit = (
        request.time_limit_seconds
        if request.time_limit_seconds is not None
        else settings.optimizer_default_time_limit_seconds
    )

    opt_input = OptimizerInput(
        players=[
            OptimizerPlayerInput(
                player_id=p.id,
                name=p.name,
                town_hall=p.town_hall,
                remaining_attacks=p.remaining_attacks,
                notes=p.notes,
            )
            for p in state.players
        ],
        targets=[
            OptimizerTargetInput(
                target_id=t.id,
                map_position=t.map_position,
                name=t.name,
                town_hall=t.town_hall,
                is_available=t.is_available,
                attack_capacity=t.attack_capacity,
                base_notes=t.base_notes,
            )
            for t in state.targets
        ],
        assessments=[
            OptimizerAssessmentInput(
                player_id=a.player_id,
                target_id=a.enemy_target_id,
                utility_score=a.utility_score,
                is_eligible=a.is_eligible,
                eligibility_reason=a.eligibility_reason,
                confidence_label=a.confidence_label,
                verified_by=a.verified_by,
            )
            for a in state.assessments
        ],
        require_full_target_coverage=request.require_full_target_coverage,
        time_limit_seconds=time_limit,
    )

    optimizer = WarAllocationOptimizer()
    opt_output = optimizer.solve(opt_input)
    greedy_output = run_greedy_baseline(opt_input)
    comparison = build_baseline_comparison(opt_output, greedy_output)

    assignments_schema = [
        AssignedAttackRead(
            player_id=a.player_id,
            player_name=a.player_name,
            player_town_hall=a.player_town_hall,
            player_remaining_attacks=a.player_remaining_attacks,
            enemy_target_id=a.target_id,
            target_position=a.target_position,
            target_name=a.target_name,
            target_town_hall=a.target_town_hall,
            target_attack_capacity=a.target_attack_capacity,
            utility_score=a.utility_score,
            explanation_summary=a.explanation_summary,
            explanation=AssignmentExplanation(
                why_eligible=a.explanation.why_eligible,
                why_selected=a.explanation.why_selected,
                applied_constraints=a.explanation.applied_constraints,
                alternative_targets_for_player=[
                    AlternativeOption(
                        entity_id=alt.entity_id,
                        entity_name=alt.entity_name,
                        utility_score=alt.utility_score,
                        outcome_note=alt.outcome_note,
                    )
                    for alt in a.explanation.alternative_targets_for_player
                ],
                alternative_players_for_target=[
                    AlternativeOption(
                        entity_id=alt.entity_id,
                        entity_name=alt.entity_name,
                        utility_score=alt.utility_score,
                        outcome_note=alt.outcome_note,
                    )
                    for alt in a.explanation.alternative_players_for_target
                ],
                verified_inputs=a.explanation.verified_inputs,
                derived_calculations=a.explanation.derived_calculations,
                missing_information=a.explanation.missing_information,
                unverified_assumptions=a.explanation.unverified_assumptions,
            ),
        )
        for a in opt_output.assignments
    ]

    unassigned_players_schema = [
        UnassignedPlayerRead(
            player_id=up.player_id,
            player_name=up.player_name,
            town_hall=up.town_hall,
            remaining_attacks=up.remaining_attacks,
            assigned_attacks=up.assigned_attacks,
            unused_attacks=up.unused_attacks,
            reason=up.reason,
        )
        for up in opt_output.unassigned_players
    ]

    unassigned_targets_schema = [
        UnassignedTargetRead(
            enemy_target_id=ut.target_id,
            map_position=ut.map_position,
            target_name=ut.target_name,
            town_hall=ut.town_hall,
            is_available=ut.is_available,
            attack_capacity=ut.attack_capacity,
            assigned_attacks=ut.assigned_attacks,
            uncovered_slots=ut.uncovered_slots,
            reason=ut.reason,
        )
        for ut in opt_output.unassigned_targets
    ]

    baseline_schema = GreedyBaselineComparison(
        greedy_algorithm=comparison.greedy_algorithm,
        greedy_total_utility=comparison.greedy_total_utility,
        greedy_assignment_count=comparison.greedy_assignment_count,
        greedy_unassigned_targets=comparison.greedy_unassigned_targets,
        greedy_execution_time_ms=comparison.greedy_execution_time_ms,
        greedy_assignments=comparison.greedy_assignments,
        optimizer_total_utility=comparison.optimizer_total_utility,
        optimizer_assignment_count=comparison.optimizer_assignment_count,
        optimizer_unassigned_targets=comparison.optimizer_unassigned_targets,
        optimizer_execution_time_ms=comparison.optimizer_execution_time_ms,
        utility_delta=comparison.utility_delta,
        utility_improvement_pct=comparison.utility_improvement_pct,
        outperformed_baseline=comparison.outperformed_baseline,
        comparison_verdict=comparison.comparison_verdict,
    )

    active_players_count = sum(1 for p in state.players if p.remaining_attacks > 0)
    available_targets_count = sum(1 for t in state.targets if t.is_available and t.attack_capacity > 0)
    possible_pairs = active_players_count * available_targets_count
    assessed_pairs = len(
        {
            (a.player_id, a.enemy_target_id)
            for a in state.assessments
            if any(p.id == a.player_id and p.remaining_attacks > 0 for p in state.players)
            and any(
                t.id == a.enemy_target_id and t.is_available and t.attack_capacity > 0
                for t in state.targets
            )
        }
    )

    provenance_notes: list[ProvenanceNote] = [
        ProvenanceNote(
            category="verified_input",
            label="Optimization Input Snapshot",
            detail=(
                f"{len(state.players)} players, {len(state.targets)} targets, "
                f"{len(state.assessments)} compatibility assessments."
            ),
        ),
        ProvenanceNote(
            category="derived_calculation",
            label="OR-Tools CP-SAT & Baseline Run",
            detail=(
                f"Status={opt_output.solver_status}, total_utility={opt_output.total_utility:.2f}, "
                f"greedy_utility={comparison.greedy_total_utility:.2f}, "
                f"delta={comparison.utility_delta:+.2f}."
            ),
        ),
    ]
    if possible_pairs > assessed_pairs:
        provenance_notes.append(
            ProvenanceNote(
                category="missing_information",
                label="Unassessed Active Pairs Excluded",
                detail=(
                    f"{possible_pairs - assessed_pairs} of {possible_pairs} active pairs had no "
                    "verified compatibility assessment and were forbidden from assignment."
                ),
            )
        )
    if state.is_synthetic_fixture:
        provenance_notes.append(
            ProvenanceNote(
                category="unverified_assumption",
                label="Synthetic Test Fixture",
                detail="This optimization run executed on a labelled synthetic test fixture war.",
            )
        )

    result_payload = {
        "war_name": state.war_name,
        "status_detail": opt_output.status_detail,
        "assignments": [a.model_dump() for a in assignments_schema],
        "unassigned_players": [u.model_dump() for u in unassigned_players_schema],
        "unassigned_targets": [u.model_dump() for u in unassigned_targets_schema],
        "baseline_comparison": baseline_schema.model_dump(),
        "provenance_notes": [n.model_dump() for n in provenance_notes],
    }

    unassigned_available_count = count_unassigned_available_targets(unassigned_targets_schema)

    run_record = OptimizationRun(
        war_id=state.war_id,
        solver_name=opt_output.solver_name,
        solver_status=opt_output.solver_status,
        require_full_target_coverage=request.require_full_target_coverage,
        total_utility=opt_output.total_utility,
        assignment_count=len(assignments_schema),
        unassigned_player_count=sum(1 for u in unassigned_players_schema if u.unused_attacks > 0),
        unassigned_target_count=unassigned_available_count,
        optimizer_execution_time_ms=opt_output.execution_time_ms,
        greedy_total_utility=comparison.greedy_total_utility,
        greedy_assignment_count=comparison.greedy_assignment_count,
        greedy_unassigned_target_count=comparison.greedy_unassigned_targets,
        greedy_execution_time_ms=comparison.greedy_execution_time_ms,
        utility_delta=comparison.utility_delta,
        outperformed_baseline=comparison.outperformed_baseline,
        result_payload_json=result_payload,
    )
    db.add(run_record)
    db.flush()

    for assignment in assignments_schema:
        db.add(
            AttackAssignment(
                optimization_run_id=run_record.id,
                war_id=state.war_id,
                player_id=assignment.player_id,
                enemy_target_id=assignment.enemy_target_id,
                player_name_snapshot=assignment.player_name,
                player_th_snapshot=assignment.player_town_hall,
                target_name_snapshot=assignment.target_name,
                target_position_snapshot=assignment.target_position,
                target_th_snapshot=assignment.target_town_hall,
                utility_score=assignment.utility_score,
                explanation_summary=assignment.explanation_summary,
                explanation_payload_json=assignment.explanation.model_dump(),
            )
        )

    db.commit()
    db.refresh(run_record)

    logger.info(
        "Completed optimization run",
        extra={
            "extra_fields": {
                "run_id": run_record.id,
                "war_id": state.war_id,
                "solver_status": run_record.solver_status,
                "total_utility": run_record.total_utility,
                "greedy_utility": run_record.greedy_total_utility,
                "assignment_count": run_record.assignment_count,
            }
        },
    )

    return OptimizerRunResponse.model_validate(
        {
            "run_id": run_record.id,
            "war_id": state.war_id,
            "war_name": state.war_name,
            "created_at": run_record.created_at,
            "solver_name": run_record.solver_name,
            "solver_status": opt_output.solver_status,
            "is_optimal": opt_output.is_optimal,
            "require_full_target_coverage": run_record.require_full_target_coverage,
            "status_detail": opt_output.status_detail,
            "total_utility": run_record.total_utility,
            "assignment_count": run_record.assignment_count,
            "unassigned_available_target_count": unassigned_available_count,
            "optimizer_execution_time_ms": run_record.optimizer_execution_time_ms,
            "model_init_time_ms": opt_output.model_init_time_ms,
            "solver_solve_time_ms": opt_output.solver_solve_time_ms,
            "timing_methodology": opt_output.timing_methodology,
            "assignments": assignments_schema,
            "unassigned_players": unassigned_players_schema,
            "unassigned_targets": unassigned_targets_schema,
            "baseline_comparison": baseline_schema,
            "provenance_notes": provenance_notes,
        }
    )


def get_real_war_evaluation(
    db: Session, *, war_id: int | None = None
) -> RealWarEvaluationResponse:
    """Return evaluation summary for the active or specified persisted war."""
    war = resolve_war(db, war_id)
    latest = (
        db.execute(
            select(OptimizationRun)
            .where(OptimizationRun.war_id == war.id)
            .order_by(OptimizationRun.id.desc())
            .limit(1)
        )
        .scalars()
        .first()
    )

    if latest is None:
        return RealWarEvaluationResponse(
            war_id=war.id,
            war_name=war.name,
            is_synthetic_fixture_war=war.is_synthetic_fixture,
            has_runs=False,
            timing_methodology_note=(
                "No optimization runs recorded for this war yet. Single-run timings exclude DB I/O and UI rendering."
            ),
            honest_explanation=(
                "Execute the War Allocation Optimizer on this war to compare OR-Tools CP-SAT "
                "against the deterministic greedy baseline."
            ),
        )

    payload = latest.result_payload_json or {}
    raw_unassigned = payload.get("unassigned_targets", [])
    if isinstance(raw_unassigned, list) and raw_unassigned:
        ortools_unassigned = count_unassigned_available_targets(raw_unassigned)
    else:
        ortools_unassigned = latest.unassigned_target_count

    delta = round(latest.total_utility - latest.greedy_total_utility, 4)
    if latest.solver_status not in ("OPTIMAL", "FEASIBLE"):
        explanation = (
            f"Solver status {latest.solver_status}: no feasible OR-Tools allocation was produced."
        )
    elif delta > 0:
        explanation = (
            "OR-Tools found a higher-utility feasible global allocation than the greedy "
            "baseline on this benchmark."
        )
    elif delta == 0:
        explanation = (
            "Both algorithms found the same total utility for this dataset. "
            "This result does not establish an optimization advantage for either algorithm."
        )
    else:
        explanation = (
            f"OR-Tools achieved {latest.total_utility:.2f} vs Greedy {latest.greedy_total_utility:.2f}."
        )

    return RealWarEvaluationResponse(
        war_id=war.id,
        war_name=war.name,
        is_synthetic_fixture_war=war.is_synthetic_fixture,
        has_runs=True,
        latest_run_id=latest.id,
        solver_name=latest.solver_name,
        solver_status=latest.solver_status,
        optimality_proven=latest.solver_status == "OPTIMAL",
        ortools_total_utility=latest.total_utility,
        greedy_total_utility=latest.greedy_total_utility,
        utility_difference=delta,
        ortools_assignment_count=latest.assignment_count,
        greedy_assignment_count=latest.greedy_assignment_count,
        ortools_unassigned_available_targets=ortools_unassigned,
        greedy_unassigned_available_targets=latest.greedy_unassigned_target_count,
        single_run_ortools_time_ms=latest.optimizer_execution_time_ms,
        single_run_greedy_time_ms=latest.greedy_execution_time_ms,
        timing_methodology_note=(
            "Single-run measurement (excludes DB loading and frontend rendering). "
            "First-call OR-Tools runs can reflect native solver initialization overhead; "
            "use the Synthetic Algorithm Benchmark for warmed multi-repetition median/average timings."
        ),
        honest_explanation=explanation,
    )


def list_optimization_history(
    db: Session, *, war_id: int | None = None, limit: int = 25
) -> list[OptimizationRun]:
    """Retrieve persisted optimization runs newest-first."""
    stmt = select(OptimizationRun)
    if war_id is not None:
        resolve_war(db, war_id)
        stmt = stmt.where(OptimizationRun.war_id == war_id)
    stmt = stmt.order_by(OptimizationRun.id.desc()).limit(limit)
    return list(db.execute(stmt).scalars().all())


def get_optimization_run(db: Session, run_id: int) -> OptimizationRun:
    """Retrieve a specific persisted optimization run."""
    run = db.get(OptimizationRun, run_id)
    if run is None:
        raise NotFoundError("OptimizationRun", run_id)
    return run
