/**
 * Strict TypeScript domain contracts matching ClashMind AI FastAPI v1 schemas.
 */

export type ProvenanceKind =
  | 'verified_input'
  | 'derived_calculation'
  | 'missing_information'
  | 'unverified_assumption';

export type SolverStatus =
  | 'OPTIMAL'
  | 'FEASIBLE'
  | 'INFEASIBLE'
  | 'NO_ELIGIBLE_ASSIGNMENTS'
  | 'MODEL_INVALID'
  | 'UNKNOWN'
  | 'ERROR';

export interface ProvenanceNote {
  category: ProvenanceKind;
  label: string;
  detail: string;
  source: string;
}

export interface HealthResponse {
  status: 'healthy' | 'degraded';
  app_name: string;
  version: string;
  environment: string;
  database_connected: boolean;
  database_dialect: string;
  schema_version: string | null;
  active_war_id: number | null;
}

export interface War {
  id: number;
  name: string;
  clan_name: string;
  opponent_name: string;
  team_size: number;
  status: string;
  is_synthetic_fixture: boolean;
  created_at: string;
  updated_at: string;
}

export interface WarCreateInput {
  name: string;
  clan_name?: string;
  opponent_name?: string;
  team_size?: number;
  status?: string;
}

export interface Player {
  id: number;
  war_id: number;
  name: string;
  player_tag: string | null;
  town_hall: number;
  remaining_attacks: number;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface PlayerCreateInput {
  war_id?: number;
  name: string;
  player_tag?: string | null;
  town_hall: number;
  remaining_attacks: number;
  notes?: string | null;
}

export interface PlayerUpdateInput {
  name?: string;
  player_tag?: string | null;
  town_hall?: number;
  remaining_attacks?: number;
  notes?: string | null;
}

export interface EnemyTarget {
  id: number;
  war_id: number;
  map_position: number;
  name: string;
  town_hall: number;
  is_available: boolean;
  attack_capacity: number;
  stars_earned: number;
  destruction_pct: number;
  base_notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface EnemyTargetCreateInput {
  war_id?: number;
  map_position: number;
  name: string;
  town_hall: number;
  is_available: boolean;
  attack_capacity: number;
  stars_earned?: number;
  destruction_pct?: number;
  base_notes?: string | null;
}

export interface EnemyTargetUpdateInput {
  map_position?: number;
  name?: string;
  town_hall?: number;
  is_available?: boolean;
  attack_capacity?: number;
  stars_earned?: number;
  destruction_pct?: number;
  base_notes?: string | null;
}

export interface CompatibilityAssessment {
  id: number;
  war_id: number;
  player_id: number;
  enemy_target_id: number;
  utility_score: number;
  is_eligible: boolean;
  eligibility_reason: string | null;
  confidence_label: string | null;
  verified_by: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface CompatibilityAssessmentInput {
  war_id?: number;
  player_id: number;
  enemy_target_id: number;
  utility_score: number;
  is_eligible: boolean;
  eligibility_reason?: string | null;
  confidence_label?: string | null;
  verified_by?: string | null;
  notes?: string | null;
}

export interface MissingPairSummary {
  player_id: number;
  player_name: string;
  player_town_hall: number;
  enemy_target_id: number;
  target_position: number;
  target_name: string;
  target_town_hall: number;
}

export interface PlayerReadinessSummary {
  player_id: number;
  player_name: string;
  town_hall: number;
  remaining_attacks: number;
  assessed_target_count: number;
  eligible_target_count: number;
  has_missing_notes: boolean;
  status: string;
}

export interface TargetReadinessSummary {
  enemy_target_id: number;
  map_position: number;
  target_name: string;
  town_hall: number;
  is_available: boolean;
  attack_capacity: number;
  assessed_player_count: number;
  eligible_player_count: number;
  has_missing_scout_notes: boolean;
  status: string;
}

export interface WarIntelligenceReport {
  war_id: number;
  war_name: string;
  generated_at: string;
  processor_name: string;
  processor_mode: string;
  processor_disclosure: string;
  gemini_adapter_status: string;

  total_players: number;
  active_attackers: number;
  total_remaining_attacks: number;
  player_town_hall_distribution: Record<string, number>;

  total_targets: number;
  available_targets: number;
  unavailable_targets: number;
  total_target_attack_slots: number;
  target_town_hall_distribution: Record<string, number>;

  attack_capacity_balance: number;
  capacity_status: string;

  total_possible_active_pairs: number;
  assessed_active_pairs: number;
  eligible_active_pairs: number;
  ineligible_active_pairs: number;
  assessment_coverage_pct: number;

  players_with_zero_eligible_targets: string[];
  targets_with_zero_eligible_players: string[];
  missing_assessments: MissingPairSummary[];
  missing_information_flags: string[];

