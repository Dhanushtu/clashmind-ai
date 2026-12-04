import { CheckCircle2, RefreshCw, ShieldAlert, ShieldCheck, XCircle } from 'lucide-react';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { useVisualLab } from './VisualLabContext';
import { VisualLabHeader } from './VisualLabHeader';
import { VisualProvenanceBadge } from './VisualProvenanceBadge';

export function RedTeamCriticView() {
  const {
    activeSessionId,
    sessionDetail,
    selectedStrategyId,
    setSelectedStrategyId,
    isLabBusy,
    runRedTeam,
    runCritic,
    validateStrategy,
    reviseStrategy,
  } = useVisualLab();

  const strategies = sessionDetail?.strategies ?? [];
  const activeStratId = selectedStrategyId ?? strategies[0]?.id ?? null;
  const findings = (sessionDetail?.red_team_findings ?? []).filter(
    (f) => f.strategy_id === activeStratId
  );
  const latestCritic = (sessionDetail?.critic_reviews ?? []).find(
    (c) => c.strategy_id === activeStratId
  );
  const latestVal = (sessionDetail?.validation_reports ?? []).find(
    (v) => v.strategy_id === activeStratId
  );

  function validationTone(status: string): 'green' | 'amber' | 'red' {
    if (status === 'VALID') return 'green';
    if (status === 'INVALID') return 'red';
    return 'amber';
  }

  return (
    <div className="space-y-6">
      <VisualLabHeader subtitle="Screen 6 // Stress-test strategies via Red Team adversarial findings, independent Critic verification, and the strictly non-LLM Deterministic Strategy Validator." />

      {!activeSessionId ? (
        <div className="game-panel-stone p-8 text-center text-xs text-slate-300">
          Select or create a Visual Session first.
        </div>
      ) : strategies.length === 0 ? (
        <div className="game-panel-stone border-dashed p-8 text-center text-xs text-slate-300">
          Generate tactical strategies on Screen 5 first.
        </div>
      ) : (
        <div className="space-y-5">
          {/* Action Bar */}
          <div className="game-panel-forest flex flex-wrap items-center justify-between gap-3 p-4">
            <select
              aria-label="Select Strategy to Challenge"
              value={activeStratId ?? ''}
              onChange={(e) => setSelectedStrategyId(Number(e.target.value))}
              className="rounded border border-slate-700 bg-[#080d1a] px-3 py-1.5 text-xs text-slate-100"
            >
              {strategies.map((s) => (
                <option key={s.id} value={s.id}>
                  #{s.id} · {s.name}
                </option>
              ))}
            </select>

            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={isLabBusy || !activeStratId}
                onClick={() => void runRedTeam(activeStratId ?? undefined).catch(() => {})}
                className="inline-flex items-center gap-1.5 rounded-lg border-2 border-rose-300/70 border-b-4 border-b-rose-900 bg-gradient-to-b from-rose-500 to-rose-700 px-3 py-1.5 text-xs font-bold text-white shadow hover:brightness-105 disabled:opacity-50"
              >
                <ShieldAlert className="h-3.5 w-3.5" />
                Run Red Team
              </button>
              <button
                type="button"
                disabled={isLabBusy || !activeStratId}
                onClick={() => void runCritic(activeStratId ?? undefined).catch(() => {})}
                className="inline-flex items-center gap-1.5 rounded-lg border-2 border-amber-300/80 border-b-4 border-b-amber-800 bg-gradient-to-b from-amber-300 via-amber-400 to-amber-600 px-3 py-1.5 text-xs font-bold text-amber-950 shadow hover:brightness-105 disabled:opacity-50"
              >
                Run Critic Review
              </button>
              <button
                type="button"
                disabled={isLabBusy || !activeStratId}
                onClick={() => void validateStrategy(activeStratId ?? undefined).catch(() => {})}
                className="inline-flex items-center gap-1.5 rounded-lg border-2 border-sky-300/70 border-b-4 border-b-blue-900 bg-gradient-to-b from-sky-400 to-blue-700 px-3 py-1.5 text-xs font-bold text-white shadow hover:brightness-105 disabled:opacity-50"
              >
                <ShieldCheck className="h-3.5 w-3.5" />
                Run Deterministic Validator
              </button>
              <button
                type="button"
                disabled={isLabBusy || !activeStratId}
                onClick={() => void reviseStrategy(activeStratId ?? undefined).catch(() => {})}
                className="inline-flex items-center gap-1.5 rounded-lg border-2 border-emerald-300/70 border-b-4 border-b-emerald-900 bg-gradient-to-b from-emerald-400 to-emerald-600 px-3 py-1.5 text-xs font-bold text-white shadow hover:brightness-105 disabled:opacity-50"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Revise Strategy
              </button>
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-3">
            {/* Column 1: Red Team */}
            <div className="game-panel-stone space-y-3 border-rose-700/40 p-4">
              <div className="flex items-center justify-between">
                <h3 className="font-game-display text-xs font-bold tracking-wider text-rose-300 uppercase">
                  Red Team Findings ({findings.length})
                </h3>
              </div>
              {findings.length === 0 ? (
                <p className="text-xs text-slate-500">Click &ldquo;Run Red Team&rdquo; to inspect risks &amp; predicted trap pockets.</p>
              ) : (
                findings.map((f) => (
                  <div key={f.id} className="space-y-1.5 rounded border border-slate-800 bg-[#080d1a] p-3 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-1">
                      <StatusBadge tone={f.severity === 'critical' ? 'red' : f.severity === 'high' ? 'amber' : 'blue'}>
                        {f.severity} · {f.category}
                      </StatusBadge>
                      <StatusBadge tone="amber">{f.trap_classification}</StatusBadge>
                    </div>
                    <p className="font-medium text-slate-200">{f.risk_explanation}</p>
                    <p className="text-[11px] text-emerald-300/90">Mitigation: {f.mitigation}</p>
                    <div className="flex items-center justify-between pt-1">
                      <VisualProvenanceBadge tag={f.provenance_tag} />
                      {f.rejects_strategy && <StatusBadge tone="red">REJECTS PLAN</StatusBadge>}
                    </div>
                  </div>
                ))
              )}
            </div>

            {/* Column 2: Critic Agent */}
            <div className="game-panel-stone space-y-3 border-amber-700/40 p-4">
              <div className="flex items-center justify-between">
                <h3 className="font-game-display text-xs font-bold tracking-wider text-amber-300 uppercase">
                  Critic Verification
                </h3>
                {latestCritic && (
                  <StatusBadge
                    tone={
                      latestCritic.review_status === 'accept'
                        ? 'green'
                        : latestCritic.review_status === 'reject'
                          ? 'red'
                          : 'amber'
                    }
                  >
                    {latestCritic.review_status}
                  </StatusBadge>
                )}
              </div>
              {!latestCritic ? (
                <p className="text-xs text-slate-500">Click &ldquo;Run Critic Review&rdquo; to verify claims vs evidence.</p>
              ) : (
                <div className="space-y-2.5 text-xs">
                  <p className="rounded border border-slate-800 bg-[#080d1a] p-2.5 text-slate-200">
                    {latestCritic.critique_summary}
                  </p>
                  <div className="rounded border border-slate-800 bg-[#080d1a] p-2.5">
                    <div className="font-semibold text-emerald-300">Verified Strengths</div>
                    <ul className="mt-1 list-disc pl-4 text-[11px] text-slate-300">
                      {latestCritic.verified_strengths.map((s, i) => (
                        <li key={i}>{s}</li>
                      ))}
                    </ul>
                  </div>
                  {latestCritic.contradictions.length > 0 && (
                    <div className="rounded border border-rose-500/40 bg-rose-500/10 p-2.5">
                      <div className="font-semibold text-rose-300">Contradictions Found</div>
                      <ul className="mt-1 list-disc pl-4 text-[11px] text-rose-100">
                        {latestCritic.contradictions.map((c, i) => (
                          <li key={i}>{c}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  <div className="rounded border border-slate-800 bg-[#080d1a] p-2.5">
                    <div className="font-semibold text-amber-300">Required Corrections &amp; Unresolved Uncertainty</div>
                    <ul className="mt-1 list-disc pl-4 text-[11px] text-slate-300">
                      {latestCritic.required_corrections.map((r, i) => (
                        <li key={`rc-${i}`}>{r}</li>
                      ))}
                      {latestCritic.unresolved_uncertainty.map((u, i) => (
                        <li key={`uu-${i}`} className="text-slate-400">
                          {u}
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              )}
            </div>

            {/* Column 3: Deterministic Validator */}
            <div className="space-y-3 rounded-lg border border-slate-800 bg-[#0b1222]/90 p-4">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-semibold text-sky-300 uppercase">Deterministic Validator</h3>
                {latestVal && (
                  <div className="flex items-center gap-1.5">
                    {latestVal.verdict && (
                      <StatusBadge tone={validationTone(latestVal.status)}>
                        {latestVal.verdict}
                      </StatusBadge>
                    )}
                    <StatusBadge tone={validationTone(latestVal.status)}>{latestVal.status}</StatusBadge>
                  </div>
                )}
              </div>
              {!latestVal ? (
                <p className="text-xs text-slate-500">
                  Run Deterministic Validator to verify troop/spell housing, coordinates, and isolation invariants.
                </p>
              ) : (
                <div className="space-y-2 text-xs">
                  {latestVal.blocking_errors.length > 0 && (
                    <div className="rounded border border-rose-500/40 bg-rose-500/10 p-2.5 text-rose-200">
                      {latestVal.blocking_errors.map((err, i) => (
                        <div key={i}>Blocking Error: {err}</div>
                      ))}
                    </div>
                  )}
                  {latestVal.checks.map((chk) => (
                    <div
                      key={chk.check_name}
                      className="flex items-start gap-2 rounded border border-slate-800 bg-[#080d1a] p-2.5"
                    >
                      {chk.passed ? (
                        <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                      ) : (
                        <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
                      )}
                      <div>
                        <div className="font-mono text-[11px] text-slate-200">{chk.check_name}</div>
                        <div className="text-[11px] text-slate-400">{chk.message}</div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {sessionDetail?.latest_orchestration && (
            <div className="game-panel-forest space-y-2.5 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="font-game-display text-xs font-bold tracking-wider text-amber-200 uppercase">
                  Chained Multi-Agent Orchestration Ledger ({sessionDetail.latest_orchestration.status})
                </h3>
                <StatusBadge tone="amber">
                  Revisions Performed: {sessionDetail.latest_orchestration.revisions_performed}
                </StatusBadge>
              </div>
              <div className="grid gap-2 md:grid-cols-2 lg:grid-cols-4">
                {sessionDetail.latest_orchestration.steps.map((st, idx) => (
                  <div key={`${st.stage}-${idx}`} className="rounded border border-emerald-500/25 bg-black/35 p-2.5 text-xs">
                    <div className="flex items-center justify-between gap-1">
                      <span className="font-semibold text-amber-100">{st.agent_name}</span>
                      <StatusBadge
                        tone={
                          st.status === 'FAILED'
                            ? 'red'
                            : st.status === 'REVISED'
                              ? 'amber'
                              : st.status === 'SKIPPED'
                                ? 'slate'
                                : 'green'
                        }
                      >
                        {st.status}
                      </StatusBadge>
                    </div>
                    <p className="mt-1 text-[11px] text-slate-300">{st.summary}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
