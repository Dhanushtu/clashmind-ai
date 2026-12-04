# ClashMind AI — System Architecture

## Overview

ClashMind AI is a multi-module Clash of Clans War Room platform built around one shared SQLite database, typed Pydantic/TypeScript contracts, and unified War / Visual Session state.

Modules 1 and 2 are implemented cleanly side-by-side, while Module 3 retains its explicit contract boundary without fake agent implementations:

```
┌───────────────────────────────────────────────────────────────────────────┐
│ React + TypeScript + Tailwind War Command Center (127.0.0.1:3000)        │
│ 7 Module 1 Screens  |  9 Module 2 Visual Lab Screens | Vite /api (+ws)   │
└───────────────────────────────┬───────────────────────────────────────────┘
                                │ HTTP / JSON + WebSocket (/api/v1)
┌───────────────────────────────▼───────────────────────────────────────────┐
│ FastAPI Backend (127.0.0.1:8001)                                          │
│                                                                           │
│  ┌─────────────────────────────────────────────────────────────────────┐  │
│  │ Module 1 — War Intelligence & Allocation (IMPLEMENTED)              │  │
│  │  • DeterministicIntelligenceProcessor (non-LLM data audit)          │  │
│  │  • WarAllocationOptimizer (Google OR-Tools CP-SAT binary solver)    │  │
│  │  • GreedyBaselineComparator & Explainable War Allocation Engine     │  │
│  └─────────────────────────────────────────────────────────────────────┘  │
│                                                                           │
│  ┌─────────────────────────────────────────────────────────────────────┐  │
│  │ Module 2 — Visual Counterfactual Attack Lab (IMPLEMENTED)           │  │
│  │  • LocalVisualStorage (safe UUID storage + Pillow/OpenCV decode)    │  │
│  │  • HonestOpenCVScoutDetector + ONNX pluggable detector interface    │  │
│  │  • ThreatIntelligenceEngine (`coc_home_village_2026.1` parameters)  │  │
│  │  • BattleTacticianAgent + optional GeminiStructuredProvider         │  │
│  │  • VisualRedTeamAgent (`PREDICTED_TRAP_ZONE`, no fake traps)        │  │
│  │  • VisualCriticAgent + VisualStrategyValidator (non-LLM hard gate)  │  │
│  │  • VisualCounterfactualEngine (8 perturbation scenarios)            │  │
│  │  • AttackBlueprintBuilder & LiveCalloutEngine (WebSocket + dHash)   │  │
│  └─────────────────────────────────────────────────────────────────────┘  │
│                                                                           │
│  ┌─────────────────────────────────────────────────────────────────────┐  │
│  │ Module 3 Boundary (CONTRACT ONLY — NO FAKE AGENTS)                  │  │
│  │  • VillageProgressionContract (Economy/Memory/ChiefReviewer)        │  │
│  └─────────────────────────────────────────────────────────────────────┘  │
│                               │                                           │
│  ┌────────────────────────────▼────────────────────────────────────────┐  │
│  │ SQLAlchemy 2.0 + SQLite (PRAGMA foreign_keys=ON, WAL mode)          │  │
│  │ Module 1 Tables + Module 2 Visual Lab Tables + schema_migrations    │  │
│  └─────────────────────────────────────────────────────────────────────┘  │
└───────────────────────────────────────────────────────────────────────────┘
```

## Mathematical Formulation (OR-Tools CP-SAT)

- **Decision Variables**: Binary `x[i, j] ∈ {0, 1}` created only for verified eligible pairs `(player_i, target_j)` where `player_i.remaining_attacks > 0` and `target_j.is_available` with `target_j.attack_capacity > 0`.
- **Utility Scaling**: `utility_score ∈ [0.0, 100.0]` is scaled by `10_000` into exact integer weights for CP-SAT.
- **Objective**: Maximize `SUM(x[i, j] * U[i, j])`.
- **Constraints**:
  1. `SUM_j x[i, j] <= remaining_attacks[i]` (player attack capacity)
  2. `SUM_i x[i, j] <= attack_capacity[j]` (target slot capacity; default 1)
  3. `x[i, j]` omitted/forbidden when unassessed, `is_eligible == False`, or `not is_available`
  4. Binary variable per unique `(i, j)` guarantees no duplicate assignments
  5. Optional strict coverage (`require_full_target_coverage=True`): `SUM_i x[i, j] >= 1` for every available target (`INFEASIBLE` proven by CP-SAT when impossible).

## Provenance Separation

Every intelligence report and assignment explanation strictly separates:
- **Verified Input**: Persisted player TH, remaining attacks, target slots, and verified compatibility scores.
- **Derived Calculation**: Coverage metrics, CP-SAT weights, capacity utilization, and baseline deltas.
- **Missing Information**: Unassessed `(player, target)` pairs, zero-eligible blockers, and missing scout/hero notes.
- **Unverified Assumption**: Synthetic fixture indicators, multi-hit cleanup additivity assumptions, and missing verifier attribution.
