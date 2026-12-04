import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import { useWarRoom } from '../../app/WarRoomContext';
import { visualLabApi } from '../../services/api';
import type {
  CounterfactualScenarioType,
  DetectorCapabilities,
  LiveCalloutEventItem,
  ScreenId,
  VisualSessionDetail,
  VisualSessionSummary,
} from '../../types/warRoom';

const MODULE_2_SCREENS = new Set<ScreenId>([
  'visual-war-room',
  'scout-intelligence',
  'threat-map',
  'army-config',
  'battle-tactician',
  'red-team-critic',
  'counterfactual-lab',
  'attack-blueprint',
  'live-assistant',
]);

export const COC_BUILDING_OPTIONS: Array<{ value: string; label: string }> = [
  { value: 'town_hall', label: 'Town Hall' },
  { value: 'clan_castle', label: 'Clan Castle' },
  { value: 'scattershot', label: 'Scattershot' },
  { value: 'inferno_tower', label: 'Inferno Tower' },
  { value: 'eagle_artillery', label: 'Eagle Artillery' },
  { value: 'monolith', label: 'Monolith' },
  { value: 'spell_tower', label: 'Spell Tower' },
  { value: 'air_defense', label: 'Air Defense' },
  { value: 'x_bow', label: 'X-Bow' },
  { value: 'wizard_tower', label: 'Wizard Tower' },
  { value: 'archer_tower', label: 'Archer Tower' },
  { value: 'cannon', label: 'Cannon' },
  { value: 'bomb_tower', label: 'Bomb Tower' },
  { value: 'hidden_tesla', label: 'Hidden Tesla' },
  { value: 'mortar', label: 'Mortar' },
  { value: 'air_sweeper', label: 'Air Sweeper' },
  { value: 'builder_hut', label: "Builder's Hut" },
  { value: 'wall', label: 'Walls' },
  { value: 'storage', label: 'Storage Building' },
  { value: 'unclassified_structure', label: 'Unclassified Structure' },
];

interface VisualLabContextValue {
  sessions: VisualSessionSummary[];
  activeSessionId: number | null;
  setActiveSessionId: (id: number | null) => void;
  sessionDetail: VisualSessionDetail | null;
  selectedStrategyId: number | null;
  setSelectedStrategyId: (id: number | null) => void;
  capabilities: DetectorCapabilities | null;
  uploadProgress: number | null;
  lastAnalyzeDisclosure: string | null;
  isLabLoading: boolean;
  isLabBusy: boolean;
  labError: string | null;
  clearLabError: () => void;
  refreshSessions: () => Promise<void>;
  loadSession: (sessionId: number) => Promise<void>;
  createSession: (payload: {
    enemy_target_id?: number | null;
    title: string;
    input_mode?: 'screenshot' | 'video' | 'live_stream';
    notes?: string;
  }) => Promise<VisualSessionSummary | null>;
  uploadScreenshot: (file: File) => Promise<void>;
  transformScreenshot: (
    assetId: number,
    payload: { rotate_degrees?: 0 | 90 | 180 | 270; crop_x?: number; crop_y?: number; crop_w?: number; crop_h?: number }
  ) => Promise<void>;
  uploadVideo: (file: File) => Promise<void>;
  processVideo: (sampleFps: number, maxFrames: number) => Promise<void>;
  analyzeVisual: (
    includeUnclassified?: boolean,
    detectorAdapter?: 'auto' | 'opencv_honest' | 'coc_base_rec_yolov8s_apache2'
  ) => Promise<void>;
  addManualDetection: (payload: {
    building_class: string;
    label?: string;
    bbox_x: number;
    bbox_y: number;
    bbox_w: number;
    bbox_h: number;
    notes?: string;
  }) => Promise<void>;
  updateDetection: (
    detectionId: number,
    payload: {
      building_class?: string;
      label?: string;
      bbox_x?: number;
      bbox_y?: number;
      bbox_w?: number;
      bbox_h?: number;
      verification_status?: 'unverified' | 'confirmed' | 'rejected' | 'needs_classification';
      observation_status?: import('../../types/warRoom').ObservationStatus;
      estimated_level?: number | null;
      notes?: string;
    }
  ) => Promise<void>;
  removeDetection: (detectionId: number) => Promise<void>;
  confirmDetections: (detectionIds?: number[]) => Promise<void>;
  refreshThreatMap: () => Promise<void>;
  saveArmyConfig: (payload: {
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
  }) => Promise<void>;
  generateStrategies: (maxStrategies?: number, useLlm?: boolean) => Promise<void>;
  orchestratePipeline: (options?: { max_revisions?: number; use_llm_enrichment?: boolean }) => Promise<void>;
  runRedTeam: (strategyId?: number) => Promise<void>;
  runCritic: (strategyId?: number) => Promise<void>;
  validateStrategy: (strategyId?: number) => Promise<void>;
  reviseStrategy: (strategyId?: number) => Promise<void>;
  runCounterfactual: (payload: {
    baseline_strategy_id?: number;
    scenario_type: CounterfactualScenarioType;
    title?: string;
    troop_name?: string;
    defense_detection_id?: number;
    trap_region?: Record<string, unknown>;
    notes?: string;
  }) => Promise<void>;
  refreshBlueprint: (strategyId?: number) => Promise<void>;
  appendLiveCallout: (ev: LiveCalloutEventItem) => void;
}

