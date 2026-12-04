"""Cross-module workflow orchestration and Module 2/3 interface contracts."""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.agents.base import SharedWarState
from app.agents.intelligence_agent import DeterministicIntelligenceProcessor
from app.schemas.intelligence import WarIntelligenceReport
from app.schemas.optimizer import OptimizerRunRequest, OptimizerRunResponse
from app.services.optimization_service import execute_and_persist_optimization
from app.services.war_service import build_shared_war_state


@dataclass(frozen=True)
class ModuleBoundaryStatus:
    """Declares readiness of ClashMind AI architectural modules."""

    module_id: str
    name: str
    implemented: bool
    status_note: str


class AttackLabContract(ABC):
    """Future Module 2 (Counterfactual Attack Lab) interface boundary — Sprint 02."""

    @abstractmethod
    def evaluate_assignment(
        self, state: SharedWarState, *, player_id: int, target_id: int
    ) -> dict[str, object]:
        """Evaluate tactical plan, red-team failure modes, and critic validation."""


class VillageProgressionContract(ABC):
    """Future Module 3 (Chief Command & Village Progression) interface boundary — Sprint 03."""

    @abstractmethod
    def recommend_upgrades(self, state: SharedWarState, *, player_id: int) -> dict[str, object]:
        """Compute progression priorities from war memory and economy state."""


def get_module_architecture_status() -> list[ModuleBoundaryStatus]:
    """Return honest implementation status for Modules 1, 2, and 3."""
    return [
        ModuleBoundaryStatus(
            module_id="module_1",
            name="War Intelligence & Allocation",
            implemented=True,
            status_note="Active in Sprint 01 (Deterministic Processor + OR-Tools CP-SAT + Greedy Baseline).",
        ),
        ModuleBoundaryStatus(
            module_id="module_2",
            name="Visual Counterfactual Attack Lab",
            implemented=True,
            status_note=(
                "Implemented in Module 2: Screenshot/Video/Live Capture, Honest Scout CV + Human Verification, "
                "Threat Intelligence, Army Config, Battle Tactician, Red Team, Critic, Deterministic Validator, "
                "Counterfactual Simulator, Annotated Attack Blueprint, and Live Raid Callouts."
            ),
        ),
        ModuleBoundaryStatus(
            module_id="module_3",
            name="Chief Command & Village Progression",
            implemented=True,
            status_note=(
                "Implemented in Module 3: Village Profile & Economy Inventory, Conflict-Free Builder/Lab/Hero "
                "Scheduler, Owned-Only Magic Item Advisor, 7-Day Blueprint, 9-Category Memory Agent Archive, "
                "and Chief Reviewer Cross-Module Governance spanning Modules 1, 2, and 3."
            ),
        ),
    ]


def run_intelligence_assessment(db: Session, war_id: int | None = None) -> WarIntelligenceReport:
    """Execute Module 1 Deterministic Intelligence Processor on the shared war state."""
    state = build_shared_war_state(db, war_id)
    processor = DeterministicIntelligenceProcessor()
    return processor.analyze(state)


def run_war_allocation_workflow(db: Session, request: OptimizerRunRequest) -> OptimizerRunResponse:
    """Execute full Module 1 War Allocation pipeline with persistence."""
    return execute_and_persist_optimization(db, request)
