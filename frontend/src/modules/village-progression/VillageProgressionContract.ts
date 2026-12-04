/**
 * Module 3 — Chief Command & Village Progression (Sprint 03+ Contract Boundary).
 *
 * No fake agent implementations exist in Sprint 01.
 * Future Economy, Memory, and Chief Reviewer agents will read the same shared
 * War & Player database state built in Sprint 01.
 */

export interface VillageProgressionSharedInput {
  warId: number;
  playerId: number;
  townHall: number;
}

export interface VillageProgressionContractStatus {
  moduleId: 'module_3';
  name: 'Chief Command & Village Progression';
  implemented: false;
  plannedAgents: readonly ['Economy Agent', 'Memory Agent', 'Chief Reviewer'];
}

export const MODULE_3_CONTRACT: VillageProgressionContractStatus = {
  moduleId: 'module_3',
  name: 'Chief Command & Village Progression',
  implemented: false,
  plannedAgents: ['Economy Agent', 'Memory Agent', 'Chief Reviewer'],
};
