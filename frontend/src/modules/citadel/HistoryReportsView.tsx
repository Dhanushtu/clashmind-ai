import { Download, FileText, History, Layers, Shield } from 'lucide-react';
import { useEffect } from 'react';
import { useWarRoom } from '../../app/WarRoomContext';
import { GameButton, GoldButton } from '../../components/game/GameButton';
import { GamePanel, ParchmentPanel } from '../../components/game/GamePanels';
import { useVisualLab } from '../attack-lab/VisualLabContext';
import { useAgentRuntimeStates } from '../agents/useAgentRuntimeStates';
import { AgentPortrait } from '../agents/AgentPortrait';
import { useModule3 } from '../village-progression/Module3Context';

export function HistoryReportsView() {
  const { activeWar, history, setActiveScreen, setSelectedHistoryRunId } = useWarRoom();
  const { sessions, setActiveSessionId, refreshSessions } = useVisualLab();
  const { profiles, workspace, setActiveProfileId } = useModule3();
  const { byId } = useAgentRuntimeStates();

  useEffect(() => {
    void refreshSessions();
  }, [refreshSessions]);

  function handleExportBundle() {
    const bundle = {
      exported_at: new Date().toISOString(),
      war: activeWar,
      optimization_history: history,
      visual_lab_sessions: sessions,
      village_profiles: profiles,
      module3_workspace: workspace,
      note: 'Actual persisted records from ClashMind AI SQLite backend across Modules 1, 2, and 3.',
    };
    const blob = new Blob([JSON.stringify(bundle, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `clashmind-war-${activeWar?.id ?? 'report'}-chronicle.json`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="space-y-6">
      <GamePanel
        title="History & War Chronicle Reports"
        subtitle="Persisted SQLite optimization runs (Module 1) and visual scouting sessions (Module 2) retrieved live from backend."
        headerRight={
          <GoldButton
            size="sm"
            icon={<Download className="h-3.5 w-3.5" />}
            onClick={handleExportBundle}
          >
            Export JSON Chronicle
          </GoldButton>
        }
      >
        <div className="flex flex-wrap items-center gap-4 rounded-xl border border-teal-500/30 bg-black/35 p-3">
          <AgentPortrait profile={byId.memory.profile} status={byId.memory.status} size="md" />
          <div className="text-xs text-slate-200">
            <div className="font-game-display font-bold text-teal-200">
              Memory Agent Archive Ledger
            </div>
            <p className="mt-0.5 text-slate-300">
              Currently indexing <span className="font-mono font-semibold text-amber-200">{history.length}</span> persisted optimization run(s) and{' '}
              <span className="font-mono font-semibold text-emerald-200">{sessions.length}</span> Visual Attack Lab session(s) for active War.
            </p>
          </div>
        </div>
      </GamePanel>

      <div className="grid gap-6 lg:grid-cols-2">
        <ParchmentPanel
          title={`OR-Tools Optimization Scrolls (${history.length})`}
          badge={<History className="h-4 w-4 text-[#6d4b23]" />}
        >
          {history.length === 0 ? (
            <p className="text-xs text-[#61421e]">
              No optimization runs stored yet for this War. Run the Optimizer in Module 1 first.
            </p>
          ) : (
            <div className="space-y-2.5">
              {history.map((run) => (
                <div
                  key={run.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#a97f3c]/40 bg-white/55 px-3 py-2.5 text-xs"
                >
                  <div>
                    <div className="font-bold text-[#38230e]">
                      Scroll #{run.id} · {run.solver_status}
                    </div>
                    <div className="font-mono text-[11px] text-[#5e4021]">
                      OR-Tools {run.total_utility.toFixed(2)} vs Greedy {run.greedy_total_utility.toFixed(2)} ·{' '}
                      {new Date(run.created_at).toLocaleString()}
                    </div>
                  </div>
                  <GameButton
                    tone="royal"
                    size="xs"
                    icon={<FileText className="h-3 w-3" />}
                    onClick={() => {
                      setSelectedHistoryRunId(run.id);
                      setActiveScreen('evaluation');
                    }}
                  >
                    Inspect Run
                  </GameButton>
                </div>
              ))}
            </div>
          )}
        </ParchmentPanel>

        <ParchmentPanel
          title={`Visual Attack Lab Dossiers (${sessions.length})`}
          badge={<Layers className="h-4 w-4 text-[#6d4b23]" />}
        >
          {sessions.length === 0 ? (
            <p className="text-xs text-[#61421e]">
              No visual reconnaissance sessions saved yet. Create one in Visual War Room.
            </p>
          ) : (
            <div className="space-y-2.5">
              {sessions.map((s) => (
                <div
                  key={s.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#a97f3c]/40 bg-white/55 px-3 py-2.5 text-xs"
                >
                  <div>
                    <div className="font-bold text-[#38230e]">
                      Session #{s.id} · {s.title}
                    </div>
                    <div className="font-mono text-[11px] text-[#5e4021]">
                      Mode: {s.input_mode} · Status: {s.status} · {new Date(s.updated_at).toLocaleString()}
                    </div>
                  </div>
                  <GameButton
                    tone="emerald"
                    size="xs"
                    onClick={() => {
                      setActiveSessionId(s.id);
                      setActiveScreen('attack-blueprint');
                    }}
                  >
                    Open Blueprint
                  </GameButton>
                </div>
              ))}
            </div>
          )}
        </ParchmentPanel>
      </div>

      <ParchmentPanel
        title={`Module 3 Village Progression & Memory Profiles (${profiles.length})`}
        badge={<Shield className="h-4 w-4 text-[#6d4b23]" />}
      >
        {profiles.length === 0 ? (
          <p className="text-xs text-[#61421e]">
            No Village Profiles persisted yet. Create one in Module 3 Village Progression.
          </p>
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            {profiles.map((p) => (
              <div
                key={p.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#a97f3c]/40 bg-white/55 px-3 py-2.5 text-xs"
              >
                <div>
                  <div className="font-bold text-[#38230e]">
                    {p.player_name} · TH{p.town_hall} ({p.completeness.completeness_pct}% Complete)
                  </div>
                  <div className="font-mono text-[11px] text-[#5e4021]">
                    Goal: {p.progression_goal} · Builders: {p.completeness.available_builders_count}/{p.builders_total} free
                  </div>
                </div>
                <GameButton
                  tone="gold"
                  size="xs"
                  onClick={() => {
                    setActiveProfileId(p.id);
                    setActiveScreen('village-progression');
                  }}
                >
                  Open Village Command
                </GameButton>
              </div>
            ))}
          </div>
        )}
      </ParchmentPanel>
    </div>
  );
}
