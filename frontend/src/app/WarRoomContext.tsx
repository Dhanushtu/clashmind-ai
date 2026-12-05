import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react';
import { warRoomApi } from '../services/api';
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
  ScreenId,
  SyntheticBenchmarkResponse,
  War,
  WarCreateInput,
  WarIntelligenceReport,
} from '../types/warRoom';

export interface WarRoomStateValue {
  activeScreen: ScreenId;
  setActiveScreen: (screen: ScreenId) => void;
  health: HealthResponse | null;
  wars: War[];
  activeWarId: number | null;
  activeWar: War | null;
  setActiveWarId: (warId: number) => void;
  players: Player[];
  targets: EnemyTarget[];
  assessments: CompatibilityAssessment[];
  intelligenceReport: WarIntelligenceReport | null;
  moduleStatuses: ModuleStatusItem[];
  latestRun: OptimizerRunResponse | null;
  history: OptimizationHistoryItem[];
  realWarEvaluation: RealWarEvaluation | null;
  syntheticBenchmark: SyntheticBenchmarkResponse | null;
  selectedHistoryRunId: number | null;
  setSelectedHistoryRunId: (runId: number | null) => void;
  isLoading: boolean;
  isMutating: boolean;
  isOptimizing: boolean;
  isBenchmarking: boolean;
  errorMessage: string | null;
  clearError: () => void;
  refreshAll: (targetWarId?: number) => Promise<void>;
  createWar: (payload: WarCreateInput) => Promise<void>;
  loadSyntheticFixture: () => Promise<void>;
  addPlayer: (payload: PlayerCreateInput) => Promise<void>;
  editPlayer: (playerId: number, payload: PlayerUpdateInput) => Promise<void>;
  removePlayer: (playerId: number) => Promise<void>;
  addTarget: (payload: EnemyTargetCreateInput) => Promise<void>;
  editTarget: (targetId: number, payload: EnemyTargetUpdateInput) => Promise<void>;
  removeTarget: (targetId: number) => Promise<void>;
  saveAssessment: (payload: CompatibilityAssessmentInput) => Promise<void>;
  removeAssessment: (assessmentId: number) => Promise<void>;
  runOptimizer: (options?: OptimizerRunRequest) => Promise<OptimizerRunResponse | null>;
  runSyntheticBenchmark: () => Promise<SyntheticBenchmarkResponse | null>;
}

const WarRoomContext = createContext<WarRoomStateValue | null>(null);

