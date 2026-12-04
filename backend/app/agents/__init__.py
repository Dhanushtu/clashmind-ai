"""War Intelligence and future Agent interfaces."""

from app.agents.base import (
    AgentDescriptor,
    AssessmentSnapshot,
    BaseWarAgent,
    EnemyTargetSnapshot,
    GeminiReasoningInterface,
    SharedWarState,
    UnconfiguredGeminiAdapter,
    WarPlayerSnapshot,
)
from app.agents.intelligence_agent import DeterministicIntelligenceProcessor

__all__ = [
    "AgentDescriptor",
    "AssessmentSnapshot",
    "BaseWarAgent",
    "DeterministicIntelligenceProcessor",
    "EnemyTargetSnapshot",
    "GeminiReasoningInterface",
    "SharedWarState",
    "UnconfiguredGeminiAdapter",
    "WarPlayerSnapshot",
]
