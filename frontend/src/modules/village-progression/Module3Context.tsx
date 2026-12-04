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
import { villageProgressionApi } from '../../services/api';
import type {
  MemoryCategory,
  MemoryVerificationStatus,
  VillageProfile,
  VillageProfileCreateInput,
  VillageProfileUpdateInput,
  VillageUpgradeItemCreateInput,
  VillageWorkspaceDetail,
} from '../../types/warRoom';

interface Module3ContextValue {
  profiles: VillageProfile[];
  activeProfileId: number | null;
  setActiveProfileId: (id: number | null) => void;
  workspace: VillageWorkspaceDetail | null;
  isLoading: boolean;
  isMutating: boolean;
  errorMessage: string | null;
  clearError: () => void;
  refreshProfiles: () => Promise<void>;
  refreshWorkspace: (profileId?: number) => Promise<void>;
  createProfile: (payload: VillageProfileCreateInput) => Promise<VillageProfile>;
  updateProfile: (profileId: number, payload: VillageProfileUpdateInput) => Promise<VillageProfile>;
  deleteProfile: (profileId: number) => Promise<void>;
  addResourceSnapshot: (payload: {
    gold?: number | null;
    elixir?: number | null;
    dark_elixir?: number | null;
    gems?: number | null;
    notes?: string | null;
  }) => Promise<void>;
  addUpgradeItem: (
    payload: Omit<VillageUpgradeItemCreateInput, 'profile_id'>
  ) => Promise<void>;
  updateUpgradeItem: (
    itemId: number,
    payload: Partial<Omit<VillageUpgradeItemCreateInput, 'profile_id'>> & {
      clear_builder_slot?: boolean;
    }
  ) => Promise<void>;
  deleteUpgradeItem: (itemId: number) => Promise<void>;
  createMemory: (payload: {
    category: MemoryCategory;
    title: string;
    verification_status?: MemoryVerificationStatus;
    content: Record<string, unknown>;
    visual_session_id?: number | null;
  }) => Promise<void>;
  updateMemory: (
    memoryId: number,
    payload: {
      title?: string;
      category?: MemoryCategory;
      verification_status?: MemoryVerificationStatus;
      content?: Record<string, unknown>;
      correction_note?: string | null;
    }
  ) => Promise<void>;
  deleteMemory: (memoryId: number) => Promise<void>;
  syncMemories: (visualSessionId?: number | null) => Promise<void>;
  generateEconomyPlan: (useLlmEnrichment?: boolean) => Promise<void>;
  runChiefReview: (visualSessionId?: number | null, useLlmEnrichment?: boolean) => Promise<void>;
  runOrchestration: (visualSessionId?: number | null, useLlmEnrichment?: boolean) => Promise<void>;
}

const Module3Context = createContext<Module3ContextValue | undefined>(undefined);

