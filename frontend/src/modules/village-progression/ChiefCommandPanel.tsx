import {
  AlertTriangle,
  CheckCircle2,
  Crown,
  GitCompare,
  Play,
  ShieldAlert,
} from 'lucide-react';
import { GameButton, GoldButton } from '../../components/game/GameButton';
import { GamePanel, ParchmentPanel, StonePanel } from '../../components/game/GamePanels';
import { StatusBadge } from '../../components/ui/StatusBadge';
import type {
  ChiefReviewerReport,
  Module3OrchestrationRun,
} from '../../types/warRoom';
import { useVisualLab } from '../attack-lab/VisualLabContext';
import { useModule3 } from './Module3Context';

function verdictTone(verdict: ChiefReviewerReport['overall_verdict']): 'green' | 'amber' | 'red' | 'slate' {
  switch (verdict) {
    case 'APPROVED':
      return 'green';
    case 'APPROVED_WITH_CONDITIONS':
      return 'amber';
    case 'CONFLICTS_DETECTED':
      return 'red';
    case 'INSUFFICIENT_DATA':
      return 'slate';
  }
}

export function ChiefCommandPanel({
  report,
  orchestration,
  selectedVisualSessionId,
  onSelectVisualSessionId,
}: {
  report: ChiefReviewerReport | null;
  orchestration: Module3OrchestrationRun | null;
  selectedVisualSessionId: number | null;
  onSelectVisualSessionId: (id: number | null) => void;
}) {
  const { sessions } = useVisualLab();
  const { runChiefReview, runOrchestration, isMutating } = useModule3();

  return (
    <div className="space-y-6">
      <GamePanel
        title="Chief Reviewer Cross-Module Command Center"
        subtitle="Audits War Allocation (Module 1), Visual Attack Lab (Module 2), and Village Economy + Memory (Module 3)."
        badge={
          report ? (
            <StatusBadge tone={verdictTone(report.overall_verdict)}>
              {report.overall_verdict} ({(report.confidence * 100).toFixed(0)}%)
            </StatusBadge>
          ) : (
            <StatusBadge tone="slate">NOT YET REVIEWED</StatusBadge>
          )
        }
        headerRight={
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Visual Attack Lab Session Scope"
              value={selectedVisualSessionId ?? ''}
              onChange={(e) =>
                onSelectVisualSessionId(e.target.value ? Number(e.target.value) : null)
              }
              className="rounded-lg border border-amber-500/35 bg-[#121a14] px-2.5 py-1.5 text-xs text-amber-50"
            >
              <option value="">Latest Visual Lab Session</option>
              {sessions.map((s) => (
                <option key={s.id} value={s.id}>
                  Visual #{s.id}: {s.title}
                </option>
              ))}
            </select>
            <GameButton
              size="sm"
              tone="royal"
              loading={isMutating}
              icon={<Crown className="h-3.5 w-3.5" />}
              onClick={() => void runChiefReview(selectedVisualSessionId, false)}
            >
              Run Chief Review Only
            </GameButton>
            <GoldButton
              size="sm"
              loading={isMutating}
              icon={<Play className="h-3.5 w-3.5" />}
              onClick={() => void runOrchestration(selectedVisualSessionId, false)}
            >
              Run Full 6-Stage Command Pipeline
            </GoldButton>
          </div>
        }
      >
        {!report ? (
          <p className="text-xs text-slate-200">
            Execute the Command Pipeline or Chief Review above to audit cross-module conflicts (such as Hero upgrades vs remaining War attacks, Lab priority vs War army, unvalidated Visual blueprints, and provisional timers).
          </p>
        ) : (
          <div className="space-y-4">
            <div className="rounded-xl border border-amber-500/35 bg-black/35 p-4 text-xs leading-relaxed text-amber-100">
              {report.executive_summary}
            </div>

            {/* Cross-Module Coverage Strip */}
            <div className="grid gap-3 md:grid-cols-3">
              {(['module_1', 'module_2', 'module_3'] as const).map((key) => {
                const modInfo = (report.cross_module_inputs?.[key] as Record<string, unknown> | undefined) ?? {};
                const present = Boolean(modInfo.present);
                return (
                  <div
                    key={key}
                    className="rounded-xl border border-slate-600/50 bg-black/30 p-3 text-xs"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-mono font-bold text-amber-200 uppercase">
                        {key.replace('_', ' ')}
                      </span>
                      <StatusBadge tone={present ? 'green' : 'amber'}>
                        {present ? 'AUDITED' : 'MISSING'}
                      </StatusBadge>
                    </div>
                    <pre className="mt-2 overflow-x-auto font-mono text-[10px] text-slate-300">
                      {JSON.stringify(modInfo, null, 2)}
                    </pre>
                  </div>
                );
              })}
            </div>

            {Boolean(report.cross_module_inputs?.signal_separation) && (
              <div className="rounded-xl border border-sky-500/35 bg-sky-950/25 p-3 text-xs">
                <div className="font-mono text-[11px] font-bold text-sky-200 uppercase">
                  Signal Provenance Separation (Statistical vs Visual vs Deterministic Game Data)
                </div>
                <pre className="mt-1.5 overflow-x-auto font-mono text-[10px] text-slate-200">
                  {JSON.stringify(report.cross_module_inputs.signal_separation, null, 2)}
                </pre>
              </div>
            )}
          </div>
        )}
      </GamePanel>

      {report && (
        <>
          <div className="grid gap-6 lg:grid-cols-2">
            {/* Conflicts Detected */}
            <StonePanel
              title={`Cross-Module Conflicts (${report.conflicts_detected.length})`}
              badge={<ShieldAlert className="h-4 w-4 text-rose-300" />}
            >
              {report.conflicts_detected.length === 0 ? (
                <p className="text-xs text-emerald-200">
                  No inter-module conflicts detected across active Module 1, 2, and 3 records.
                </p>
              ) : (
                <div className="space-y-3">
                  {report.conflicts_detected.map((c) => (
                    <div
                      key={c.conflict_id}
                      className="rounded-xl border border-rose-500/35 bg-[#200f14]/80 p-3 text-xs"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-bold text-rose-100">{c.title}</span>
                        <div className="flex items-center gap-1.5">
                          <StatusBadge tone={c.severity === 'high' ? 'red' : 'amber'}>
                            {c.severity}
                          </StatusBadge>
                          {c.modules_involved.map((m) => (
                            <StatusBadge key={m} tone="slate">{m}</StatusBadge>
                          ))}
                        </div>
                      </div>
                      <p className="mt-1.5 text-rose-100/85">{c.description}</p>
                      <ul className="mt-2 list-disc space-y-0.5 pl-4 font-mono text-[11px] text-amber-100/85">
                        {c.evidence.map((ev, i) => (
                          <li key={i}>{ev}</li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>
              )}
            </StonePanel>

            {/* Decisions Requiring Approval */}
            <StonePanel
              title={`Human Chief Decision Gates (${report.decisions_requiring_approval.length})`}
              badge={<AlertTriangle className="h-4 w-4 text-amber-300" />}
            >
              {report.decisions_requiring_approval.length === 0 ? (
                <p className="text-xs text-slate-300">
                  No critical human approval gates blocking execution.
                </p>
              ) : (
                <div className="space-y-3">
                  {report.decisions_requiring_approval.map((dec) => (
                    <div
                      key={dec.decision_id}
                      className="rounded-xl border border-amber-500/35 bg-[#241b0a]/80 p-3 text-xs"
                    >
                      <div className="font-bold text-amber-100">{dec.prompt}</div>
                      <p className="mt-1 text-[11px] text-amber-200/80">{dec.reason}</p>
                      <div className="mt-2 space-y-1">
                        {dec.options.map((opt) => (
                          <div key={opt} className="font-mono text-[11px] text-slate-200">
                            • {opt}{' '}
                            {opt === dec.default_safe_choice && (
                              <span className="text-emerald-300">(Recommended Safe Choice)</span>
                            )}
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </StonePanel>
          </div>

          {/* Unsupported Claims, Missing Info & Trade-Offs */}
          <div className="grid gap-6 lg:grid-cols-2">
            <ParchmentPanel title="Unsupported Claims & Missing Information">
              <div className="space-y-3 text-xs text-[#2b1d10]">
                <div>
                  <div className="font-bold text-[#4a2b0d]">Unsupported / Provisional Notices</div>
                  {report.unsupported_claims.length === 0 ? (
                    <p className="text-[#5e4021]">None flagged.</p>
                  ) : (
                    <ul className="mt-1 list-disc space-y-1 pl-4">
                      {report.unsupported_claims.map((u, i) => (
                        <li key={i}>{u}</li>
                      ))}
                    </ul>
                  )}
                </div>
                <div className="border-t border-[#a97f3c]/40 pt-2">
                  <div className="font-bold text-[#4a2b0d]">Missing Data Checklist</div>
                  {report.missing_information.length === 0 ? (
                    <p className="text-[#5e4021]">All required cross-module inputs provided.</p>
                  ) : (
                    <ul className="mt-1 list-disc space-y-1 pl-4">
                      {report.missing_information.map((m, i) => (
                        <li key={i}>{m}</li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            </ParchmentPanel>

            <ParchmentPanel
              title="Short-Term vs Long-Term Trade-Offs"
              badge={<GitCompare className="h-4 w-4 text-[#6d4b23]" />}
            >
              <div className="space-y-2.5 text-xs">
                {report.tradeoffs.map((t) => (
                  <div
                    key={t.topic}
                    className="rounded-lg border border-[#a97f3c]/40 bg-white/60 p-2.5 text-[#2b1d10]"
                  >
                    <div className="font-bold text-[#3f260f]">{t.topic}</div>
                    <div className="mt-1 text-[11px]">
                      <strong>Short-Term:</strong> {t.short_term_impact}
                    </div>
                    <div className="text-[11px]">
                      <strong>Long-Term:</strong> {t.long_term_impact}
                    </div>
                    <div className="mt-1 font-semibold text-emerald-900">
                      Balance: {t.recommended_balance}
                    </div>
                  </div>
                ))}
              </div>
            </ParchmentPanel>
          </div>
        </>
      )}

      {/* Orchestrated Multi-Agent Pipeline Execution Trace */}
      {orchestration && (
        <StonePanel
          title={`Orchestrated Command Pipeline Run #${orchestration.id} (${orchestration.status})`}
          subtitle={orchestration.pipeline_stages.join(' → ')}
        >
          <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
            {orchestration.agent_outputs.map((step) => (
              <div
                key={step.agent_id}
                className="rounded-xl border border-amber-500/30 bg-black/40 p-3 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-game-display font-bold text-amber-200 uppercase">
                    {step.agent_id.replace(/_/g, ' ')}
                  </span>
                  <StatusBadge
                    tone={
                      step.execution_status === 'COMPLETED'
                        ? 'green'
                        : step.execution_status === 'FAILED'
                          ? 'red'
                          : 'amber'
                    }
                  >
                    {step.execution_status}
                  </StatusBadge>
                </div>
                <p className="mt-1 text-[11px] text-slate-300">{step.task}</p>
                <div className="mt-2 font-mono text-[10px] text-amber-200/80">
                  Confidence: {(step.confidence * 100).toFixed(0)}% · Inputs: {step.input_references.join(', ')}
                </div>
                <ul className="mt-2 space-y-1 text-[11px] text-slate-200">
                  {step.findings.map((f, idx) => (
                    <li key={idx} className="flex items-start gap-1.5">
                      <CheckCircle2 className="mt-0.5 h-3 w-3 shrink-0 text-emerald-400" />
                      <span>{f}</span>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </StonePanel>
      )}
    </div>
  );
}
