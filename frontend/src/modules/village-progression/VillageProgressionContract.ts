/**
 * Module 3 — Chief Command & Village Progression (Active Sprint 03 Contract).
 *
 * Economy Agent, Memory Agent, and Chief Reviewer now read persisted SQLite
 * Village Profiles, Upgrade Queues, Memory Archives, Module 1 War Intelligence,
 * and Module 2 Visual Counterfactual Attack Lab records via /api/v1/village-progression.
 */

export interface VillageProgressionSharedInput {
  warId: number;
  playerId: number;
  townHall: number;
}

export interface VillageProgressionContractStatus {
  moduleId: 'module_3';
  name: 'Chief Command & Village Progression';
  implemented: true;
  plannedAgents: readonly ['Economy Agent', 'Memory Agent', 'Chief Reviewer'];
}

export const MODULE_3_CONTRACT: VillageProgressionContractStatus = {
  moduleId: 'module_3',
  name: 'Chief Command & Village Progression',
  implemented: true,
  plannedAgents: ['Economy Agent', 'Memory Agent', 'Chief Reviewer'],
};
