/**
 * Module 2 — Visual Counterfactual Attack Lab Contract & Boundary.
 *
 * Implemented with real Visual Input (Screenshot, Video, WebSocket Screen Share),
 * Scout Agent CV + Human Verification, Threat Intelligence, Army Config,
 * Battle Tactician, Red Team, Critic, Deterministic Validator, Counterfactual Simulator,
 * Interactive Attack Blueprint, and Live Advisory Raid Callouts.
 */

export interface AttackLabAssignmentInput {
  warId: number;
  optimizationRunId: number;
  playerId: number;
  enemyTargetId: number;
  utilityScore: number;
}

export interface AttackLabContractStatus {
  moduleId: 'module_2';
  name: 'Visual Counterfactual Attack Lab';
  implemented: true;
  plannedAgents: readonly [
    'Scout Agent',
    'Threat Intelligence Engine',
    'Battle Tactician Agent',
    'Red Team Agent',
    'Critic Agent',
    'Strategy Validator',
  ];
}

export const MODULE_2_CONTRACT: AttackLabContractStatus = {
  moduleId: 'module_2',
  name: 'Visual Counterfactual Attack Lab',
  implemented: true,
  plannedAgents: [
    'Scout Agent',
    'Threat Intelligence Engine',
    'Battle Tactician Agent',
    'Red Team Agent',
    'Critic Agent',
    'Strategy Validator',
  ],
};
