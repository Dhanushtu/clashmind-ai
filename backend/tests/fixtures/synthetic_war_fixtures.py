"""SYNTHETIC TEST FIXTURES ONLY — never represents live Clash of Clans gameplay data."""

from app.optimization.contracts import (
    OptimizerAssessmentInput,
    OptimizerInput,
    OptimizerPlayerInput,
    OptimizerTargetInput,
)


def build_synthetic_optimizer_advantage_input() -> OptimizerInput:
    """SYNTHETIC_TEST_FIXTURE: 2-player 2-target scenario where OR-Tools beats Greedy.

    - Player 1 (1 attack): Target 1 = 90.0, Target 2 = 85.0
    - Player 2 (1 attack): Target 1 = 80.0, Target 2 = ineligible (or 10.0)
    Greedy picks (P1 -> T1 = 90) leaving P2 with no eligible target -> total 90.0.
    Optimal OR-Tools picks (P1 -> T2 = 85) + (P2 -> T1 = 80) -> total 165.0.
    """
    players = [
        OptimizerPlayerInput(player_id=1, name="SYNTH_Alpha", town_hall=17, remaining_attacks=1),
        OptimizerPlayerInput(player_id=2, name="SYNTH_Bravo", town_hall=16, remaining_attacks=1),
    ]
    targets = [
        OptimizerTargetInput(target_id=10, map_position=1, name="SYNTH_Base1", town_hall=17, is_available=True, attack_capacity=1),
        OptimizerTargetInput(target_id=20, map_position=2, name="SYNTH_Base2", town_hall=16, is_available=True, attack_capacity=1),
    ]
    assessments = [
        OptimizerAssessmentInput(player_id=1, target_id=10, utility_score=90.0, is_eligible=True, eligibility_reason="SYNTHETIC_TEST_FIXTURE"),
        OptimizerAssessmentInput(player_id=1, target_id=20, utility_score=85.0, is_eligible=True, eligibility_reason="SYNTHETIC_TEST_FIXTURE"),
        OptimizerAssessmentInput(player_id=2, target_id=10, utility_score=80.0, is_eligible=True, eligibility_reason="SYNTHETIC_TEST_FIXTURE"),
        OptimizerAssessmentInput(player_id=2, target_id=20, utility_score=50.0, is_eligible=False, eligibility_reason="SYNTHETIC_TEST_FIXTURE: Blocked"),
    ]
    return OptimizerInput(players=players, targets=targets, assessments=assessments)
