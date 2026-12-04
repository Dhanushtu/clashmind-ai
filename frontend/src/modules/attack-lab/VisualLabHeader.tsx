import { AlertTriangle, CheckCircle2, Play, RefreshCw, Sparkles } from 'lucide-react';
import { useWarRoom } from '../../app/WarRoomContext';
import { ErrorBanner } from '../../components/ui/ErrorBanner';
import { StatusBadge } from '../../components/ui/StatusBadge';
import type { ScreenId } from '../../types/warRoom';
import { AgentCommandPanel } from '../agents/AgentCommandPanel';
import { useVisualLab } from './VisualLabContext';

export function VisualLabHeader({ subtitle }: { subtitle: string }) {
  const { setActiveScreen } = useWarRoom();
  const {
    sessions,
    activeSessionId,
    setActiveSessionId,
    sessionDetail,
    capabilities,
    isLabLoading,
    isLabBusy,
    labError,
    clearLabError,
    refreshSessions,
    orchestratePipeline,
  } = useVisualLab();

  const hasMedia = Boolean(sessionDetail?.active_media || (sessionDetail?.media_assets.length ?? 0) > 0);
  const confirmedCount = (sessionDetail?.detections ?? []).filter(
    (d) => d.verification_status === 'confirmed' && d.building_class !== 'unclassified_structure'
  ).length;
  const hasThreat = Boolean(sessionDetail?.threat_map);
  const hasArmy = Boolean(sessionDetail?.army_config);
  const hasPlan = (sessionDetail?.strategies.length ?? 0) > 0;
  const hasVal = (sessionDetail?.validation_reports.length ?? 0) > 0;
  const hasBlueprint = Boolean(sessionDetail?.latest_blueprint);

  const workflowSteps: Array<{ label: string; done: boolean; screen: ScreenId }> = [
    { label: '1. Media', done: hasMedia, screen: 'visual-war-room' },
    { label: '2. Scout', done: (sessionDetail?.detections.length ?? 0) > 0, screen: 'scout-intelligence' },
    { label: '3. Threat', done: hasThreat, screen: 'threat-map' },
    { label: '4. Army', done: hasArmy, screen: 'army-config' },
    { label: '5. Plan & Audit', done: hasPlan && hasVal, screen: hasPlan ? 'red-team-critic' : 'battle-tactician' },
    { label: '6. Blueprint', done: hasBlueprint, screen: 'attack-blueprint' },
  ];

  const missingPrereq = !activeSessionId
    ? 'Create a visual session on Screen 1.'
    : !hasMedia
      ? 'Upload a base screenshot or video on Visual War Room.'
      : confirmedCount === 0
        ? 'Run Scout and label/confirm key buildings on Scout Intelligence.'
        : !hasThreat
          ? 'Generate Threat Map from confirmed defenses.'
          : !hasArmy
            ? 'Configure your real available troops, heroes & spells on Army Configuration.'
            : !hasPlan
              ? 'Generate tactical plans or run Chained Agent Pipeline.'
              : null;

  return (
    <div className="space-y-3">
      <ErrorBanner message={labError} onDismiss={clearLabError} />
      <section className="game-panel-forest p-4">
        <div className="flex flex-col justify-between gap-3 lg:flex-row lg:items-center">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge tone="green">MODULE 2 // VISUAL ATTACK LAB</StatusBadge>
              {capabilities && (
                <StatusBadge tone={capabilities.automatic_model_available ? 'green' : 'amber'}>
                  {capabilities.automatic_model_available
                    ? 'AUTO CV CLASSIFIER READY'
                    : 'HUMAN-ASSISTED CV PIPELINE'}
                </StatusBadge>
              )}
              {sessionDetail && (
                <StatusBadge tone={sessionDetail.llm_status.configured ? 'blue' : 'slate'}>
                  <Sparkles className="h-3 w-3" />
                  {sessionDetail.llm_status.configured
                    ? `Gemini (${sessionDetail.llm_status.model})`
                    : 'Deterministic Baseline Only'}
                </StatusBadge>
              )}
            </div>
            <p className="text-xs text-slate-300">{subtitle}</p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {sessions.length > 0 ? (
              <select
                aria-label="Active Visual Lab Session"
                value={activeSessionId ?? ''}
                onChange={(e) => {
                  const id = Number(e.target.value);
                  if (id > 0) setActiveSessionId(id);
                }}
                className="rounded-lg border-2 border-[#78532a] bg-[#161a14] px-2.5 py-1.5 font-mono text-xs text-amber-100 focus:border-amber-400 focus:outline-none"
              >
                {sessions.map((s) => (
                  <option key={s.id} value={s.id}>
                    Session #{s.id} · {s.title} [{s.status}]
                  </option>
                ))}
              </select>
            ) : (
              <button
                type="button"
                onClick={() => setActiveScreen('visual-war-room')}
                className="inline-flex items-center gap-1.5 rounded-lg border-2 border-amber-400/60 bg-amber-500/20 px-3 py-1.5 font-mono text-xs text-amber-100"
              >
                <AlertTriangle className="h-3.5 w-3.5" />
                Create Visual Session First
              </button>
            )}

            {activeSessionId && hasMedia && (
              <button
                type="button"
                onClick={() => void orchestratePipeline({ max_revisions: 2, use_llm_enrichment: true }).catch(() => {})}
                disabled={isLabBusy}
                className="inline-flex items-center gap-1.5 rounded-lg border-2 border-amber-300/80 border-b-4 border-b-amber-800 bg-gradient-to-b from-amber-300 via-amber-400 to-amber-600 px-3 py-1.5 font-mono text-xs font-bold text-amber-950 hover:brightness-105 disabled:opacity-50"
              >
                <Play className="h-3.5 w-3.5" />
                Run Chained Agent Pipeline
              </button>
            )}

            <button
              type="button"
              onClick={() => void refreshSessions()}
              disabled={isLabLoading}
              className="inline-flex items-center gap-1.5 rounded-lg border-2 border-slate-500 border-b-4 border-b-slate-800 bg-gradient-to-b from-slate-600 to-slate-700 px-3 py-1.5 font-mono text-xs font-semibold text-white hover:brightness-110 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${isLabLoading ? 'animate-spin' : ''}`} />
              Refresh Lab
            </button>
          </div>
        </div>

        {/* Guided Module 2 Stepper & Prerequisite Status */}
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-emerald-500/20 pt-2.5">
          <div className="flex flex-wrap items-center gap-1.5">
            {workflowSteps.map((st) => (
              <button
                key={st.label}
                type="button"
                onClick={() => setActiveScreen(st.screen)}
                className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 font-mono text-[10px] transition ${
                  st.done
                    ? 'border-emerald-500/45 bg-emerald-500/15 text-emerald-200'
                    : 'border-slate-700 bg-black/30 text-slate-300 hover:border-amber-400/50'
                }`}
              >
                {st.done && <CheckCircle2 className="h-2.5 w-2.5 text-emerald-400" />}
                {st.label}
              </button>
            ))}
          </div>
          {missingPrereq && (
            <span className="font-mono text-[10px] text-amber-200/90">
              Next Prerequisite: {missingPrereq}
            </span>
          )}
        </div>
      </section>

      <AgentCommandPanel
        title="Visual Lab War Council"
        subtitle="Scout, Battle Tactician, Red Team & Critic track live session telemetry"
        agentIds={['scout', 'battle_tactician', 'red_team', 'critic']}
        layout="strip"
      />
    </div>
  );
}