  player_summaries: PlayerReadinessSummary[];
  target_summaries: TargetReadinessSummary[];
  provenance_notes: ProvenanceNote[];
}

export interface AlternativeOption {
  entity_id: number;
  entity_name: string;
  utility_score: number;
  outcome_note: string;
}

export interface AssignmentExplanation {
  why_eligible: string;
  why_selected: string;
  applied_constraints: string[];
  alternative_targets_for_player: AlternativeOption[];
  alternative_players_for_target: AlternativeOption[];
  utility_disclaimer: string;
  verified_inputs: string[];
  derived_calculations: string[];
  missing_information: string[];
  unverified_assumptions: string[];
}

export interface AssignedAttack {
  player_id: number;
  player_name: string;
  player_town_hall: number;
  player_remaining_attacks: number;
  enemy_target_id: number;
  target_position: number;
  target_name: string;
  target_town_hall: number;
  target_attack_capacity: number;
  utility_score: number;
  explanation_summary: string;
  explanation: AssignmentExplanation;
}

export interface UnassignedPlayer {
  player_id: number;
  player_name: string;
  town_hall: number;
  remaining_attacks: number;
  assigned_attacks: number;
  unused_attacks: number;
  reason: string;
}

export interface UnassignedTarget {
  enemy_target_id: number;
  map_position: number;
  target_name: string;
  town_hall: number;
  is_available: boolean;
  attack_capacity: number;
  assigned_attacks: number;
  uncovered_slots: number;
  reason: string;
}

export function isUnassignedAvailableTarget(target: UnassignedTarget): boolean {
  return target.is_available && target.attack_capacity > 0 && target.assigned_attacks === 0;
}

export function getUnassignedAvailableTargets(targets: UnassignedTarget[]): UnassignedTarget[] {
  return targets.filter(isUnassignedAvailableTarget);
}

export function countUnassignedAvailableTargets(targets: UnassignedTarget[]): number {
  return getUnassignedAvailableTargets(targets).length;
}

export interface GreedyAssignmentSummary {
  player_id: number;
  player_name: string;
  target_id: number;
  target_position: number;
  target_name: string;
  utility_score: number;
}

export interface GreedyBaselineComparison {
  greedy_algorithm: string;
  greedy_total_utility: number;
  greedy_assignment_count: number;
  greedy_unassigned_targets: number;
  greedy_execution_time_ms: number;
  greedy_assignments: GreedyAssignmentSummary[];
  optimizer_total_utility: number;
  optimizer_assignment_count: number;
  optimizer_unassigned_targets: number;
  optimizer_execution_time_ms: number;
  utility_delta: number;
  utility_improvement_pct: number | null;
  outperformed_baseline: boolean;
  comparison_verdict: string;
}

export interface OptimizerRunRequest {
  war_id?: number;
  require_full_target_coverage?: boolean;
  time_limit_seconds?: number;
}

export interface OptimizerRunResponse {
  run_id: number;
  war_id: number;
  war_name: string;
  created_at: string;
  solver_name: string;
  solver_status: SolverStatus;
  is_optimal: boolean;
  require_full_target_coverage: boolean;
  status_detail: string;
  total_utility: number;
  assignment_count: number;
  unassigned_available_target_count?: number;
  optimizer_execution_time_ms: number;
  model_init_time_ms?: number;
  solver_solve_time_ms?: number;
  timing_methodology?: string;
  assignments: AssignedAttack[];
  unassigned_players: UnassignedPlayer[];
  unassigned_targets: UnassignedTarget[];
  baseline_comparison: GreedyBaselineComparison;
  provenance_notes: ProvenanceNote[];
}

export interface OptimizationHistoryItem {
  id: number;
  war_id: number;
  solver_name: string;
  solver_status: SolverStatus;
  require_full_target_coverage: boolean;
  total_utility: number;
  assignment_count: number;
  unassigned_player_count: number;
  unassigned_target_count: number;
  optimizer_execution_time_ms: number;
  greedy_total_utility: number;
  greedy_assignment_count: number;
  greedy_unassigned_target_count: number;
  greedy_execution_time_ms: number;
  utility_delta: number;
  outperformed_baseline: boolean;
  result_payload_json: {
    war_name?: string;
    status_detail?: string;
    assignments?: AssignedAttack[];
    unassigned_players?: UnassignedPlayer[];
    unassigned_targets?: UnassignedTarget[];
    baseline_comparison?: GreedyBaselineComparison;
    provenance_notes?: ProvenanceNote[];
  };
  created_at: string;
}

export interface ModuleStatusItem {
  module_id: string;
  name: string;
  implemented: boolean;
  status_note: string;
}

export interface RealWarEvaluation {
  war_id: number;
  war_name: string;
  is_synthetic_fixture_war: boolean;
  has_runs: boolean;
  latest_run_id: number | null;
  solver_name: string | null;
  solver_status: SolverStatus | null;
  optimality_proven: boolean;
  ortools_total_utility: number | null;
  greedy_total_utility: number | null;
  utility_difference: number | null;
  ortools_assignment_count: number | null;
  greedy_assignment_count: number | null;
  ortools_unassigned_available_targets: number | null;
  greedy_unassigned_available_targets: number | null;
  single_run_ortools_time_ms: number | null;
  single_run_greedy_time_ms: number | null;
  timing_methodology_note: string;
  honest_explanation: string;
}

export interface TimingStats {
  median_ms: number;
  average_ms: number;
  min_ms: number;
  max_ms: number;
}

export interface SyntheticBenchmarkResponse {
  dataset_classification: string;
  isolated_from_war_history: boolean;
  player_count: number;
  target_count: number;
  eligible_assignment_count: number;
  warmup_runs: number;
  repetitions: number;
  solver_name: string;
  solver_status: SolverStatus;
  optimality_proven: boolean;
  exhaustive_optimal_utility: number;
  independently_verified_optimal: boolean;
  ortools_total_utility: number;
  greedy_total_utility: number;
  utility_difference: number;
  ortools_unassigned_available_targets: number;
  greedy_unassigned_available_targets: number;
  ortools_assignments: Array<{
    player_name: string;
    target_name: string;
    utility_score: number;
  }>;
  greedy_assignments: Array<{
    player_name: string;
    target_name: string;
    utility_score: number;
  }>;
  ortools_timing: TimingStats;
  ortools_model_init_timing: TimingStats;
  ortools_solver_only_timing: TimingStats;
  greedy_timing: TimingStats;
  timing_methodology: string;
  honest_explanation: string;
}

export type VisualProvenanceTag =
  | 'VERIFIED_INPUT'
  | 'DERIVED_RESULT'
  | 'HYPOTHETICAL_SCENARIO'
  | 'MISSING_INFORMATION'
  | 'LLM_GENERATED_CLAIM';

export type ObservationStatus = 'CONFIRMED' | 'PROBABLE' | 'INFERRED' | 'UNCERTAIN' | 'OBSCURED';
export type AttackObjectiveType = '3_star_push' | 'safe_2_star' | 'th_snipe_blimp' | 'anti_time_fail';

export type VisualValidationStatus =
  | 'VALID'
  | 'INVALID'
  | 'VALID_WITH_WARNINGS'
  | 'NEEDS_MORE_INFORMATION';

export type TrapClassification = 'CONFIRMED_TRAP' | 'PREDICTED_TRAP_ZONE' | 'UNKNOWN';

export type CounterfactualScenarioType =
  | 'entry_blocked'
  | 'troop_unavailable'
  | 'tank_removed'
  | 'opposite_side_entry'
  | 'avoid_trap_zone'
  | 'early_cc_trigger'
  | 'key_defense_active'
  | 'funnel_fails';

export interface DetectorCapabilities {
  detector_mode: string;
  automatic_model_available: boolean;
  model_name: string;
  model_source: string;
  model_license: string;
  supported_classes: string[];
  limitations: string[];
  available_adapters?: Array<{
    adapter_id: string;
    name: string;
    license: string;
    available: boolean;
    mode: string;
    benchmark_note: string;
  }>;
  deploy_zone_status?: {
    model_available: boolean;
    mode: string;
    license_status: string;
    distinction_note?: string;
  };
}

export interface VisualSessionSummary {
  id: number;
  war_id: number;
  enemy_target_id: number | null;
  title: string;
  input_mode: 'screenshot' | 'video' | 'live_stream' | string;
  status: string;
  detector_mode: string;
  automatic_model_available: boolean;
  llm_mode: string;
  created_at: string;
  updated_at: string;
}

export interface MediaAssetItem {
  id: number;
  session_id: number;
  war_id: number;
  media_type: 'image' | 'video' | string;
  file_uuid: string;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  width: number;
  height: number;
  normalized_width: number;
  normalized_height: number;
  duration_seconds: number | null;
  fps: number | null;
  sha256_hex: string;
  processing_status: string;
  error_message: string | null;
  telemetry_json: Record<string, unknown>;
  is_active: boolean;
  image_url: string | null;
  created_at: string;
}

export interface ExtractedVideoFrameItem {
  id: number;
  session_id: number;
  media_asset_id: number;
  frame_index: number;
  timestamp_seconds: number;
  width: number;
  height: number;
  dhash_hex: string;
  is_duplicate: boolean;
  detection_count: number;
  image_url: string | null;
  created_at: string;
}

export interface BaseDetectionItem {
  id: number;
  session_id: number;
  war_id: number;
  media_asset_id: number | null;
  frame_id: number | null;
  building_class: string;
  label: string;
  bbox_x: number;
  bbox_y: number;
  bbox_w: number;
  bbox_h: number;
  center_x: number;
  center_y: number;
  confidence: number;
  detection_source: string;
  verification_status: 'unverified' | 'confirmed' | 'rejected' | 'needs_classification' | string;
  observation_status?: ObservationStatus;
  estimated_level?: number | null;
  threat_category?: string | null;
  frame_timestamp_seconds?: number | null;
  is_manual_override: boolean;
  notes: string | null;
  provenance_tag: VisualProvenanceTag;
  created_at: string;
  updated_at: string;
}

export interface ConfirmedLayoutSnapshot {
  id: number;
  session_id: number;
  war_id: number;
  layout_version: number;
  confirmed_by: string;
  detection_ids: number[];
  confirmed_buildings: Array<Record<string, unknown>>;
  created_at: string;
}

export interface ScoutReportItem {
  id: number;
  session_id: number;
  war_id: number;
  media_asset_id: number | null;
  provider_used: string;
  analysis_status: string;
  report: {
    provider_used?: string;
    image_passed_to_model?: boolean;
    analysis_status?: string;
    provider_error?: string | null;
    town_hall?: {
      found: boolean;
      status: string;
      confidence: number;
      center_x: number | null;
      center_y: number | null;
      estimated_level: number | null;
    };
    defense_counts?: Record<string, number>;
    confirmed_count?: number;
    probable_count?: number;
    uncertain_count?: number;
    major_clusters?: Array<{ cluster_label: string; center_x: number; center_y: number; building_count: number }>;
    base_archetype_layout?: string;
    symmetry_and_layout?: string;
    wall_and_compartments?: string;
    central_structures?: string[];
    exposed_structures?: string[];
    important_threats?: string[];
    possible_entry_directions?: string[];
    funnel_opportunities?: string[];
    uncertain_areas?: string[];
    limitations?: string[];
    frame_sources?: Array<{ frame_id: number; frame_index: number; timestamp_seconds: number; detection_count: number }>;
  };
  created_at: string;
}

export interface AgentStepLogItem {
  agent_name: string;
  stage: string;
  status: 'COMPLETED' | 'FAILED' | 'SKIPPED' | 'REVISED' | 'DEGRADED' | string;
  summary: string;
  decisions: string[];
  errors: string[];
}

export interface VisualOrchestrationRunItem {
  id: number;
  session_id: number;
  war_id: number;
  status: string;
  max_revisions: number;
  revisions_performed: number;
  steps: AgentStepLogItem[];
  final_strategy_id: number | null;
  final_validation_status: string | null;
  error_summary: string | null;
  created_at: string;
}

export interface AnalyzeVisualResult {
  session_id: number;
  media_asset: MediaAssetItem;
  capabilities: DetectorCapabilities;
  detections: BaseDetectionItem[];
  scout_report?: ScoutReportItem | null;
  disclosure: string;
}

export interface ThreatCoverageZone {
  detection_id: number;
  building_class: string;
  label: string;
  center_x: number;
  center_y: number;
  min_range_tiles: number;
  max_range_tiles: number;
  normalized_min_radius: number;
  normalized_max_radius: number;
  target_type: string;
  threat_weight: number;
  provenance_tag: VisualProvenanceTag;
  estimation_note: string;
}

export interface OverlappingThreatZone {
  zone_id: string;
  label: string;
  center_x: number;
  center_y: number;
  radius: number;
  overlapping_defenses: string[];
  combined_threat_score: number;
  risk_level: 'extreme' | 'high' | 'moderate';
  provenance_tag: VisualProvenanceTag;
}

export interface ClanCastleRange {
  available: boolean;
  status: 'confirmed_cc_range' | 'unverified_cc_provisional' | 'missing_cc';
  center_x: number | null;
  center_y: number | null;
  trigger_range_tiles: number | null;
  normalized_radius: number | null;
  provenance_tag: VisualProvenanceTag;
  note: string;
}

export interface CandidateEntryZone {
  zone_id: string;
  compass_label: string;
  entry_x: number;
  entry_y: number;
  estimated_pressure_score: number;
  nearby_defenses: string[];
  rationale: string;
  provenance_tag: VisualProvenanceTag;
}

export interface DangerousPathRegion {
  region_id: string;
  label: string;
  center_x: number;
  center_y: number;
  radius: number;
  hazard_drivers: string[];
  severity: 'high' | 'medium';
  provenance_tag: VisualProvenanceTag;
}

export interface ThreatMapData {
  id: number;
  session_id: number;
  war_id: number;
  mechanics_version: string;
  mechanics_source: string;
  coordinate_projection_note: string;
  confirmed_building_count: number;
  defense_summary: {
    counts_by_class?: Record<string, number>;
    key_positions?: Record<string, Array<{ detection_id: number; label: string; center_x: number; center_y: number }>>;
    unverified_excluded_count?: number;
  };
  coverage_zones: ThreatCoverageZone[];
  overlapping_zones: OverlappingThreatZone[];
  cc_range: ClanCastleRange;
  candidate_entry_zones: CandidateEntryZone[];
  dangerous_path_regions: DangerousPathRegion[];
  missing_information: string[];
  created_at: string;
}

export interface TroopItemInput {
  name: string;
  quantity: number;
  level: number | null;
}

export interface HeroItemInput {
  name: string;
  level: number | null;
  available?: boolean;
  equipment: string[];
}

export interface SpellItemInput {
  name: string;
  quantity: number;
  level: number | null;
}

export interface SiegeItemInput {
  name: string;
  quantity: number;
  level: number | null;
}

export interface ArmyConfigurationData {
  id: number;
  session_id: number;
  war_id: number;
  troop_capacity_limit: number;
  spell_capacity_limit: number;
  player_town_hall?: number | null;
  target_town_hall?: number | null;
  attack_objective?: string;
  troops: TroopItemInput[];
  heroes: HeroItemInput[];
  spells: SpellItemInput[];
  siege_machines: SiegeItemInput[];
  clan_castle_troops: TroopItemInput[];
  strategy_preference: 'balanced' | 'air' | 'ground' | 'hybrid' | 'queen_charge' | 'smash';
  notes: string | null;
  computed_troop_housing: number;
  computed_spell_housing: number;
  unknown_unit_warnings: string[];
  created_at: string;
  updated_at: string;
}

export interface TacticalStrategyItem {
  id: number;
  session_id: number;
  war_id: number;
  strategy_code: string;
  name: string;
  archetype: string;
  revision_number: number;
  status: string;
  generation_mode: string;
  provenance_tag: VisualProvenanceTag;
  recommended_army: {
    troops: TroopItemInput[];
    heroes: HeroItemInput[];
    spells: SpellItemInput[];
    siege: string;
  };
  entry_point: { x: number; y: number; compass: string; label: string };
  funnel_plan: {
    left_anchor?: { x: number; y: number; label: string };
    right_anchor?: { x: number; y: number; label: string };
    arrows?: Array<{ from: { x: number; y: number }; to: { x: number; y: number }; label: string }>;
    method?: string;
  };
  main_route: Array<{ x: number; y: number; stage: string; note: string }>;
  alternative_route: Array<{ x: number; y: number; stage: string; note: string }>;
  hero_sequence: Array<{ order: number; hero_name: string; level: number | null; role: string; timing_window: string }>;
  siege_recommendation: string | null;
  spell_stages: Array<{
    stage_order: number;
    spell_name: string;
    quantity: number;
    timing_window: string;
    target_x: number;
    target_y: number;
    reason: string;
  }>;
  deployment_stages: Array<{
    stage_order: number;
    name: string;
    timing_window: string;
    units: string[];
    action: string;
  }>;
  timing_windows: string[];
  threats_addressed: string[];
  known_weaknesses: string[];
  required_assumptions: string[];
  supporting_evidence: string[];
  explanations: Record<string, string>;
  created_at: string;
}

export interface VisualRedTeamFindingItem {
  id: number;
  session_id: number;
  strategy_id: number;
  war_id: number;
  finding_code: string;
  category: string;
  severity: 'critical' | 'high' | 'medium' | 'low';
  trap_classification: TrapClassification;
  affected_route: string;
  affected_region: { x?: number; y?: number; radius?: number; label?: string };
  evidence: string[];
  risk_explanation: string;
  confidence: number;
  mitigation: string;
  confirmed_status: 'confirmed' | 'hypothetical' | 'unknown';
  rejects_strategy: boolean;
  provenance_tag: VisualProvenanceTag;
  created_at: string;
}

export interface VisualCriticReviewItem {
  id: number;
  session_id: number;
  strategy_id: number;
  war_id: number;
  critique_summary: string;
  verified_strengths: string[];
  weaknesses: string[];
  unsupported_claims: string[];
  contradictions: string[];
  missing_evidence: string[];
  required_corrections: string[];
  unresolved_uncertainty: string[];
  review_status: 'accept' | 'revise' | 'reject';
  generation_mode: string;
  provenance_tag: VisualProvenanceTag;
  created_at: string;
}

export interface VisualValidationReportItem {
  id: number;
  session_id: number;
  strategy_id: number;
  war_id: number;
  status: VisualValidationStatus;
  verdict?: 'PASS' | 'WARNING' | 'FAIL';
  checks: Array<{ check_name: string; passed: boolean; severity: 'error' | 'warning' | 'info'; message: string }>;
  blocking_errors: string[];
  warnings: string[];
  missing_requirements: string[];
  validator_version: string;
  created_at: string;
}

export interface VisualCounterfactualItem {
  id: number;
  session_id: number;
  baseline_strategy_id: number;
  war_id: number;
  scenario_type: CounterfactualScenarioType | string;
  title: string;
  parameters: Record<string, unknown>;
  modified_strategy: {
    strategy_id: number;
    name: string;
    entry_point: { x: number; y: number; compass: string; label: string };
    main_route: Array<{ x: number; y: number; stage: string; note: string }>;
    recommended_army: Record<string, unknown>;
    spell_stages: Array<Record<string, unknown>>;
  };
  changed_decisions: string[];
  constraint_recheck: {
    housing_feasible: boolean;
    route_in_bounds: boolean;
    archetype_preserved: boolean;
    notes: string[];
  };
  comparison_delta: {
    baseline_entry?: { x: number; y: number; compass: string };
    modified_entry?: { x: number; y: number; compass: string };
    entry_shifted?: boolean;
    baseline_troop_groups?: number;
    modified_troop_groups?: number;
    outcome_claim_disclosure?: string;
  };
  explanation: string;
  provenance_tag: VisualProvenanceTag;
  created_at: string;
}

export interface AttackBlueprintData {
  id: number;
  session_id: number;
  strategy_id: number;
  war_id: number;
  media_asset_id: number | null;
  blueprint_version: number;
  validation_status: VisualValidationStatus;
  layers: {
    coordinate_system: string;
    strategy_id: number;
    strategy_name: string;
    archetype: string;
    validation_status: VisualValidationStatus;
    buildings: Array<{
      detection_id: number;
      building_class: string;
      label: string;
      bbox: { x: number; y: number; w: number; h: number };
      center: { x: number; y: number };
      confidence: number;
      detection_source: string;
      verification_status: string;
      is_manual_override: boolean;
      provenance_tag: VisualProvenanceTag;
      evidence: string;
    }>;
    threat_coverage: ThreatCoverageZone[];
    overlapping_zones: OverlappingThreatZone[];
    cc_range: ClanCastleRange;
    trap_zones: Array<{
      finding_id: number;
      finding_code: string;
      trap_classification: TrapClassification;
      region: { x?: number; y?: number; radius?: number; label?: string };
      risk_explanation: string;
      confidence: number;
      confirmed_status: string;
      provenance_tag: VisualProvenanceTag;
      evidence: string[];
    }>;
    risk_indicators: Array<{
      finding_id: number;
      finding_code: string;
      category: string;
      severity: string;
      region: { x?: number; y?: number; radius?: number; label?: string };
      risk_explanation: string;
      mitigation: string;
      provenance_tag: VisualProvenanceTag;
      evidence: string[];
    }>;
    entry_marker: { x: number; y: number; compass: string; label: string; provenance_tag: VisualProvenanceTag; evidence: string };
    funnel_arrows: Array<{ from: { x: number; y: number }; to: { x: number; y: number }; label: string; provenance_tag: VisualProvenanceTag; evidence: string }>;
    main_route: Array<{ x: number; y: number; stage: string; note: string; provenance_tag: VisualProvenanceTag }>;
    alternative_routes: Array<{ x: number; y: number; stage: string; note: string; provenance_tag: VisualProvenanceTag }>;
    spell_markers: Array<{
      stage_order: number;
      spell_name: string;
      quantity: number;
      timing_window: string;
      target_x: number;
      target_y: number;
      reason: string;
      provenance_tag: VisualProvenanceTag;
    }>;
    hero_markers?: Array<{
      hero_name: string;
      order: number;
      role: string;
      timing_window: string;
      ability_condition?: string;
      x: number;
      y: number;
      provenance_tag: VisualProvenanceTag;
    }>;
    siege_path?: Array<{ x: number; y: number; label: string }>;
    deployment_stages: Array<{ stage_order: number; name: string; timing_window: string; units: string[]; action: string }>;
    deploy_zone?: {
      mode: string;
      provenance_tag: VisualProvenanceTag;
      no_deploy_coverage_pct?: number;
      deployable_coverage_pct?: number;
      no_deploy_polygons?: Array<Array<[number, number]>>;
      deployable_markers_check?: Array<{ x: number; y: number; deployable: boolean; status: string }>;
      warnings?: string[];
    } | null;
    visual_legend: Record<string, string>;
  };
  created_at: string;
}

export interface LiveCalloutEventItem {
  id: number;
  session_id: number;
  strategy_id: number | null;
  war_id: number;
  event_code: string;
  callout_text: string;
  related_stage: string;
  evidence_source: string;
  confidence: number;
  processing_mode: string;
  is_uncertain: boolean;
  frame_metrics: {
    width?: number;
    height?: number;
    dhash_hex?: string;
    dhash_hamming_vs_prev?: number;
    scene_changed?: boolean;
    laplacian_sharpness?: number;
    blur_warning?: boolean;
    processing_ms?: number;
  };
  created_at: string;
}

export interface VisualSessionDetail {
  session: VisualSessionSummary;
  war_name: string;
  target_label: string | null;
  capabilities: DetectorCapabilities;
  llm_status: {
    configured: boolean;
    mode: string;
    model: string | null;
    note: string;
  };
  active_media: MediaAssetItem | null;
  media_assets: MediaAssetItem[];
  extracted_frames: ExtractedVideoFrameItem[];
  detections: BaseDetectionItem[];
  confirmed_layout: ConfirmedLayoutSnapshot | null;
  latest_scout_report?: ScoutReportItem | null;
  threat_map: ThreatMapData | null;
  army_config: ArmyConfigurationData | null;
  strategies: TacticalStrategyItem[];
  red_team_findings: VisualRedTeamFindingItem[];
  critic_reviews: VisualCriticReviewItem[];
  validation_reports: VisualValidationReportItem[];
  counterfactuals: VisualCounterfactualItem[];
  latest_blueprint: AttackBlueprintData | null;
  latest_orchestration?: VisualOrchestrationRunItem | null;
  live_callouts: LiveCalloutEventItem[];
}

export type ScreenId =
  | 'command-center'
  | 'agent-council'
  | 'players'
  | 'targets'
  | 'assessments'
  | 'optimizer'
  | 'results'
  | 'evaluation'
  | 'war-predictor'
  | 'visual-war-room'
  | 'scout-intelligence'
  | 'threat-map'
  | 'army-config'
  | 'battle-tactician'
  | 'red-team-critic'
  | 'counterfactual-lab'
  | 'attack-blueprint'
  | 'live-assistant'
  | 'village-progression'
  | 'history-reports'
  | 'settings';

export type MemoryCategory =
  | 'WAR_HISTORY'
  | 'ATTACK_STRATEGIES'
  | 'ARMY_CONFIGURATIONS'
  | 'BASE_ANALYSIS'
  | 'USER_CONFIRMED_OUTCOMES'
  | 'VILLAGE_PROGRESSION'
  | 'UPGRADE_HISTORY'
  | 'USER_PREFERENCES'
  | 'AGENT_DECISIONS';

export type MemoryVerificationStatus =
  | 'USER_CONFIRMED_FACT'
  | 'OBSERVED_OUTCOME'
  | 'AI_RECOMMENDATION'
  | 'UNVERIFIED_INFO';

export type ProgressionGoal = 'balanced' | 'war_ready' | 'strategic_rush' | 'hero_max' | 'th_push';
export type UpgradeCategory = 'defense' | 'hero' | 'lab' | 'army' | 'economy' | 'siege' | 'wall';
export type ResourceType = 'gold' | 'elixir' | 'dark_elixir' | 'none' | 'unknown';
export type UpgradePriority = 'critical' | 'high' | 'medium' | 'low';
export type UpgradeStatus = 'queued' | 'in_progress' | 'completed';
export type ChiefVerdict =
  | 'APPROVED'
  | 'APPROVED_WITH_CONDITIONS'
  | 'CONFLICTS_DETECTED'
  | 'INSUFFICIENT_DATA';
export type Module3AgentExecutionStatus =
  | 'COMPLETED'
  | 'COMPLETED_WITH_WARNINGS'
  | 'NEEDS_USER_APPROVAL'
  | 'INSUFFICIENT_DATA'
  | 'DEGRADED'
  | 'FAILED';

export interface BuilderAssignmentInput {
  builder_slot: number;
  task_name: string;
  category: UpgradeCategory;
  remaining_hours: number | null;
  is_timer_known: boolean;
  notes?: string | null;
}

export interface CurrentResearchInput {
  name: string;
  category: 'troop' | 'spell' | 'siege' | 'unknown';
  from_level?: number | null;
  to_level?: number | null;
  remaining_hours?: number | null;
  is_timer_known: boolean;
}

export interface VillageCompletenessStatus {
  is_complete_for_planning: boolean;
  completeness_pct: number;
  available_builders_count: number;
  busy_builders_count: number;
  missing_fields: string[];
  warnings: string[];
}

export interface VillageProfile {
  id: number;
  war_id: number | null;
  player_id: number | null;
  player_name: string;
  profile_label: string | null;
  town_hall: number;
  builders_total: number;
  builder_assignments: BuilderAssignmentInput[];
  lab_level: number | null;
  current_research: CurrentResearchInput | null;
  gold: number | null;
  elixir: number | null;
  dark_elixir: number | null;
  gems: number | null;
  gold_storage_cap: number | null;
  elixir_storage_cap: number | null;
  dark_elixir_storage_cap: number | null;
  hero_levels: Record<string, number>;
  troop_levels: Record<string, number>;
  spell_levels: Record<string, number>;
  siege_levels: Record<string, number>;
  building_levels: Record<string, number>;
  magic_items: Record<string, number>;
  preferred_army: string | null;
  progression_goal: ProgressionGoal;
  notes: string | null;
  completeness: VillageCompletenessStatus;
  created_at: string;
  updated_at: string;
}

export interface VillageProfileCreateInput {
  player_name: string;
  profile_label?: string | null;
  war_id?: number | null;
  player_id?: number | null;
  town_hall: number;
  builders_total: number;
  builder_assignments?: BuilderAssignmentInput[];
  lab_level?: number | null;
  current_research?: CurrentResearchInput | null;
  gold?: number | null;
  elixir?: number | null;
  dark_elixir?: number | null;
  gems?: number | null;
  gold_storage_cap?: number | null;
  elixir_storage_cap?: number | null;
  dark_elixir_storage_cap?: number | null;
  hero_levels?: Record<string, number>;
  troop_levels?: Record<string, number>;
  spell_levels?: Record<string, number>;
  siege_levels?: Record<string, number>;
  building_levels?: Record<string, number>;
  magic_items?: Record<string, number>;
  preferred_army?: string | null;
  progression_goal?: ProgressionGoal;
  notes?: string | null;
}

export interface VillageProfileUpdateInput extends Partial<VillageProfileCreateInput> {
  clear_current_research?: boolean;
}

export interface ResourceSnapshotItem {
  id: number;
  profile_id: number;
  gold: number | null;
  elixir: number | null;
  dark_elixir: number | null;
  gems: number | null;
  captured_source: string;
  notes: string | null;
  created_at: string;
}

export interface VillageUpgradeItem {
  id: number;
  profile_id: number;
  name: string;
  category: UpgradeCategory;
  from_level: number | null;
  to_level: number | null;
  duration_hours: number | null;
  resource_type: ResourceType;
  resource_cost: number | null;
  priority: UpgradePriority;
  status: UpgradeStatus;
  builder_slot: number | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface VillageUpgradeItemCreateInput {
  profile_id: number;
  name: string;
  category: UpgradeCategory;
  from_level?: number | null;
  to_level?: number | null;
  duration_hours?: number | null;
  resource_type?: ResourceType;
  resource_cost?: number | null;
  priority?: UpgradePriority;
  status?: UpgradeStatus;
  builder_slot?: number | null;
  notes?: string | null;
}

export interface BuilderSlotAllocation {
  builder_slot: number;
  current_task: string | null;
  current_remaining_hours: number | null;
  assigned_upgrades: Array<{
    upgrade_id: number;
    name: string;
    category: UpgradeCategory;
    priority: UpgradePriority;
    start_hour: number;
    end_hour: number | null;
    duration_hours: number | null;
    resource_type: ResourceType;
    resource_cost: number | null;
    is_provisional_timing: boolean;
  }>;
  idle_until_hour: number;
  is_provisional: boolean;
  note: string;
}

export interface LabRecommendation {
  upgrade_name: string;
  category: string;
  priority: UpgradePriority;
  rationale: string;
  status: string;
  duration_hours: number | null;
  resource_cost: number | null;
  resource_type: ResourceType;
  is_provisional: boolean;
}

export interface HeroRecommendation {
  hero_name: string;
  current_level: number | null;
  action: string;
  war_conflict_risk: 'none' | 'moderate' | 'high' | 'unknown';
  rationale: string;
}

export interface MagicItemRecommendation {
  item_name: string;
  owned_count: number;
  verdict: 'USE_NOW' | 'SAVE_FOR_HIGH_VALUE' | 'HOLD_MISSING_TIMER_INFO';
  target_upgrade: string | null;
  opportunity_cost_note: string;
}

export interface ResourceShortfallSummary {
  gold_available: number | null;
  elixir_available: number | null;
  dark_elixir_available: number | null;
  gems_available: number | null;
  queued_gold_cost: number;
  queued_elixir_cost: number;
  queued_dark_elixir_cost: number;
  gold_shortfall: number | null;
  elixir_shortfall: number | null;
  dark_elixir_shortfall: number | null;
  unknown_cost_item_count: number;
  resource_notes: string[];
}

export interface SevenDayBlueprintDay {
  day_number: number;
  focus: string;
  builder_actions: string[];
  lab_action: string;
  resource_expectation: string;
  is_provisional: boolean;
  missing_inputs: string[];
}

export interface ProgressionPlanSnapshot {
  id: number;
  profile_id: number;
  war_id: number | null;
  planning_mode: string;
  is_provisional: boolean;
  economy_summary: string;
  builder_schedule: BuilderSlotAllocation[];
  lab_recommendations: LabRecommendation[];
  hero_recommendations: HeroRecommendation[];
  resource_analysis: ResourceShortfallSummary;
  magic_item_recommendations: MagicItemRecommendation[];
  seven_day_blueprint: SevenDayBlueprintDay[];
  warnings: string[];
  explanations: string[];
  created_at: string;
}

export interface MemoryRecord {
  id: number;
  memory_uid: string;
  profile_id: number | null;
  war_id: number | null;
  visual_session_id: number | null;
  category: MemoryCategory;
  title: string;
  source: string;
  verification_status: MemoryVerificationStatus;
  confidence: number;
  content: Record<string, unknown>;
  user_corrected: boolean;
  correction_note: string | null;
  created_at: string;
  updated_at: string;
}

export interface MemoryPatternSummary {
  total_records: number;
  category_counts: Record<string, number>;
  verified_outcome_count: number;
  ai_proposal_only_count: number;
  inferred_preferred_armies: string[];
  repeated_risk_warnings: string[];
  completed_upgrades_count: number;
  notes: string[];
}

export interface MemorySyncResponse {
  created_count: number;
  skipped_existing_count: number;
  total_memories: number;
  created_memory_uids: string[];
}

export interface ChiefConflictItem {
  conflict_id: string;
  severity: 'high' | 'medium' | 'low';
  modules_involved: string[];
  title: string;
  description: string;
  evidence: string[];
}

export interface ChiefTradeoffItem {
  topic: string;
  short_term_impact: string;
  long_term_impact: string;
  recommended_balance: string;
}

export interface ChiefRecommendationItem {
  priority: 'critical' | 'high' | 'medium' | 'low';
  action: string;
  rationale: string;
  owner_agent:
    | 'economy_agent'
    | 'memory_agent'
    | 'war_allocation_agent'
    | 'battle_tactician'
    | 'player_chief';
}

export interface ChiefApprovalDecision {
  decision_id: string;
  prompt: string;
  options: string[];
  default_safe_choice: string;
  reason: string;
}

export interface ChiefReviewerReport {
  id: number;
  profile_id: number | null;
  war_id: number | null;
  visual_session_id: number | null;
  progression_plan_id: number | null;
  overall_verdict: ChiefVerdict;
  executive_summary: string;
  cross_module_inputs: Record<string, unknown>;
  conflicts_detected: ChiefConflictItem[];
  unsupported_claims: string[];
  missing_information: string[];
  tradeoffs: ChiefTradeoffItem[];
  recommendations: ChiefRecommendationItem[];
  decisions_requiring_approval: ChiefApprovalDecision[];
  confidence: number;
  created_at: string;
}

export interface Module3AgentExecutionRecord {
  agent_id: string;
  task: string;
  input_references: string[];
  findings: string[];
  evidence: string[];
  recommendations: string[];
  confidence: number;
  warnings: string[];
  execution_status: Module3AgentExecutionStatus;
}

export interface Module3OrchestrationRun {
  id: number;
  profile_id: number;
  war_id: number | null;
  visual_session_id: number | null;
  status: string;
  progression_plan_id: number | null;
  chief_report_id: number | null;
  pipeline_stages: string[];
  agent_outputs: Module3AgentExecutionRecord[];
  created_at: string;
}

export interface VillageWorkspaceDetail {
  profile: VillageProfile;
  linked_war_summary: Record<string, unknown> | null;
  linked_visual_session_summary: Record<string, unknown> | null;
  resource_snapshots: ResourceSnapshotItem[];
  upgrade_items: VillageUpgradeItem[];
  latest_plan: ProgressionPlanSnapshot | null;
  latest_chief_report: ChiefReviewerReport | null;
  latest_orchestration: Module3OrchestrationRun | null;
  memory_records: MemoryRecord[];
  memory_patterns: MemoryPatternSummary;
}

export interface SimilarBaseMatchItem {
  reference_id: string;
  disparity: number;
  similarity_score: number;
  matched_defenses_count: number;
  query_mappable_count: number;
  total_reference_objects: number;
  youtube_link: string | null;
}

export interface SimilarBaseSearchResponse {
  session_id: number;
  status: string;
  dataset_provenance: string;
  reference_count: number;
  query_mappable_count: number;
  matches: SimilarBaseMatchItem[];
  limitations: string[];
}

export interface DeployZoneAnalysisResponse {
  session_id: number;
  adapter_status: {
    model_available: boolean;
    mode: string;
    license_status: string;
    distinction_note?: string;
  };
  mode: string;
  provenance_tag: VisualProvenanceTag;
  no_deploy_coverage_pct: number | null;
  deployable_coverage_pct: number | null;
  no_deploy_polygons: Array<Array<[number, number]>>;
  deployable_markers_check: Array<{ x: number; y: number; deployable: boolean; status: string }>;
  warnings: string[];
}

export interface WarPredictorModelInfo {
  id: number | null;
  model_version: string;
  mode: string;
  status: string;
  algorithm: string;
  dataset_rows: number;
  distinct_wars: number;
  positive_rate: number;
  feature_names: string[];
  forbidden_post_attack_features: string[];
  metrics: Record<string, unknown>;
  feature_importances: Array<{ feature: string; importance: number }>;
  notes: string | null;
  trained_at: string | null;
}

export interface WarPredictorStatus {
  coc_api_configured: boolean;
  coc_api_base_url: string;
  dataset_rows: number;
  distinct_wars: number;
  three_star_rate: number | null;
  min_rows_required: number;
  min_wars_required: number;
  mode_1_ready: boolean;
  mode_2_status: 'NOT_IMPLEMENTED';
  mode_2_note: string;
  latest_model: WarPredictorModelInfo | null;
  recent_snapshots_count: number;
}

export interface WarAttackPredictionResult {
  mode: 'pre_attack' | 'in_attack_live';
  status: 'PREDICTED' | 'INSUFFICIENT_DATA' | 'NOT_IMPLEMENTED';
  provenance_tag: string;
  three_star_probability: number | null;
  three_star_probability_pct: number | null;
  uncertainty_band: string;
  confidence_note: string;
  model_version: string | null;
  dataset_rows: number;
  distinct_wars: number;
  attacker_historical_stats: Record<string, number> | null;
  feature_values_used: Record<string, number>;
  top_feature_importances: Array<{ feature: string; importance: number }>;
  forbidden_post_attack_excluded: string[];
  limitations: string[];
}

export interface CocApiIngestResult {
  status: string;
  source: string;
  clan_tag: string | null;
  war_key: string | null;
  war_state: string | null;
  inserted_count: number;
  skipped_duplicate_count: number;
  total_dataset_rows: number;
  distinct_wars: number;
  message: string;
}

export interface HistoricalWarAttackItem {
  id: number;
  war_key: string;
  source: string;
  clan_tag: string;
  opponent_tag: string;
  war_state: string;
  war_size: number;
  attacker_tag: string;
  attacker_name: string;
  attacker_th: number;
  attacker_map_pos: number;
  defender_tag: string;
  defender_name: string;
  defender_th: number;
  defender_map_pos: number;
  attack_order: number;
  is_cleanup_attempt: boolean;
  prior_best_stars_on_defender: number;
  stars: number;
  destruction_pct: number;
  duration_seconds: number | null;
  recorded_at: string;
}

export interface TownHallLimitsResponse {
  town_hall: number;
  supported_in_snapshot: boolean;
  source_version: string;
  license: string;
  max_army_camp_housing: number | null;
  max_spell_capacity: number | null;
  max_siege_machines: number | null;
  note?: string;
}
