"""Tests for the Deterministic War Intelligence Processing Service and Gemini boundary."""

from datetime import datetime, timezone

import pytest

from app.agents.base import (
    AssessmentSnapshot,
    EnemyTargetSnapshot,
    SharedWarState,
    UnconfiguredGeminiAdapter,
    WarPlayerSnapshot,
)
from app.agents.intelligence_agent import DeterministicIntelligenceProcessor


def test_deterministic_intelligence_processor_identifies_gaps() -> None:
    state = SharedWarState(
        war_id=1,
        war_name="SYNTH_Intel_Test",
        clan_name="SYNTH_Allied",
        opponent_name="SYNTH_Enemy",
        team_size=5,
        status="active",
        is_synthetic_fixture=True,
        players=[
            WarPlayerSnapshot(id=1, name="SYNTH_P1", player_tag=None, town_hall=17, remaining_attacks=2, notes=None),
            WarPlayerSnapshot(id=2, name="SYNTH_P2", player_tag=None, town_hall=15, remaining_attacks=1, notes="Hybrid"),
        ],
        targets=[
            EnemyTargetSnapshot(
                id=10, map_position=1, name="SYNTH_T1", town_hall=17,
                is_available=True, attack_capacity=1, stars_earned=0, destruction_pct=0.0, base_notes=None
            ),
            EnemyTargetSnapshot(
                id=11, map_position=2, name="SYNTH_T2", town_hall=16,
                is_available=True, attack_capacity=1, stars_earned=0, destruction_pct=0.0, base_notes="Ring"
            ),
            EnemyTargetSnapshot(
                id=12, map_position=3, name="SYNTH_T3", town_hall=14,
                is_available=False, attack_capacity=1, stars_earned=3, destruction_pct=100.0, base_notes="3-starred"
            ),
        ],
        assessments=[
            AssessmentSnapshot(
                id=100, player_id=1, enemy_target_id=10, utility_score=90.0,
                is_eligible=True, eligibility_reason="SYNTH", confidence_label="synthetic",
                verified_by="Test", notes=None
            ),
            AssessmentSnapshot(
                id=101, player_id=2, enemy_target_id=10, utility_score=30.0,
                is_eligible=False, eligibility_reason="Blocked", confidence_label="synthetic",
                verified_by="Test", notes=None
            ),
        ],
        captured_at=datetime.now(timezone.utc),
    )

    processor = DeterministicIntelligenceProcessor(gemini_api_key="")
    report = processor.analyze(state)

    assert report.processor_mode == "deterministic"
    assert report.gemini_adapter_status == "not_configured_sprint_01_deterministic_only"
    assert report.total_players == 2
    assert report.total_remaining_attacks == 3
    assert report.available_targets == 2
    assert report.unavailable_targets == 1
    # 2 active players * 2 available targets = 4 possible pairs; only 2 assessed -> 50%
    assert report.total_possible_active_pairs == 4
    assert report.assessed_active_pairs == 2
    assert report.assessment_coverage_pct == 50.0
    # P2 has 0 eligible targets; T2 has 0 eligible players
    assert "SYNTH_P2" in report.players_with_zero_eligible_targets
    assert "#2 SYNTH_T2" in report.targets_with_zero_eligible_players
    assert len(report.missing_assessments) == 2


def test_unconfigured_gemini_adapter_does_not_fabricate() -> None:
    adapter = UnconfiguredGeminiAdapter("")
    assert adapter.is_configured() is False
    with pytest.raises(NotImplementedError):
        adapter.generate_structured_insight("test", context_json="{}")
