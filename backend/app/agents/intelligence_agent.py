"""Deterministic War Intelligence Data-Processing Service for Module 1."""

from collections import Counter
from datetime import datetime, timezone

from app.agents.base import (
    AgentDescriptor,
    BaseWarAgent,
    SharedWarState,
    UnconfiguredGeminiAdapter,
)
from app.core.config import get_settings
from app.schemas.common import ProvenanceNote
from app.schemas.intelligence import (
    MissingPairSummary,
    PlayerReadinessSummary,
    TargetReadinessSummary,
    WarIntelligenceReport,
)


class DeterministicIntelligenceProcessor(BaseWarAgent[WarIntelligenceReport]):
    """Deterministic War Intelligence processor (non-LLM).

    Organizes verified player rosters, enemy targets, remaining attacks,
    target availability, and compatibility assessments, and identifies missing
    information without inventing capabilities or enemy base properties.
    """

    def __init__(self, gemini_api_key: str | None = None) -> None:
        key = gemini_api_key if gemini_api_key is not None else get_settings().gemini_api_key
        self._gemini_adapter = UnconfiguredGeminiAdapter(api_key=key)

    @property
    def descriptor(self) -> AgentDescriptor:
        return AgentDescriptor(
            name="DeterministicIntelligenceProcessor",
            module="module_1_war_intelligence",
            mode="deterministic",
            model_provider=None,
            description=(
                "Deterministic data-processing service that audits verified player/target "
                "rosters, validates Town Hall coverage, tracks remaining attacks, and "
                "surfaces missing compatibility assessments."
            ),
        )

    def analyze(self, state: SharedWarState) -> WarIntelligenceReport:
        """Produce a structured intelligence report strictly from verified state."""
        players = sorted(state.players, key=lambda p: (-p.town_hall, p.id))
        targets = sorted(state.targets, key=lambda t: t.map_position)

        active_players = [p for p in players if p.remaining_attacks > 0]
        available_targets = [t for t in targets if t.is_available and t.attack_capacity > 0]
        unavailable_targets = [t for t in targets if not (t.is_available and t.attack_capacity > 0)]

        total_remaining_attacks = sum(p.remaining_attacks for p in players)
        total_target_slots = sum(t.attack_capacity for t in available_targets)
        capacity_balance = total_remaining_attacks - total_target_slots

        if total_remaining_attacks == 0 and total_target_slots == 0:
            capacity_status = "empty_roster"
        elif capacity_balance > 0:
            capacity_status = "attack_surplus"
        elif capacity_balance == 0:
            capacity_status = "balanced"
        else:
            capacity_status = "attack_deficit"

        player_th_counter = Counter(f"TH{p.town_hall}" for p in players)
        target_th_counter = Counter(f"TH{t.town_hall}" for t in targets)

        assessment_map = {(a.player_id, a.enemy_target_id): a for a in state.assessments}

        active_pair_count = len(active_players) * len(available_targets)
        assessed_active_pairs = 0
        eligible_active_pairs = 0
        ineligible_active_pairs = 0
        missing_pairs: list[MissingPairSummary] = []

        for player in active_players:
            for target in available_targets:
                assessment = assessment_map.get((player.id, target.id))
                if assessment is None:
                    missing_pairs.append(
                        MissingPairSummary(
                            player_id=player.id,
                            player_name=player.name,
                            player_town_hall=player.town_hall,
                            enemy_target_id=target.id,
                            target_position=target.map_position,
                            target_name=target.name,
                            target_town_hall=target.town_hall,
                        )
                    )
                else:
                    assessed_active_pairs += 1
                    if assessment.is_eligible:
                        eligible_active_pairs += 1
                    else:
                        ineligible_active_pairs += 1

        coverage_pct = (
            round((assessed_active_pairs / active_pair_count) * 100.0, 2)
            if active_pair_count > 0
            else 0.0
        )

        players_zero_eligible: list[str] = []
        player_summaries: list[PlayerReadinessSummary] = []
        for player in players:
            p_assessments = [
                assessment_map[(player.id, t.id)]
                for t in available_targets
                if (player.id, t.id) in assessment_map
            ]
            eligible_count = sum(1 for a in p_assessments if a.is_eligible)
            has_missing_notes = not bool(player.notes and player.notes.strip())

            if player.remaining_attacks == 0:
                p_status = "exhausted"
            elif eligible_count == 0:
                p_status = "blocked_no_eligible_targets"
                players_zero_eligible.append(player.name)
            elif len(p_assessments) < len(available_targets):
                p_status = "partial_assessments"
            else:
                p_status = "ready"

            player_summaries.append(
                PlayerReadinessSummary(
                    player_id=player.id,
                    player_name=player.name,
                    town_hall=player.town_hall,
                    remaining_attacks=player.remaining_attacks,
                    assessed_target_count=len(p_assessments),
                    eligible_target_count=eligible_count,
                    has_missing_notes=has_missing_notes,
                    status=p_status,
                )
            )

        targets_zero_eligible: list[str] = []
        target_summaries: list[TargetReadinessSummary] = []
        for target in targets:
            t_assessments = [
                assessment_map[(p.id, target.id)]
                for p in active_players
                if (p.id, target.id) in assessment_map
            ]
            eligible_count = sum(1 for a in t_assessments if a.is_eligible)
            has_missing_scout = not bool(target.base_notes and target.base_notes.strip())

            if not target.is_available or target.attack_capacity == 0:
                t_status = "unavailable"
            elif eligible_count == 0:
                t_status = "uncovered_no_eligible_attackers"
                targets_zero_eligible.append(f"#{target.map_position} {target.name}")
            elif len(t_assessments) < len(active_players):
                t_status = "partial_assessments"
            else:
                t_status = "assessed"

            target_summaries.append(
                TargetReadinessSummary(
                    enemy_target_id=target.id,
                    map_position=target.map_position,
                    target_name=target.name,
                    town_hall=target.town_hall,
                    is_available=target.is_available,
                    attack_capacity=target.attack_capacity,
                    assessed_player_count=len(t_assessments),
                    eligible_player_count=eligible_count,
                    has_missing_scout_notes=has_missing_scout,
                    status=t_status,
                )
            )

        missing_flags: list[str] = []
        if not players:
            missing_flags.append("No allied players registered in active war roster.")
        if not targets:
            missing_flags.append("No enemy targets registered in active war.")
        if active_players and available_targets and missing_pairs:
            missing_flags.append(
                f"{len(missing_pairs)} of {active_pair_count} active (player, target) pairs "
                "lack verified compatibility assessments."
            )
        if players_zero_eligible:
            missing_flags.append(
                "Active attackers with zero eligible targets: " + ", ".join(players_zero_eligible)
            )
        if targets_zero_eligible:
            missing_flags.append(
                "Available targets with zero eligible attackers: " + ", ".join(targets_zero_eligible)
            )
        if capacity_status == "attack_deficit":
            missing_flags.append(
                f"Attack deficit: {total_remaining_attacks} remaining attacks for "
                f"{total_target_slots} available target slots."
            )

        provenance_notes: list[ProvenanceNote] = [
            ProvenanceNote(
                category="verified_input",
                label="Roster & Target Inputs",
                detail=(
                    f"{len(players)} players ({total_remaining_attacks} remaining attacks) and "
                    f"{len(targets)} enemy targets ({len(available_targets)} available, "
                    f"{total_target_slots} attack slots) loaded from SQLite."
                ),
            ),
            ProvenanceNote(
                category="derived_calculation",
                label="Deterministic Matrix Coverage",
                detail=(
                    f"Assessed {assessed_active_pairs}/{active_pair_count} active pairs "
                    f"({coverage_pct}% coverage; {eligible_active_pairs} eligible, "
                    f"{ineligible_active_pairs} explicitly ineligible)."
                ),
            ),
        ]
        if missing_flags:
            provenance_notes.append(
                ProvenanceNote(
                    category="missing_information",
                    label="Identified Intelligence Gaps",
                    detail=" | ".join(missing_flags),
                )
            )
        if any(t.attack_capacity > 1 for t in available_targets):
            provenance_notes.append(
                ProvenanceNote(
                    category="unverified_assumption",
                    label="Multi-Attack Cleanup Capacity",
                    detail=(
                        "One or more targets have attack_capacity > 1; utility scores for "
                        "second hits are assumed additive by the linear allocation model."
                    ),
                )
            )
        if state.is_synthetic_fixture:
            provenance_notes.append(
                ProvenanceNote(
                    category="unverified_assumption",
                    label="Synthetic Fixture War",
                    detail=(
                        "Active war is flagged as a SYNTHETIC TEST FIXTURE — "
                        "not live Clash of Clans gameplay data."
                    ),
                )
            )

        return WarIntelligenceReport(
            war_id=state.war_id,
            war_name=state.war_name,
            generated_at=datetime.now(timezone.utc),
            processor_name=self.descriptor.name,
            processor_mode=self.descriptor.mode,
            processor_disclosure=(
                "Deterministic intelligence processing service (non-LLM). Evaluates verified "
                "inputs only; never fabricates player capabilities, base layouts, or scores."
            ),
            gemini_adapter_status=self._gemini_adapter.status_label,
            total_players=len(players),
            active_attackers=len(active_players),
            total_remaining_attacks=total_remaining_attacks,
            player_town_hall_distribution=dict(sorted(player_th_counter.items())),
            total_targets=len(targets),
            available_targets=len(available_targets),
            unavailable_targets=len(unavailable_targets),
            total_target_attack_slots=total_target_slots,
            target_town_hall_distribution=dict(sorted(target_th_counter.items())),
            attack_capacity_balance=capacity_balance,
            capacity_status=capacity_status,
            total_possible_active_pairs=active_pair_count,
            assessed_active_pairs=assessed_active_pairs,
            eligible_active_pairs=eligible_active_pairs,
            ineligible_active_pairs=ineligible_active_pairs,
            assessment_coverage_pct=coverage_pct,
            players_with_zero_eligible_targets=players_zero_eligible,
            targets_with_zero_eligible_players=targets_zero_eligible,
            missing_assessments=missing_pairs,
            missing_information_flags=missing_flags,
            player_summaries=player_summaries,
            target_summaries=target_summaries,
            provenance_notes=provenance_notes,
        )
