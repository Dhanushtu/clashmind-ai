import type {
  CompatibilityAssessment,
  CompatibilityAssessmentInput,
  EnemyTarget,
  EnemyTargetCreateInput,
  EnemyTargetUpdateInput,
  HealthResponse,
  ModuleStatusItem,
  OptimizationHistoryItem,
  OptimizerRunRequest,
  OptimizerRunResponse,
  Player,
  PlayerCreateInput,
  PlayerUpdateInput,
  RealWarEvaluation,
  SyntheticBenchmarkResponse,
  War,
  WarCreateInput,
  WarIntelligenceReport,
} from '../types/warRoom';

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? '/api/v1';

export class ApiClientError extends Error {
  status: number;
  code: string;
  details: unknown;

  constructor(message: string, status: number, code = 'API_ERROR', details: unknown = null) {
    super(message);
    this.name = 'ApiClientError';
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
    ...init,
  });

  if (response.status === 204) {
    return undefined as T;
  }

  let body: unknown = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }

  if (!response.ok) {
    const errObj = (body as { error?: { code?: string; message?: string; details?: unknown } })?.error;
    let message = errObj?.message ?? `Request failed with HTTP ${response.status}`;
    if (Array.isArray(errObj?.details) && errObj.details.length > 0) {
      const firstDetail = errObj.details[0] as { msg?: string; loc?: unknown[] };
      if (firstDetail?.msg) {
        const field = Array.isArray(firstDetail.loc) ? firstDetail.loc.slice(1).join('.') : '';
        message = field ? `${field}: ${firstDetail.msg}` : firstDetail.msg;
      }
    }
    throw new ApiClientError(message, response.status, errObj?.code ?? `HTTP_${response.status}`, errObj?.details ?? body);
  }

  return body as T;
}

