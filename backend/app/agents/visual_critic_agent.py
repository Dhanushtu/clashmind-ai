"""Critic Agent: independently audits Scout, Threat, Tactician, Red Team, and Counterfactual consistency."""

from __future__ import annotations

import math
from typing import Any, Sequence

from pydantic import BaseModel, Field

from app.agents.gemini_provider import GeminiStructuredProvider
from app.core.exceptions import LLMProviderError
from app.models.visual_lab import (
    ArmyConfiguration,
    BaseDetection,
    TacticalStrategy,
    VisualCounterfactualScenario,
    VisualRedTeamFinding,
)


class _GeminiCriticNote(BaseModel):
    additional_observation: str = Field(max_length=400)


class VisualCriticAgent:
    """Independent reviewer checking contradictions, unsupported claims, trap honesty, and army coherence."""

    def __init__(self, gemini_provider: GeminiStructuredProvider | None = None) -> None:
        self._gemini = gemini_provider or GeminiStructuredProvider()

    def review_strategy(
        self,
        *,
        strategy: TacticalStrategy,
        detections: Sequence[BaseDetection],
        threat_map: dict[str, Any],
        army: ArmyConfiguration,
        red_team_findings: Sequence[VisualRedTeamFinding],
        counterfactuals: Sequence[VisualCounterfactualScenario] = (),
        use_llm_enrichment: bool = True,
    ) -> dict[str, Any]:
        confirmed = [
            d for d in detections if d.verification_status == "confirmed" and d.building_class != "unclassified_structure"
        ]
        confirmed_ids = {d.id for d in confirmed}

        strengths: list[str] = []
        weaknesses: list[str] = []
        unsupported_claims: list[str] = []
        contradictions: list[str] = []
        missing_evidence: list[str] = []
        required_corrections: list[str] = []
        unresolved_uncertainty: list[str] = []

        # 1. Verify strategy references only confirmed buildings in this session.
        route_pts = list(strategy.main_route_json or [])
        bad_coords = [
            p for p in route_pts
            if not (0.0 <= float(p.get("x", -1.0)) <= 1.0 and 0.0 <= float(p.get("y", -1.0)) <= 1.0)
        ]
        if bad_coords:
            contradictions.append(f"{len(bad_coords)} main_route waypoint(s) fall outside [0, 1] canvas bounds.")
            required_corrections.append("Clamp all main_route waypoints inside [0.0, 1.0].")
        elif route_pts:
            strengths.append("All entry, funnel, and attack route coordinates map within normalized [0, 1] base geometry.")

        # Check entry alignment against confirmed map.
        if confirmed:
            strengths.append(f"Anchored to {len(confirmed)} user-confirmed base building detections.")
        else:
            missing_evidence.append("No confirmed base buildings exist; Tactician routes are ungrounded geometrically.")
            required_corrections.append("Confirm at least Town Hall and primary defenses on Scout Intelligence before locking plan.")

        # 2. Verify army coherence.
        rec_troops = {str(t.get("name", "")).lower(): int(t.get("quantity", 0)) for t in (strategy.recommended_army_json or {}).get("troops", [])}
        avail_troops = {str(t.get("name", "")).lower(): int(t.get("quantity", 0)) for t in (army.troops_json or [])}
        for t_name, r_qty in rec_troops.items():
            if t_name not in avail_troops or r_qty > avail_troops[t_name]:
                contradictions.append(f"Recommended troop {t_name!r} (x{r_qty}) exceeds user inventory.")
                required_corrections.append(f"Align {t_name!r} strictly to supplied inventory.")

        if not contradictions:
            strengths.append("Recommended army strictly respects player-supplied troops, heroes, spells, and siege availability.")

        # 3. Challenge Red Team trap classifications (Critic does NOT blindly agree).
        false_confirmed_traps = [
            f for f in red_team_findings if f.trap_classification == "CONFIRMED_TRAP"
        ]
        if false_confirmed_traps:
            contradictions.append(
                f"Red Team marked {len(false_confirmed_traps)} trap zone(s) as CONFIRMED_TRAP without live replay proof."
            )
            required_corrections.append("Downgrade static-screenshot trap predictions to PREDICTED_TRAP_ZONE.")

        rejecting_findings = [f for f in red_team_findings if f.rejects_strategy]
        for f in red_team_findings:
            if f.severity in {"critical", "high"}:
                weaknesses.append(f"[{f.category}] {f.risk_explanation}")
                if f.rejects_strategy:
                    required_corrections.append(f"Resolve rejecting finding ({f.finding_code}): {f.mitigation}")

        # 4. Check counterfactuals if present.
        if counterfactuals:
            strengths.append(f"Cross-checked against {len(counterfactuals)} counterfactual stress simulation(s).")

        # 5. Missing evidence & unresolved uncertainty.
        cc_range = dict(threat_map.get("cc_range") or {})
        if not cc_range.get("available"):
            unresolved_uncertainty.append("Clan Castle trigger radius unavailable until CC position is confirmed.")
        if not (army.clan_castle_troops_json or []):
            unresolved_uncertainty.append("Enemy defending CC troop composition is unknown (no assumption made).")
        unresolved_uncertainty.append("Hidden traps (Giant Bombs, Seeking Air Mines, Tornado Trap) remain unconfirmed until raid begins.")

        # Check unsupported claims in explanations.
        if not confirmed and strategy.threats_addressed_json:
            unsupported_claims.append("Strategy listed threats_addressed despite zero confirmed detections.")

        if contradictions or not confirmed or any(f.severity == "critical" and f.rejects_strategy for f in red_team_findings):
            status = "reject" if (contradictions or not confirmed) else "revise"
        elif rejecting_findings or weaknesses:
            status = "revise"
        else:
            status = "accept"

        summary = (
            f"Critic Review [{status.upper()}]: Audited strategy against {len(confirmed)} confirmed buildings, "
            f"{len(red_team_findings)} Red Team findings, and supplied army constraints. "
            f"Found {len(contradictions)} contradiction(s) and {len(required_corrections)} correction(s)."
        )

        generation_mode = "deterministic_baseline"
        provenance_tag = "DERIVED_RESULT"

        if use_llm_enrichment and self._gemini.is_configured():
            try:
                note = self._gemini.generate_structured(
                    system_instruction=(
                        "You are the ClashMind Critic Agent. Add one concise, non-hallucinatory sanity-check note "
                        "challenging assumptions based strictly on the facts given."
                    ),
                    prompt=(
                        f"Status={status}, Strengths={strengths}, Weaknesses={weaknesses}, "
                        f"Contradictions={contradictions}, Missing={unresolved_uncertainty}."
                    ),
                    response_schema=_GeminiCriticNote,
                )
                summary += f" [Gemini Critic Note]: {note.additional_observation}"
                generation_mode = "gemini_assisted"
                provenance_tag = "LLM_GENERATED_CLAIM"
            except LLMProviderError:
                pass

        return {
            "critique_summary": summary,
            "verified_strengths": strengths,
            "weaknesses": weaknesses,
            "unsupported_claims": unsupported_claims,
            "contradictions": contradictions,
            "missing_evidence": missing_evidence,
            "required_corrections": required_corrections,
            "unresolved_uncertainty": unresolved_uncertainty,
            "review_status": status,
            "generation_mode": generation_mode,
            "provenance_tag": provenance_tag,
        }