export function WarRoomProvider({ children }: { children: ReactNode }) {
  const [activeScreen, setActiveScreen] = useState<ScreenId>('command-center');
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [wars, setWars] = useState<War[]>([]);
  const [activeWarId, setActiveWarIdState] = useState<number | null>(null);
  const activeWarIdRef = useRef<number | null>(activeWarId);
  useEffect(() => {
    activeWarIdRef.current = activeWarId;
  }, [activeWarId]);
  const [players, setPlayers] = useState<Player[]>([]);
  const [targets, setTargets] = useState<EnemyTarget[]>([]);
  const [assessments, setAssessments] = useState<CompatibilityAssessment[]>([]);
  const [intelligenceReport, setIntelligenceReport] = useState<WarIntelligenceReport | null>(null);
  const [moduleStatuses, setModuleStatuses] = useState<ModuleStatusItem[]>([]);
  const [latestRun, setLatestRun] = useState<OptimizerRunResponse | null>(null);
  const [history, setHistory] = useState<OptimizationHistoryItem[]>([]);
  const [realWarEvaluation, setRealWarEvaluation] = useState<RealWarEvaluation | null>(null);
  const [syntheticBenchmark, setSyntheticBenchmark] = useState<SyntheticBenchmarkResponse | null>(null);
  const [selectedHistoryRunId, setSelectedHistoryRunId] = useState<number | null>(null);

  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isMutating, setIsMutating] = useState<boolean>(false);
  const [isOptimizing, setIsOptimizing] = useState<boolean>(false);
  const [isBenchmarking, setIsBenchmarking] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const clearError = useCallback(() => setErrorMessage(null), []);

  const loadWarScopedData = useCallback(async (warId: number) => {
    const [pList, tList, aList, intel, hist, evalSummary] = await Promise.all([
      warRoomApi.listPlayers(warId),
      warRoomApi.listTargets(warId),
      warRoomApi.listAssessments(warId),
      warRoomApi.getIntelligenceReport(warId),
      warRoomApi.listOptimizerHistory(warId),
      warRoomApi.getRealWarEvaluation(warId),
    ]);
    setPlayers(pList);
    setTargets(tList);
    setAssessments(aList);
    setIntelligenceReport(intel);
    setHistory(hist);
    setRealWarEvaluation(evalSummary);
    setSelectedHistoryRunId((prev) => {
      if (prev && hist.some((h) => h.id === prev)) return prev;
      return hist.length > 0 ? hist[0].id : null;
    });
  }, []);

  const refreshAll = useCallback(
    async (explicitWarId?: number) => {
      setIsLoading(true);
      setErrorMessage(null);
      try {
        const [healthRes, warList, modules] = await Promise.all([
          warRoomApi.getHealth(),
          warRoomApi.listWars(),
          warRoomApi.getModuleStatus(),
        ]);
        setHealth(healthRes);
        setWars(warList);
        setModuleStatuses(modules);

        const currentWarId = activeWarIdRef.current;
        const resolvedWarId =
          explicitWarId ??
          (currentWarId && warList.some((w) => w.id === currentWarId)
            ? currentWarId
            : warList[0]?.id ?? null);

        setActiveWarIdState(resolvedWarId);
        if (resolvedWarId !== null) {
          await loadWarScopedData(resolvedWarId);
        }
      } catch (err) {
        setErrorMessage(err instanceof Error ? err.message : 'Failed to connect to ClashMind AI backend.');
      } finally {
        setIsLoading(false);
      }
    },
    [loadWarScopedData]
  );

  useEffect(() => {
    let active = true;
    void Promise.resolve().then(() => {
      if (active) void refreshAll();
    });
    return () => {
      active = false;
    };
  }, [refreshAll]);

  const setActiveWarId = useCallback(
    (warId: number) => {
      setActiveWarIdState(warId);
      setLatestRun(null);
      setIsLoading(true);
      setErrorMessage(null);
      void loadWarScopedData(warId)
        .catch((err) => {
          setErrorMessage(err instanceof Error ? err.message : 'Failed to load war workspace.');
        })
        .finally(() => setIsLoading(false));
    },
    [loadWarScopedData]
  );

  const runMutation = useCallback(
    async (action: () => Promise<void>) => {
      setIsMutating(true);
      setErrorMessage(null);
      try {
        await action();
      } catch (err) {
        setErrorMessage(err instanceof Error ? err.message : 'Operation failed.');
        throw err;
      } finally {
        setIsMutating(false);
      }
    },
    []
  );

  const createWar = useCallback(
    async (payload: WarCreateInput) => {
      await runMutation(async () => {
        const created = await warRoomApi.createWar(payload);
        setLatestRun(null);
        await refreshAll(created.id);
      });
    },
    [refreshAll, runMutation]
  );

  const loadSyntheticFixture = useCallback(async () => {
    await runMutation(async () => {
      const created = await warRoomApi.loadSyntheticFixture();
      setLatestRun(null);
      await refreshAll(created.id);
    });
  }, [refreshAll, runMutation]);

  const addPlayer = useCallback(
    async (payload: PlayerCreateInput) => {
      await runMutation(async () => {
        const warId = payload.war_id ?? activeWarId ?? undefined;
        await warRoomApi.createPlayer({ ...payload, war_id: warId });
        setLatestRun(null);
        if (warId) await loadWarScopedData(warId);
      });
    },
    [activeWarId, loadWarScopedData, runMutation]
  );

  const editPlayer = useCallback(
    async (playerId: number, payload: PlayerUpdateInput) => {
      await runMutation(async () => {
        await warRoomApi.updatePlayer(playerId, payload);
        setLatestRun(null);
        if (activeWarId) await loadWarScopedData(activeWarId);
      });
    },
    [activeWarId, loadWarScopedData, runMutation]
  );

  const removePlayer = useCallback(
    async (playerId: number) => {
      await runMutation(async () => {
        await warRoomApi.deletePlayer(playerId);
        setLatestRun(null);
        if (activeWarId) await loadWarScopedData(activeWarId);
      });
    },
    [activeWarId, loadWarScopedData, runMutation]
  );

  const addTarget = useCallback(
    async (payload: EnemyTargetCreateInput) => {
      await runMutation(async () => {
        const warId = payload.war_id ?? activeWarId ?? undefined;
        await warRoomApi.createTarget({ ...payload, war_id: warId });
        setLatestRun(null);
        if (warId) await loadWarScopedData(warId);
      });
    },
    [activeWarId, loadWarScopedData, runMutation]
  );

  const editTarget = useCallback(
    async (targetId: number, payload: EnemyTargetUpdateInput) => {
      await runMutation(async () => {
        await warRoomApi.updateTarget(targetId, payload);
        setLatestRun(null);
        if (activeWarId) await loadWarScopedData(activeWarId);
      });
    },
    [activeWarId, loadWarScopedData, runMutation]
  );

  const removeTarget = useCallback(
    async (targetId: number) => {
      await runMutation(async () => {
        await warRoomApi.deleteTarget(targetId);
        setLatestRun(null);
        if (activeWarId) await loadWarScopedData(activeWarId);
      });
    },
    [activeWarId, loadWarScopedData, runMutation]
  );

  const saveAssessment = useCallback(
    async (payload: CompatibilityAssessmentInput) => {
      await runMutation(async () => {
        const warId = payload.war_id ?? activeWarId ?? undefined;
        await warRoomApi.upsertAssessment({ ...payload, war_id: warId });
        setLatestRun(null);
        if (warId) await loadWarScopedData(warId);
      });
    },
    [activeWarId, loadWarScopedData, runMutation]
  );

  const removeAssessment = useCallback(
    async (assessmentId: number) => {
      await runMutation(async () => {
        await warRoomApi.deleteAssessment(assessmentId);
        setLatestRun(null);
        if (activeWarId) await loadWarScopedData(activeWarId);
      });
    },
    [activeWarId, loadWarScopedData, runMutation]
  );

  const runOptimizer = useCallback(
    async (options?: OptimizerRunRequest): Promise<OptimizerRunResponse | null> => {
      setIsOptimizing(true);
      setErrorMessage(null);
      try {
        const warId = options?.war_id ?? activeWarId ?? undefined;
        const result = await warRoomApi.runOptimizer({ ...options, war_id: warId });
        setLatestRun(result);
        setSelectedHistoryRunId(result.run_id);
        const [hist, evalSummary] = await Promise.all([
          warRoomApi.listOptimizerHistory(result.war_id),
          warRoomApi.getRealWarEvaluation(result.war_id),
        ]);
        setHistory(hist);
        setRealWarEvaluation(evalSummary);
        return result;
      } catch (err) {
        setErrorMessage(err instanceof Error ? err.message : 'Optimization execution failed.');
        return null;
      } finally {
        setIsOptimizing(false);
      }
    },
    [activeWarId]
  );

  const runSyntheticBenchmark = useCallback(async (): Promise<SyntheticBenchmarkResponse | null> => {
    setIsBenchmarking(true);
    setErrorMessage(null);
    try {
      const result = await warRoomApi.runSyntheticBenchmark(3, 25);
      setSyntheticBenchmark(result);
      return result;
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Synthetic benchmark execution failed.');
      return null;
    } finally {
      setIsBenchmarking(false);
    }
  }, []);

  const activeWar = wars.find((w) => w.id === activeWarId) ?? null;

  return (
    <WarRoomContext.Provider
      value={{
        activeScreen,
        setActiveScreen,
        health,
        wars,
        activeWarId,
        activeWar,
        setActiveWarId,
        players,
        targets,
        assessments,
        intelligenceReport,
        moduleStatuses,
        latestRun,
        history,
        realWarEvaluation,
        syntheticBenchmark,
        selectedHistoryRunId,
        setSelectedHistoryRunId,
        isLoading,
        isMutating,
        isOptimizing,
        isBenchmarking,
        errorMessage,
        clearError,
        refreshAll,
        createWar,
        loadSyntheticFixture,
        addPlayer,
        editPlayer,
        removePlayer,
        addTarget,
        editTarget,
        removeTarget,
        saveAssessment,
        removeAssessment,
        runOptimizer,
        runSyntheticBenchmark,
      }}
    >
      {children}
    </WarRoomContext.Provider>
  );
}

export function useWarRoom(): WarRoomStateValue {
  const ctx = useContext(WarRoomContext);
  if (!ctx) {
    throw new Error('useWarRoom must be used inside a WarRoomProvider.');
  }
  return ctx;
}