export function Module3Provider({ children }: { children: ReactNode }) {
  const { activeWar } = useWarRoom();
  const [profiles, setProfiles] = useState<VillageProfile[]>([]);
  const [activeProfileId, setActiveProfileId] = useState<number | null>(null);
  const activeProfileIdRef = useRef<number | null>(null);
  const [workspace, setWorkspace] = useState<VillageWorkspaceDetail | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isMutating, setIsMutating] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    activeProfileIdRef.current = activeProfileId;
  }, [activeProfileId]);

  const refreshWorkspace = useCallback(async (targetId?: number) => {
    const idToLoad = targetId ?? activeProfileIdRef.current;
    if (!idToLoad) {
      setWorkspace(null);
      return;
    }
    setIsLoading(true);
    try {
      const detail = await villageProgressionApi.getWorkspace(idToLoad);
      setWorkspace(detail);
      setErrorMessage(null);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : 'Unable to load Village Progression workspace.'
      );
    } finally {
      setIsLoading(false);
    }
  }, []);

  const refreshProfiles = useCallback(async () => {
    setIsLoading(true);
    try {
      const raw = await villageProgressionApi.listProfiles();
      const rows = Array.isArray(raw) ? raw : [];
      setProfiles(rows);
      const currentId = activeProfileIdRef.current;
      if (rows.length > 0 && (!currentId || !rows.some((r) => r.id === currentId))) {
        const warMatch = activeWar ? rows.find((r) => r.war_id === activeWar.id) : undefined;
        const chosen = (warMatch ?? rows[0]).id;
        setActiveProfileId(chosen);
      } else if (rows.length === 0) {
        setActiveProfileId(null);
        setWorkspace(null);
      }
      setErrorMessage(null);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Unable to fetch Module 3 Village Profiles.';
      if (!msg.includes('404') && !msg.includes('Unhandled mock route')) {
        setErrorMessage(msg);
      }
    } finally {
      setIsLoading(false);
    }
  }, [activeWar]);

  useEffect(() => {
    let active = true;
    void Promise.resolve().then(() => {
      if (active) void refreshProfiles();
    });
    return () => {
      active = false;
    };
  }, [refreshProfiles]);

  useEffect(() => {
    let active = true;
    void Promise.resolve().then(() => {
      if (!active) return;
      if (activeProfileId !== null) {
        void refreshWorkspace(activeProfileId);
      } else {
        setWorkspace(null);
      }
    });
    return () => {
      active = false;
    };
  }, [activeProfileId, refreshWorkspace]);

  const runMutation = useCallback(
    async <T,>(fn: () => Promise<T>): Promise<T> => {
      setIsMutating(true);
      setErrorMessage(null);
      try {
        return await fn();
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Module 3 operation failed.';
        setErrorMessage(msg);
        throw err;
      } finally {
        setIsMutating(false);
      }
    },
    []
  );

  const createProfile = useCallback(
    async (payload: VillageProfileCreateInput) => {
      return runMutation(async () => {
        const created = await villageProgressionApi.createProfile({
          ...payload,
          war_id: payload.war_id !== undefined ? payload.war_id : activeWar?.id ?? null,
        });
        await refreshProfiles();
        setActiveProfileId(created.id);
        await refreshWorkspace(created.id);
        return created;
      });
    },
    [activeWar?.id, refreshProfiles, refreshWorkspace, runMutation]
  );

  const updateProfile = useCallback(
    async (profileId: number, payload: VillageProfileUpdateInput) => {
      return runMutation(async () => {
        const updated = await villageProgressionApi.updateProfile(profileId, payload);
        await refreshProfiles();
        await refreshWorkspace(profileId);
        return updated;
      });
    },
    [refreshProfiles, refreshWorkspace, runMutation]
  );

  const deleteProfile = useCallback(
    async (profileId: number) => {
      await runMutation(async () => {
        await villageProgressionApi.deleteProfile(profileId);
        if (activeProfileIdRef.current === profileId) {
          setActiveProfileId(null);
        }
        await refreshProfiles();
      });
    },
    [refreshProfiles, runMutation]
  );

  const requireActiveId = () => {
    if (!activeProfileIdRef.current) {
      throw new Error('Create or select a Village Profile first.');
    }
    return activeProfileIdRef.current;
  };

  const addResourceSnapshot = useCallback(
    async (payload: {
      gold?: number | null;
      elixir?: number | null;
      dark_elixir?: number | null;
      gems?: number | null;
      notes?: string | null;
    }) => {
      const pid = requireActiveId();
      await runMutation(async () => {
        await villageProgressionApi.addResourceSnapshot({ profile_id: pid, ...payload });
        await refreshWorkspace(pid);
      });
    },
    [refreshWorkspace, runMutation]
  );

  const addUpgradeItem = useCallback(
    async (payload: Omit<VillageUpgradeItemCreateInput, 'profile_id'>) => {
      const pid = requireActiveId();
      await runMutation(async () => {
        await villageProgressionApi.addUpgradeItem({ profile_id: pid, ...payload });
        await refreshWorkspace(pid);
      });
    },
    [refreshWorkspace, runMutation]
  );

  const updateUpgradeItem = useCallback(
    async (
      itemId: number,
      payload: Partial<Omit<VillageUpgradeItemCreateInput, 'profile_id'>> & {
        clear_builder_slot?: boolean;
      }
    ) => {
      const pid = requireActiveId();
      await runMutation(async () => {
        await villageProgressionApi.updateUpgradeItem(itemId, payload);
        await refreshWorkspace(pid);
      });
    },
    [refreshWorkspace, runMutation]
  );

  const deleteUpgradeItem = useCallback(
    async (itemId: number) => {
      const pid = requireActiveId();
      await runMutation(async () => {
        await villageProgressionApi.deleteUpgradeItem(itemId);
        await refreshWorkspace(pid);
      });
    },
    [refreshWorkspace, runMutation]
  );

  const createMemory = useCallback(
    async (payload: {
      category: MemoryCategory;
      title: string;
      verification_status?: MemoryVerificationStatus;
      content: Record<string, unknown>;
      visual_session_id?: number | null;
    }) => {
      const pid = activeProfileIdRef.current;
      await runMutation(async () => {
        await villageProgressionApi.createMemory({
          profile_id: pid,
          war_id: activeWar?.id ?? null,
          ...payload,
        });
        if (pid) await refreshWorkspace(pid);
      });
    },
    [activeWar?.id, refreshWorkspace, runMutation]
  );

  const updateMemory = useCallback(
    async (
      memoryId: number,
      payload: {
        title?: string;
        category?: MemoryCategory;
        verification_status?: MemoryVerificationStatus;
        content?: Record<string, unknown>;
        correction_note?: string | null;
      }
    ) => {
      const pid = activeProfileIdRef.current;
      await runMutation(async () => {
        await villageProgressionApi.updateMemory(memoryId, payload);
        if (pid) await refreshWorkspace(pid);
      });
    },
    [refreshWorkspace, runMutation]
  );

  const deleteMemory = useCallback(
    async (memoryId: number) => {
      const pid = activeProfileIdRef.current;
      await runMutation(async () => {
        await villageProgressionApi.deleteMemory(memoryId);
        if (pid) await refreshWorkspace(pid);
      });
    },
    [refreshWorkspace, runMutation]
  );

  const syncMemories = useCallback(
    async (visualSessionId?: number | null) => {
      const pid = activeProfileIdRef.current;
      await runMutation(async () => {
        await villageProgressionApi.syncMemories({
          profile_id: pid,
          war_id: activeWar?.id ?? null,
          visual_session_id: visualSessionId ?? null,
        });
        if (pid) await refreshWorkspace(pid);
      });
    },
    [activeWar?.id, refreshWorkspace, runMutation]
  );

  const generateEconomyPlan = useCallback(
    async (useLlmEnrichment = false) => {
      const pid = requireActiveId();
      await runMutation(async () => {
        await villageProgressionApi.generateEconomyPlan({
          profile_id: pid,
          war_id: activeWar?.id ?? null,
          use_llm_enrichment: useLlmEnrichment,
        });
        await refreshWorkspace(pid);
      });
    },
    [activeWar?.id, refreshWorkspace, runMutation]
  );

  const runChiefReview = useCallback(
    async (visualSessionId?: number | null, useLlmEnrichment = false) => {
      const pid = activeProfileIdRef.current;
      await runMutation(async () => {
        await villageProgressionApi.runChiefReview({
          profile_id: pid,
          war_id: activeWar?.id ?? null,
          visual_session_id: visualSessionId ?? null,
          use_llm_enrichment: useLlmEnrichment,
        });
        if (pid) await refreshWorkspace(pid);
      });
    },
    [activeWar?.id, refreshWorkspace, runMutation]
  );

  const runOrchestration = useCallback(
    async (visualSessionId?: number | null, useLlmEnrichment = false) => {
      const pid = requireActiveId();
      await runMutation(async () => {
        await villageProgressionApi.orchestrate({
          profile_id: pid,
          war_id: activeWar?.id ?? null,
          visual_session_id: visualSessionId ?? null,
          sync_memories: true,
          use_llm_enrichment: useLlmEnrichment,
        });
        await refreshWorkspace(pid);
      });
    },
    [activeWar?.id, refreshWorkspace, runMutation]
  );

  return (
    <Module3Context.Provider
      value={{
        profiles,
        activeProfileId,
        setActiveProfileId,
        workspace,
        isLoading,
        isMutating,
        errorMessage,
        clearError: () => setErrorMessage(null),
        refreshProfiles,
        refreshWorkspace,
        createProfile,
        updateProfile,
        deleteProfile,
        addResourceSnapshot,
        addUpgradeItem,
        updateUpgradeItem,
        deleteUpgradeItem,
        createMemory,
        updateMemory,
        deleteMemory,
        syncMemories,
        generateEconomyPlan,
        runChiefReview,
        runOrchestration,
      }}
    >
      {children}
    </Module3Context.Provider>
  );
}

export function useModule3(): Module3ContextValue {
  const ctx = useContext(Module3Context);
  if (!ctx) {
    throw new Error('useModule3 must be used within Module3Provider');
  }
  return ctx;
}