export const warRoomApi = {
  getHealth(): Promise<HealthResponse> {
    return requestJson<HealthResponse>('/health');
  },

  listWars(): Promise<War[]> {
    return requestJson<War[]>('/wars');
  },

  createWar(payload: WarCreateInput): Promise<War> {
    return requestJson<War>('/wars', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  loadSyntheticFixture(warId?: number): Promise<War> {
    const query = warId ? `?war_id=${warId}` : '';
    return requestJson<War>(`/wars/synthetic-fixture${query}`, {
      method: 'POST',
    });
  },

  deleteWar(warId: number): Promise<void> {
    return requestJson<void>(`/wars/${warId}`, { method: 'DELETE' });
  },

  listPlayers(warId?: number): Promise<Player[]> {
    const query = warId ? `?war_id=${warId}` : '';
    return requestJson<Player[]>(`/players${query}`);
  },

  createPlayer(payload: PlayerCreateInput): Promise<Player> {
    return requestJson<Player>('/players', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  updatePlayer(playerId: number, payload: PlayerUpdateInput): Promise<Player> {
    return requestJson<Player>(`/players/${playerId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  },

  deletePlayer(playerId: number): Promise<void> {
    return requestJson<void>(`/players/${playerId}`, { method: 'DELETE' });
  },

  listTargets(warId?: number): Promise<EnemyTarget[]> {
    const query = warId ? `?war_id=${warId}` : '';
    return requestJson<EnemyTarget[]>(`/targets${query}`);
  },

  createTarget(payload: EnemyTargetCreateInput): Promise<EnemyTarget> {
    return requestJson<EnemyTarget>('/targets', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  updateTarget(targetId: number, payload: EnemyTargetUpdateInput): Promise<EnemyTarget> {
    return requestJson<EnemyTarget>(`/targets/${targetId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  },

  deleteTarget(targetId: number): Promise<void> {
    return requestJson<void>(`/targets/${targetId}`, { method: 'DELETE' });
  },

  listAssessments(warId?: number): Promise<CompatibilityAssessment[]> {
    const query = warId ? `?war_id=${warId}` : '';
    return requestJson<CompatibilityAssessment[]>(`/assessments${query}`);
  },

  upsertAssessment(payload: CompatibilityAssessmentInput): Promise<CompatibilityAssessment> {
    return requestJson<CompatibilityAssessment>('/assessments', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  deleteAssessment(assessmentId: number): Promise<void> {
    return requestJson<void>(`/assessments/${assessmentId}`, { method: 'DELETE' });
  },

  getIntelligenceReport(warId?: number): Promise<WarIntelligenceReport> {
    const query = warId ? `?war_id=${warId}` : '';
    return requestJson<WarIntelligenceReport>(`/intelligence/report${query}`);
  },

  getModuleStatus(): Promise<ModuleStatusItem[]> {
    return requestJson<ModuleStatusItem[]>('/intelligence/modules');
  },

  runOptimizer(payload: OptimizerRunRequest): Promise<OptimizerRunResponse> {
    return requestJson<OptimizerRunResponse>('/optimizer/run', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  listOptimizerHistory(warId?: number, limit = 25): Promise<OptimizationHistoryItem[]> {
    const params = new URLSearchParams({ limit: String(limit) });
    if (warId) params.set('war_id', String(warId));
    return requestJson<OptimizationHistoryItem[]>(`/optimizer/history?${params.toString()}`);
  },

  getRealWarEvaluation(warId?: number): Promise<RealWarEvaluation> {
    const query = warId ? `?war_id=${warId}` : '';
    return requestJson<RealWarEvaluation>(`/optimizer/evaluation${query}`);
  },

  runSyntheticBenchmark(warmupRuns = 3, repetitions = 25): Promise<SyntheticBenchmarkResponse> {
    const params = new URLSearchParams({
      warmup_runs: String(warmupRuns),
      repetitions: String(repetitions),
    });
    return requestJson<SyntheticBenchmarkResponse>(`/optimizer/benchmark/synthetic?${params.toString()}`);
  },
};

export const visualLabApi = {
  getCapabilities(): Promise<import('../types/warRoom').DetectorCapabilities> {
    return requestJson('/visual-lab/capabilities');
  },

  createSession(payload: {
    war_id: number;
    enemy_target_id?: number | null;
    title: string;
    input_mode?: 'screenshot' | 'video' | 'live_stream';
    notes?: string;
  }): Promise<import('../types/warRoom').VisualSessionSummary> {
    return requestJson('/visual-lab/sessions', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  listSessions(warId?: number): Promise<import('../types/warRoom').VisualSessionSummary[]> {
    const q = warId ? `?war_id=${warId}` : '';
    return requestJson(`/visual-lab/sessions${q}`);
  },

  getSessionDetail(sessionId: number): Promise<import('../types/warRoom').VisualSessionDetail> {
    return requestJson(`/visual-lab/sessions/${sessionId}`);
  },

  async uploadScreenshot(
    sessionId: number,
    file: File,
    onProgress?: (pct: number) => void
  ): Promise<import('../types/warRoom').MediaAssetItem> {
    const formData = new FormData();
    formData.append('file', file);
    if (onProgress) onProgress(15);
    const res = await fetch(`${API_BASE}/visual-lab/sessions/${sessionId}/images`, {
      method: 'POST',
      body: formData,
    });
    if (onProgress) onProgress(95);
    const text = await res.text();
    const body = text ? JSON.parse(text) : null;
    if (!res.ok) {
      const msg =
        body?.error?.message ??
        (typeof body?.detail === 'string' ? body.detail : `Upload failed (${res.status}).`);
      throw new ApiClientError(msg, res.status, body?.error?.code ?? 'UPLOAD_ERROR', body?.error?.details ?? null);
    }
    if (onProgress) onProgress(100);
    return body;
  },

  async uploadVideo(
    sessionId: number,
    file: File,
    onProgress?: (pct: number) => void
  ): Promise<import('../types/warRoom').MediaAssetItem> {
    const formData = new FormData();
    formData.append('file', file);
    if (onProgress) onProgress(20);
    const res = await fetch(`${API_BASE}/visual-lab/sessions/${sessionId}/videos`, {
      method: 'POST',
      body: formData,
    });
    if (onProgress) onProgress(95);
    const text = await res.text();
    const body = text ? JSON.parse(text) : null;
    if (!res.ok) {
      const msg =
        body?.error?.message ??
        (typeof body?.detail === 'string' ? body.detail : `Video upload failed (${res.status}).`);
      throw new ApiClientError(msg, res.status, body?.error?.code ?? 'VIDEO_UPLOAD_ERROR', body?.error?.details ?? null);
    }
    if (onProgress) onProgress(100);
    return body;
  },

  processVideoFrames(
    sessionId: number,
    payload: { media_asset_id?: number; sample_fps?: number; max_frames?: number }
  ): Promise<import('../types/warRoom').ExtractedVideoFrameItem[]> {
    return requestJson(`/visual-lab/sessions/${sessionId}/videos/process`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  transformImage(
    sessionId: number,
    assetId: number,
    payload: { rotate_degrees?: 0 | 90 | 180 | 270; crop_x?: number; crop_y?: number; crop_w?: number; crop_h?: number }
  ): Promise<import('../types/warRoom').MediaAssetItem> {
    return requestJson(`/visual-lab/sessions/${sessionId}/images/${assetId}/transform`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  getScoutReport(sessionId: number): Promise<import('../types/warRoom').ScoutReportItem> {
    return requestJson(`/visual-lab/sessions/${sessionId}/scout-report`);
  },

  orchestrateWorkflow(
    sessionId: number,
    payload: { max_revisions?: number; use_llm_enrichment?: boolean; run_default_counterfactual?: boolean } = {}
  ): Promise<import('../types/warRoom').VisualOrchestrationRunItem> {
    return requestJson(`/visual-lab/sessions/${sessionId}/orchestrate`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  analyzeVisualInput(
    sessionId: number,
    payload: {
      media_asset_id?: number;
      include_unclassified_proposals?: boolean;
      max_proposals?: number;
      use_multimodal_vision?: boolean;
    } = {}
  ): Promise<import('../types/warRoom').AnalyzeVisualResult> {
    return requestJson(`/visual-lab/sessions/${sessionId}/analyze`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  addManualDetection(
    sessionId: number,
    payload: {
      building_class: string;
      label?: string;
      bbox_x: number;
      bbox_y: number;
      bbox_w: number;
      bbox_h: number;
      media_asset_id?: number | null;
      notes?: string;
      estimated_level?: number | null;
      observation_status?: import('../types/warRoom').ObservationStatus;
      confirm_immediately?: boolean;
    }
  ): Promise<import('../types/warRoom').BaseDetectionItem> {
    return requestJson(`/visual-lab/sessions/${sessionId}/detections`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  updateDetection(
    sessionId: number,
    detectionId: number,
    payload: {
      building_class?: string;
      label?: string;
      bbox_x?: number;
      bbox_y?: number;
      bbox_w?: number;
      bbox_h?: number;
      verification_status?: 'unverified' | 'confirmed' | 'rejected' | 'needs_classification';
      observation_status?: import('../types/warRoom').ObservationStatus;
      estimated_level?: number | null;
      notes?: string;
    }
  ): Promise<import('../types/warRoom').BaseDetectionItem> {
    return requestJson(`/visual-lab/sessions/${sessionId}/detections/${detectionId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  },

  deleteDetection(sessionId: number, detectionId: number): Promise<void> {
    return requestJson(`/visual-lab/sessions/${sessionId}/detections/${detectionId}`, {
      method: 'DELETE',
    });
  },

  confirmDetections(
    sessionId: number,
    detectionIds?: number[]
  ): Promise<import('../types/warRoom').ConfirmedLayoutSnapshot> {
    return requestJson(`/visual-lab/sessions/${sessionId}/confirm-detections`, {
      method: 'POST',
      body: JSON.stringify({ detection_ids: detectionIds ?? null }),
    });
  },

  getThreatMap(sessionId: number, refresh = true): Promise<import('../types/warRoom').ThreatMapData> {
    return requestJson(`/visual-lab/sessions/${sessionId}/threat-map?refresh=${refresh ? 'true' : 'false'}`);
  },

  saveArmyConfig(
    sessionId: number,
    payload: {
      troop_capacity_limit: number;
      spell_capacity_limit: number;
      player_town_hall?: number | null;
      target_town_hall?: number | null;
      attack_objective?: string;
      troops: Array<{ name: string; quantity: number; level: number | null }>;
      heroes: Array<{ name: string; level: number | null; available?: boolean; equipment: string[] }>;
      spells: Array<{ name: string; quantity: number; level: number | null }>;
      siege_machines: Array<{ name: string; quantity: number; level: number | null }>;
      clan_castle_troops: Array<{ name: string; quantity: number; level: number | null }>;
      strategy_preference: string;
      notes?: string | null;
    }
  ): Promise<import('../types/warRoom').ArmyConfigurationData> {
    return requestJson(`/visual-lab/sessions/${sessionId}/army`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  generateStrategies(
    sessionId: number,
    payload: { max_strategies?: number; use_llm_enrichment?: boolean } = {}
  ): Promise<import('../types/warRoom').TacticalStrategyItem[]> {
    return requestJson(`/visual-lab/sessions/${sessionId}/strategies/generate`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  runRedTeam(
    sessionId: number,
    strategyId?: number
  ): Promise<import('../types/warRoom').VisualRedTeamFindingItem[]> {
    return requestJson(`/visual-lab/sessions/${sessionId}/red-team`, {
      method: 'POST',
      body: JSON.stringify({ strategy_id: strategyId ?? null }),
    });
  },

  runCriticReview(
    sessionId: number,
    strategyId?: number
  ): Promise<import('../types/warRoom').VisualCriticReviewItem> {
    return requestJson(`/visual-lab/sessions/${sessionId}/critic-review`, {
      method: 'POST',
      body: JSON.stringify({ strategy_id: strategyId ?? null }),
    });
  },

  validateStrategy(
    sessionId: number,
    strategyId?: number
  ): Promise<import('../types/warRoom').VisualValidationReportItem> {
    return requestJson(`/visual-lab/sessions/${sessionId}/validate`, {
      method: 'POST',
      body: JSON.stringify({ strategy_id: strategyId ?? null }),
    });
  },

  reviseStrategy(
    sessionId: number,
    strategyId?: number
  ): Promise<import('../types/warRoom').TacticalStrategyItem> {
    return requestJson(`/visual-lab/sessions/${sessionId}/revise`, {
      method: 'POST',
      body: JSON.stringify({ strategy_id: strategyId ?? null }),
    });
  },

  runCounterfactual(
    sessionId: number,
    payload: {
      baseline_strategy_id?: number;
      scenario_type: import('../types/warRoom').CounterfactualScenarioType;
      title?: string;
      troop_name?: string;
      defense_detection_id?: number;
      trap_region?: Record<string, unknown>;
      notes?: string;
    }
  ): Promise<import('../types/warRoom').VisualCounterfactualItem> {
    return requestJson(`/visual-lab/sessions/${sessionId}/counterfactuals`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  getBlueprint(
    sessionId: number,
    strategyId?: number
  ): Promise<import('../types/warRoom').AttackBlueprintData> {
    const q = strategyId ? `?strategy_id=${strategyId}` : '';
    return requestJson(`/visual-lab/sessions/${sessionId}/blueprint${q}`);
  },
};
