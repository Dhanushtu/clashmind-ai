import { Cpu, Database, Eye, Settings2, ShieldAlert } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useWarRoom } from '../../app/WarRoomContext';
import { GamePanel, StonePanel } from '../../components/game/GamePanels';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { useVisualLab } from '../attack-lab/VisualLabContext';

export function SettingsView() {
  const { health, moduleStatuses, intelligenceReport } = useWarRoom();
  const { capabilities, sessionDetail, refreshSessions } = useVisualLab();
  const [compactHud, setCompactHud] = useState<boolean>(() => {
    try {
      return localStorage.getItem('clashmind_compact_hud') === 'true';
    } catch {
      return false;
    }
  });

  useEffect(() => {
    void refreshSessions();
  }, [refreshSessions]);

  function toggleCompactHud(next: boolean) {
    setCompactHud(next);
    try {
      localStorage.setItem('clashmind_compact_hud', String(next));
    } catch {
      // Ignore storage restricted context
    }
  }

  return (
    <div className="space-y-6">
      <GamePanel
        title="Citadel Settings & Runtime Diagnostics"
        subtitle="Inspect honest backend status, CV detector configuration, Gemini adapter disclosure, and UI preferences."
        badge={<Settings2 className="h-4 w-4 text-amber-300" />}
      >
        <div className="grid gap-4 md:grid-cols-2">
          <StonePanel title="Database & API Link" badge={<Database className="h-4 w-4 text-sky-300" />}>
            <div className="space-y-2 font-mono text-xs text-slate-200">
              <div className="flex justify-between">
                <span className="text-slate-400">Connectivity:</span>
                <StatusBadge tone={health?.database_connected ? 'green' : 'red'}>
                  {health?.database_connected ? 'ONLINE' : 'OFFLINE'}
                </StatusBadge>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">SQLite Dialect:</span>
                <span>{health?.database_dialect ?? 'unknown'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Schema Version:</span>
                <span className="truncate">{health?.schema_version ?? 'unknown'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Environment:</span>
                <span>{health?.environment ?? 'development'}</span>
              </div>
            </div>
          </StonePanel>

          <StonePanel title="AI & Computer Vision Providers" badge={<Cpu className="h-4 w-4 text-purple-300" />}>
            <div className="space-y-2 text-xs text-slate-200">
              <div>
                <span className="font-mono text-slate-400">Module 1 Processor: </span>
                <span className="font-mono text-sky-200">
                  {intelligenceReport?.gemini_adapter_status ?? 'deterministic_only'}
                </span>
              </div>
              <div>
                <span className="font-mono text-slate-400">Module 2 Gemini Mode: </span>
                <StatusBadge tone={sessionDetail?.llm_status.configured ? 'blue' : 'slate'}>
                  {sessionDetail?.llm_status.mode ?? 'deterministic_baseline'}
                </StatusBadge>
              </div>
              <div>
                <span className="font-mono text-slate-400">Scout CV Mode: </span>
                <StatusBadge tone={capabilities?.automatic_model_available ? 'green' : 'amber'}>
                  {capabilities?.detector_mode ?? 'human_assisted_cv_pipeline'}
                </StatusBadge>
              </div>
              <p className="text-[11px] text-slate-400">
                API keys (GEMINI_API_KEY, CoC API tokens) are kept strictly server-side and never exposed to the browser bundle.
              </p>
            </div>
          </StonePanel>
        </div>
      </GamePanel>

      <div className="grid gap-6 md:grid-cols-2">
        <StonePanel title="Module Contract Boundaries" badge={<ShieldAlert className="h-4 w-4 text-amber-300" />}>
          <div className="space-y-2.5 text-xs">
            {moduleStatuses.map((mod) => (
              <div
                key={mod.module_id}
                className="rounded-lg border border-white/10 bg-black/30 p-3"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-amber-100">{mod.name}</span>
                  <StatusBadge tone={mod.implemented ? 'green' : 'slate'}>
                    {mod.implemented ? 'LIVE' : 'PLANNED'}
                  </StatusBadge>
                </div>
                <p className="mt-1 text-[11px] text-slate-300">{mod.status_note}</p>
              </div>
            ))}
          </div>
        </StonePanel>

        <StonePanel title="Display Preferences" badge={<Eye className="h-4 w-4 text-emerald-300" />}>
          <div className="flex items-center justify-between rounded-lg border border-white/10 bg-black/30 p-3 text-xs text-slate-200">
            <label htmlFor="compact-hud-toggle" className="cursor-pointer pr-4">
              <span className="block font-semibold">Compact Resource Bar Preference</span>
              <span className="block text-[11px] text-slate-400">
                Saved locally in browser storage without modifying backend settings.
              </span>
            </label>
            <input
              id="compact-hud-toggle"
              type="checkbox"
              checked={compactHud}
              onChange={(e) => toggleCompactHud(e.target.checked)}
              className="h-4 w-4 shrink-0 cursor-pointer accent-amber-400"
            />
          </div>
        </StonePanel>
      </div>
    </div>
  );
}