const VisualLabContext = createContext<VisualLabContextValue | null>(null);

export function VisualLabProvider({ children }: { children: ReactNode }) {
  const { activeScreen, activeWarId } = useWarRoom();

  const [sessions, setSessions] = useState<VisualSessionSummary[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<number | null>(null);
  const [sessionDetail, setSessionDetail] = useState<VisualSessionDetail | null>(null);
  const [selectedStrategyId, setSelectedStrategyId] = useState<number | null>(null);
  const [capabilities, setCapabilities] = useState<DetectorCapabilities | null>(null);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [lastAnalyzeDisclosure, setLastAnalyzeDisclosure] = useState<string | null>(null);
  const [isLabLoading, setIsLabLoading] = useState(false);
  const [isLabBusy, setIsLabBusy] = useState(false);
  const [labError, setLabError] = useState<string | null>(null);
  const activeSessionIdRef = useRef<number | null>(null);
  useEffect(() => {
    activeSessionIdRef.current = activeSessionId;
  }, [activeSessionId]);

  const loadSession = useCallback(async (sessionId: number) => {
    setIsLabLoading(true);
    setLabError(null);
    try {
      const detail = await visualLabApi.getSessionDetail(sessionId);
      setSessionDetail(detail);
      setCapabilities(detail.capabilities);
      setSelectedStrategyId((prev) => {
        if (prev && detail.strategies.some((s) => s.id === prev)) return prev;
        return detail.strategies[0]?.id ?? null;
      });
    } catch (err) {
      setLabError(err instanceof Error ? err.message : 'Unable to load visual lab session.');
    } finally {
      setIsLabLoading(false);
    }
  }, []);

  const refreshSessions = useCallback(async () => {
    setIsLabLoading(true);
    setLabError(null);
    try {
      const [caps, sessList] = await Promise.all([
        visualLabApi.getCapabilities(),
        visualLabApi.listSessions(activeWarId ?? undefined),
      ]);
      setCapabilities(caps);
      setSessions(sessList);
      const currentId = activeSessionIdRef.current;
      const nextId =
        currentId && sessList.some((s) => s.id === currentId)
          ? currentId
          : (sessList[0]?.id ?? null);
      setActiveSessionId(nextId);
      if (nextId !== null) {
        const detail = await visualLabApi.getSessionDetail(nextId);
        setSessionDetail(detail);
        setSelectedStrategyId((prev) =>
          prev && detail.strategies.some((s) => s.id === prev) ? prev : (detail.strategies[0]?.id ?? null)
        );
      } else {
        setSessionDetail(null);
        setSelectedStrategyId(null);
      }
    } catch (err) {
      setLabError(err instanceof Error ? err.message : 'Failed to connect to Visual Lab backend.');
    } finally {
      setIsLabLoading(false);
    }
  }, [activeWarId]);

  useEffect(() => {
    if (!MODULE_2_SCREENS.has(activeScreen)) return;
    let active = true;
    void Promise.resolve().then(() => {
      if (active) void refreshSessions();
    });
    return () => {
      active = false;
    };
  }, [activeScreen, activeWarId, refreshSessions]);

  const withBusy = useCallback(
    async (action: () => Promise<void>) => {
      setIsLabBusy(true);
      setLabError(null);
      try {
        await action();
        if (activeSessionId !== null) {
          await loadSession(activeSessionId);
        }
      } catch (err) {
        setLabError(err instanceof Error ? err.message : 'Visual Attack Lab action failed.');
        throw err;
      } finally {
        setIsLabBusy(false);
      }
    },
    [activeSessionId, loadSession]
  );

  const createSession = useCallback(
    async (payload: {
      enemy_target_id?: number | null;
      title: string;
      input_mode?: 'screenshot' | 'video' | 'live_stream';
      notes?: string;
    }) => {
      if (!activeWarId) {
        setLabError('Select or create a war first.');
        return null;
      }
      setIsLabBusy(true);
      setLabError(null);
      try {
        const created = await visualLabApi.createSession({
          war_id: activeWarId,
          ...payload,
        });
        setSessions((prev) => [created, ...prev]);
        setActiveSessionId(created.id);
        await loadSession(created.id);
        return created;
      } catch (err) {
        setLabError(err instanceof Error ? err.message : 'Failed to create visual session.');
        return null;
      } finally {
        setIsLabBusy(false);
      }
    },
    [activeWarId, loadSession]
  );

  const uploadScreenshot = useCallback(
    async (file: File) => {
      if (activeSessionId === null) {
        setLabError('Create or select a visual analysis session first.');
        return;
      }
      setIsLabBusy(true);
      setLabError(null);
      setUploadProgress(5);
      try {
        await visualLabApi.uploadScreenshot(activeSessionId, file, setUploadProgress);
        await loadSession(activeSessionId);
      } catch (err) {
        setLabError(err instanceof Error ? err.message : 'Screenshot upload failed.');
      } finally {
        setIsLabBusy(false);
        setTimeout(() => setUploadProgress(null), 500);
      }
    },
    [activeSessionId, loadSession]
  );

  const transformScreenshot = useCallback(
    async (
      assetId: number,
      payload: { rotate_degrees?: 0 | 90 | 180 | 270; crop_x?: number; crop_y?: number; crop_w?: number; crop_h?: number }
    ) => {
      if (activeSessionId === null) return;
      await withBusy(async () => {
        await visualLabApi.transformImage(activeSessionId, assetId, payload);
      });
    },
    [activeSessionId, withBusy]
  );

  const uploadVideo = useCallback(
    async (file: File) => {
      if (activeSessionId === null) {
        setLabError('Create or select a visual analysis session first.');
        return;
      }
      setIsLabBusy(true);
      setLabError(null);
      setUploadProgress(5);
      try {
        await visualLabApi.uploadVideo(activeSessionId, file, setUploadProgress);
        await loadSession(activeSessionId);
      } catch (err) {
        setLabError(err instanceof Error ? err.message : 'Video upload failed.');
      } finally {
        setIsLabBusy(false);
        setTimeout(() => setUploadProgress(null), 500);
      }
    },
    [activeSessionId, loadSession]
  );

  const processVideo = useCallback(
    async (sampleFps: number, maxFrames: number) => {
      if (activeSessionId === null) return;
      await withBusy(async () => {
        await visualLabApi.processVideoFrames(activeSessionId, {
          sample_fps: sampleFps,
          max_frames: maxFrames,
        });
      });
    },
    [activeSessionId, withBusy]
  );

  const analyzeVisual = useCallback(
    async (
      includeUnclassified = true,
      detectorAdapter: 'auto' | 'opencv_honest' | 'coc_base_rec_yolov8s_apache2' = 'auto'
    ) => {
      if (activeSessionId === null) return;
      await withBusy(async () => {
        const res = await visualLabApi.analyzeVisualInput(activeSessionId, {
          include_unclassified_proposals: includeUnclassified,
          detector_adapter: detectorAdapter,
        });
        setLastAnalyzeDisclosure(res.disclosure);
      });
    },
    [activeSessionId, withBusy]
  );

  const addManualDetection = useCallback(
    async (payload: {
      building_class: string;
      label?: string;
      bbox_x: number;
      bbox_y: number;
      bbox_w: number;
      bbox_h: number;
      notes?: string;
    }) => {
      if (activeSessionId === null) return;
      await withBusy(async () => {
        await visualLabApi.addManualDetection(activeSessionId, payload);
      });
    },
    [activeSessionId, withBusy]
  );

  const updateDetection = useCallback(
    async (
      detectionId: number,
      payload: {
        building_class?: string;
        label?: string;
        bbox_x?: number;
        bbox_y?: number;
        bbox_w?: number;
        bbox_h?: number;
        verification_status?: 'unverified' | 'confirmed' | 'rejected' | 'needs_classification';
        observation_status?: import('../../types/warRoom').ObservationStatus;
        estimated_level?: number | null;
        notes?: string;
      }
    ) => {
      if (activeSessionId === null) return;
      await withBusy(async () => {
        await visualLabApi.updateDetection(activeSessionId, detectionId, payload);
      });
    },
    [activeSessionId, withBusy]
  );

  const removeDetection = useCallback(
    async (detectionId: number) => {
      if (activeSessionId === null) return;
      await withBusy(async () => {
        await visualLabApi.deleteDetection(activeSessionId, detectionId);
      });
    },
    [activeSessionId, withBusy]
  );

  const confirmDetections = useCallback(
    async (detectionIds?: number[]) => {
      if (activeSessionId === null) return;
      await withBusy(async () => {
        await visualLabApi.confirmDetections(activeSessionId, detectionIds);
      });
    },
    [activeSessionId, withBusy]
  );

  const refreshThreatMap = useCallback(async () => {
    if (activeSessionId === null) return;
    await withBusy(async () => {
      await visualLabApi.getThreatMap(activeSessionId, true);
    });
  }, [activeSessionId, withBusy]);

  const saveArmyConfig = useCallback(
    async (payload: {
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
    }) => {
      if (activeSessionId === null) return;
      await withBusy(async () => {
        await visualLabApi.saveArmyConfig(activeSessionId, payload);
      });
    },
    [activeSessionId, withBusy]
  );

  const generateStrategies = useCallback(
    async (maxStrategies = 3, useLlm = true) => {
      if (activeSessionId === null) return;
      await withBusy(async () => {
        const list = await visualLabApi.generateStrategies(activeSessionId, {
          max_strategies: maxStrategies,
          use_llm_enrichment: useLlm,
        });
        if (list[0]) setSelectedStrategyId(list[0].id);
      });
    },
    [activeSessionId, withBusy]
  );

  const orchestratePipeline = useCallback(
    async (options: { max_revisions?: number; use_llm_enrichment?: boolean } = {}) => {
      if (activeSessionId === null) return;
      await withBusy(async () => {
        const res = await visualLabApi.orchestrateWorkflow(activeSessionId, {
          max_revisions: options.max_revisions ?? 2,
          use_llm_enrichment: options.use_llm_enrichment ?? true,
          run_default_counterfactual: true,
        });
        if (res.final_strategy_id) setSelectedStrategyId(res.final_strategy_id);
      });
    },
    [activeSessionId, withBusy]
  );

  const runRedTeam = useCallback(
    async (strategyId?: number) => {
      if (activeSessionId === null) return;
      await withBusy(async () => {
        await visualLabApi.runRedTeam(activeSessionId, strategyId ?? selectedStrategyId ?? undefined);
      });
    },
    [activeSessionId, selectedStrategyId, withBusy]
  );

  const runCritic = useCallback(
    async (strategyId?: number) => {
      if (activeSessionId === null) return;
      await withBusy(async () => {
        await visualLabApi.runCriticReview(activeSessionId, strategyId ?? selectedStrategyId ?? undefined);
      });
    },
    [activeSessionId, selectedStrategyId, withBusy]
  );

  const validateStrategy = useCallback(
    async (strategyId?: number) => {
      if (activeSessionId === null) return;
      await withBusy(async () => {
        await visualLabApi.validateStrategy(activeSessionId, strategyId ?? selectedStrategyId ?? undefined);
      });
    },
    [activeSessionId, selectedStrategyId, withBusy]
  );

  const reviseStrategy = useCallback(
    async (strategyId?: number) => {
      if (activeSessionId === null) return;
      await withBusy(async () => {
        const revised = await visualLabApi.reviseStrategy(
          activeSessionId,
          strategyId ?? selectedStrategyId ?? undefined
        );
        setSelectedStrategyId(revised.id);
      });
    },
    [activeSessionId, selectedStrategyId, withBusy]
  );

  const runCounterfactual = useCallback(
    async (payload: {
      baseline_strategy_id?: number;
      scenario_type: CounterfactualScenarioType;
      title?: string;
      troop_name?: string;
      defense_detection_id?: number;
      trap_region?: Record<string, unknown>;
      notes?: string;
    }) => {
      if (activeSessionId === null) return;
      await withBusy(async () => {
        await visualLabApi.runCounterfactual(activeSessionId, {
          baseline_strategy_id: payload.baseline_strategy_id ?? selectedStrategyId ?? undefined,
          ...payload,
        });
      });
    },
    [activeSessionId, selectedStrategyId, withBusy]
  );

  const refreshBlueprint = useCallback(
    async (strategyId?: number) => {
      if (activeSessionId === null) return;
      await withBusy(async () => {
        await visualLabApi.getBlueprint(activeSessionId, strategyId ?? selectedStrategyId ?? undefined);
      });
    },
    [activeSessionId, selectedStrategyId, withBusy]
  );

  const appendLiveCallout = useCallback((ev: LiveCalloutEventItem) => {
    setSessionDetail((prev) =>
      prev ? { ...prev, live_callouts: [ev, ...prev.live_callouts.slice(0, 39)] } : prev
    );
  }, []);

  return (
    <VisualLabContext.Provider
      value={{
        sessions,
        activeSessionId,
        setActiveSessionId: (id) => {
          setActiveSessionId(id);
          if (id !== null) void loadSession(id);
        },
        sessionDetail,
        selectedStrategyId,
        setSelectedStrategyId,
        capabilities,
        uploadProgress,
        lastAnalyzeDisclosure,
        isLabLoading,
        isLabBusy,
        labError,
        clearLabError: () => setLabError(null),
        refreshSessions,
        loadSession,
        createSession,
        uploadScreenshot,
        transformScreenshot,
        uploadVideo,
        processVideo,
        analyzeVisual,
        addManualDetection,
        updateDetection,
        removeDetection,
        confirmDetections,
        refreshThreatMap,
        saveArmyConfig,
        generateStrategies,
        orchestratePipeline,
        runRedTeam,
        runCritic,
        validateStrategy,
        reviseStrategy,
        runCounterfactual,
        refreshBlueprint,
        appendLiveCallout,
      }}
    >
      {children}
    </VisualLabContext.Provider>
  );
}

export function useVisualLab(): VisualLabContextValue {
  const ctx = useContext(VisualLabContext);
  if (!ctx) throw new Error('useVisualLab must be used inside VisualLabProvider');
  return ctx;
}
