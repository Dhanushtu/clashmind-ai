"""Shared agent interface and unified war state contract across Modules 1, 2, and 3."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Generic, Literal, TypeVar

TReport = TypeVar("TReport")


@dataclass(frozen=True)
class WarPlayerSnapshot:
    """Immutable snapshot of a war player inside the shared war state."""

    id: int
    name: str
    player_tag: str | None
    town_hall: int
    remaining_attacks: int
    notes: str | None


@dataclass(frozen=True)
class EnemyTargetSnapshot:
    """Immutable snapshot of an enemy base target inside the shared war state."""

    id: int
    map_position: int
    name: str
    town_hall: int
    is_available: bool
    attack_capacity: int
    stars_earned: int
    destruction_pct: float
    base_notes: str | None


@dataclass(frozen=True)
class AssessmentSnapshot:
    """Immutable snapshot of a verified compatibility assessment."""

    id: int
    player_id: int
    enemy_target_id: int
    utility_score: float
    is_eligible: bool
    eligibility_reason: str | None
    confidence_label: str | None
    verified_by: str | None
    notes: str | None


@dataclass(frozen=True)
class SharedWarState:
    """Unified read-only war snapshot shared across ClashMind AI modules.

    Module 1 (War Intelligence & Allocation) populates and consumes this snapshot.
    Future Module 2 (Counterfactual Attack Lab) and Module 3 (Chief Command &
    Village Progression) will attach tactical critiques and progression memory via
    this same shared war context.
    """

    war_id: int
    war_name: str
    clan_name: str
    opponent_name: str
    team_size: int
    status: str
    is_synthetic_fixture: bool
    players: list[WarPlayerSnapshot] = field(default_factory=list)
    targets: list[EnemyTargetSnapshot] = field(default_factory=list)
    assessments: list[AssessmentSnapshot] = field(default_factory=list)
    captured_at: datetime | None = None


@dataclass(frozen=True)
class AgentDescriptor:
    """Metadata disclosing whether a component is deterministic or LLM-assisted."""

    name: str
    module: str
    mode: Literal["deterministic", "llm_assisted"]
    model_provider: str | None
    description: str


class BaseWarAgent(ABC, Generic[TReport]):
    """Abstract contract implemented by Module 1-3 intelligence and reasoning agents."""

    @property
    @abstractmethod
    def descriptor(self) -> AgentDescriptor:
        """Describe the agent's identity, module, and execution mode."""

    @abstractmethod
    def analyze(self, state: SharedWarState) -> TReport:
        """Process the shared war state and produce a structured report."""


class GeminiReasoningInterface(ABC):
    """Clean interface boundary for future Gemini-powered agent augmentation (Sprint 02+).

    Sprint 01 explicitly avoids fabricating LLM reasoning or calling unconfigured
    external models. Concrete Gemini adapters will implement this interface once
    Module 2 / Module 3 reasoning tasks are enabled.
    """

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True only when a real Gemini API credential is configured."""

    @abstractmethod
    def generate_structured_insight(self, prompt: str, *, context_json: str) -> dict[str, object]:
        """Generate structured reasoning output from Gemini."""


class UnconfiguredGeminiAdapter(GeminiReasoningInterface):
    """Explicit placeholder adapter reporting unconfigured status without mocking output."""

    def __init__(self, api_key: str = "") -> None:
        self._api_key = api_key.strip()

    def is_configured(self) -> bool:
        return bool(self._api_key)

    @property
    def status_label(self) -> str:
        if self._api_key:
            return "configured_unused_in_sprint_01_deterministic_mode"
        return "not_configured_sprint_01_deterministic_only"

    def generate_structured_insight(self, prompt: str, *, context_json: str) -> dict[str, object]:
        raise NotImplementedError(
            "Gemini reasoning adapter is deferred to Sprint 02+ (Module 2/3). "
            "Sprint 01 Intelligence Processor executes purely deterministic validation."
        )
