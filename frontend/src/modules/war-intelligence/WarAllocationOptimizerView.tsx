import { Cpu, Loader2, Play, Scale } from 'lucide-react';
import { useState } from 'react';
import { useWarRoom } from '../../app/WarRoomContext';
import { MetricTile } from '../../components/ui/MetricTile';
import { ProvenanceTag } from '../../components/ui/ProvenanceTag';
import { StatusBadge, solverStatusTone } from '../../components/ui/StatusBadge';
import { getUnassignedAvailableTargets } from '../../types/warRoom';

export function WarAllocationOptimizerView() {
  const {
    players,
    targets,
    assessments,
    latestRun,
    isOptimizing,
    runOptimizer,
    setActiveScreen,
  } = useWarRoom();

  const [requireFullCoverage, setRequireFullCoverage] = useState(false);
  const [timeLimitSeconds, setTimeLimitSeconds] = useState(10);
  const [inputError, setInputError] = useState<string | null>(null);

  const assessmentMap = new Map(
    assessments.map((a) => [`${a.player_id}-${a.enemy_target_id}`, a])
  );
  const totalRemainingAttacks = players.reduce((sum, p) => sum + p.remaining_attacks, 0);
  const availableTargets = targets.filter((t) => t.is_available && t.attack_capacity > 0);
  const eligibleCount = assessments.filter((a) => a.is_eligible).length;

  async function handleOptimize() {
    setInputError(null);
    if (!Number.isFinite(timeLimitSeconds) || timeLimitSeconds < 0.1 || timeLimitSeconds > 60) {
      setInputError('Solver time limit must be between 0.1 and 60 seconds.');
      return;
    }
    await runOptimizer({
      require_full_target_coverage: requireFullCoverage,
      time_limit_seconds: timeLimitSeconds,
    });
  }

  return (
    <div className="space-y-6">
      {/* Pre-Flight Roster & Compatibility Input Summary */}
      <section className="game-panel-forest p-5">
        <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
          <div>
            <div className="flex items-center gap-2.5">
              <img
                src="/assets/agents/war-allocation-agent.png"
                alt="War Allocation Optimizer"
                className="h-9 w-9 rounded-lg border-2 border-amber-500/70 object-cover shadow"
              />
              <div>
                <div className="flex items-center gap-2">
                  <Cpu className="h-4 w-4 text-amber-300" />
                  <h2 className="font-game-display text-base font-bold tracking-wider text-amber-200 uppercase">
                    Google OR-Tools CP-SAT War Allocation Optimizer
                  </h2>
                </div>
                <p className="text-[11px] text-amber-200/75">
                  Vanguard Allocation Engine — Deterministic Global Utility Solver
                </p>
              </div>
            </div>
            <p className="mt-1 text-xs text-slate-400">
              Maximizes SUM(x[i,j] * U[i,j]) over binary decision variables subject to remaining
              attacks, target capacities, eligibility constraints, and duplicate-attack prevention.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <label className="flex items-center gap-2 rounded border border-slate-700 bg-[#070c17] px-3 py-2 text-xs text-slate-200">
              <input
                type="checkbox"
                checked={requireFullCoverage}
                onChange={(e) => setRequireFullCoverage(e.target.checked)}
                className="rounded border-slate-600 bg-slate-900 text-sky-500"
              />
              Require Full Target Coverage
            </label>

            <label className="flex items-center gap-2 rounded border border-slate-700 bg-[#070c17] px-3 py-2 font-mono text-xs text-slate-300">
              Limit(s):
              <input
                type="number"
                min={1}
                max={60}
                value={timeLimitSeconds}
                onChange={(e) => setTimeLimitSeconds(Number(e.target.value))}
                className="w-14 bg-transparent text-right text-slate-100 focus:outline-none"
              />
            </label>

            <button
              type="button"
              onClick={() => void handleOptimize()}
              disabled={isOptimizing}
              className="inline-flex items-center gap-2 rounded-lg border-2 border-amber-300/80 border-b-4 border-b-amber-800 bg-gradient-to-b from-amber-300 via-amber-400 to-amber-600 px-5 py-2.5 font-game-display text-xs font-bold tracking-wider text-amber-950 uppercase shadow-md transition hover:brightness-105 active:translate-y-0.5 disabled:opacity-50"
            >
              {isOptimizing ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Solving CP-SAT...
                </>
              ) : (
                <>
                  <Play className="h-4 w-4" />
                  Optimize War Allocation
                </>
              )}
            </button>
          </div>
        </div>
        {inputError && (
          <p role="alert" className="mt-3 text-xs text-rose-400">
            {inputError}
          </p>
        )}
      </section>

      {/* Pre-flight Inputs Grid */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {/* Player Roster & Remaining Attacks */}
        <section className="rounded-lg border border-slate-800 bg-[#0b1120]/90 p-4">
          <div className="mb-2 flex items-center justify-between">
            <h3 className="font-mono text-xs font-semibold text-slate-200 uppercase">
              Player Roster ({players.length})
            </h3>
            <span className="font-mono text-xs text-sky-300">
              {totalRemainingAttacks} remaining attacks
            </span>
          </div>
          {players.length === 0 ? (
            <p className="text-xs text-slate-500">No players registered.</p>
          ) : (
            <div className="max-h-52 space-y-1.5 overflow-y-auto pr-1 text-xs">
              {players.map((p) => (
                <div
                  key={p.id}
                  className="flex items-center justify-between rounded border border-slate-800/70 bg-[#070c17] px-2.5 py-1.5"
                >
                  <span className="truncate font-medium text-slate-200">
                    {p.name} <span className="font-mono text-slate-400">TH{p.town_hall}</span>
                  </span>
                  <span className="font-mono text-sky-300">{p.remaining_attacks} atk</span>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* Enemy Target Roster */}
        <section className="rounded-lg border border-slate-800 bg-[#0b1120]/90 p-4">
          <div className="mb-2 flex items-center justify-between">
            <h3 className="font-mono text-xs font-semibold text-slate-200 uppercase">
              Enemy Targets ({targets.length})
            </h3>
            <span className="font-mono text-xs text-emerald-300">
              {availableTargets.length} available
            </span>
          </div>
          {targets.length === 0 ? (
            <p className="text-xs text-slate-500">No targets registered.</p>
          ) : (
            <div className="max-h-52 space-y-1.5 overflow-y-auto pr-1 text-xs">
              {targets.map((t) => (
                <div
                  key={t.id}
                  className="flex items-center justify-between rounded border border-slate-800/70 bg-[#070c17] px-2.5 py-1.5"
                >
                  <span className="truncate font-medium text-slate-200">
                    #{t.map_position} {t.name}{' '}
                    <span className="font-mono text-slate-400">TH{t.town_hall}</span>
                  </span>
                  <StatusBadge tone={t.is_available ? 'blue' : 'slate'}>
                    {t.is_available ? `CAP ${t.attack_capacity}` : 'CLOSED'}
                  </StatusBadge>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* Verified Compatibility Scores Preview */}
        <section className="rounded-lg border border-slate-800 bg-[#0b1120]/90 p-4">
          <div className="mb-2 flex items-center justify-between">
            <h3 className="font-mono text-xs font-semibold text-slate-200 uppercase">
              Compatibility Scores ({assessments.length})
            </h3>
            <span className="font-mono text-xs text-emerald-300">{eligibleCount} eligible</span>
          </div>
          {assessments.length === 0 ? (
            <p className="text-xs text-slate-500">No compatibility assessments submitted.</p>
          ) : (
            <div className="max-h-52 space-y-1.5 overflow-y-auto pr-1 text-xs">
              {assessments.slice(0, 18).map((a) => {
                const p = players.find((item) => item.id === a.player_id);
                const t = targets.find((item) => item.id === a.enemy_target_id);
                return (
                  <div
                    key={a.id}
                    className="flex items-center justify-between rounded border border-slate-800/70 bg-[#070c17] px-2.5 py-1.5"
                  >
                    <span className="truncate text-slate-300">
                      {p?.name ?? `P#${a.player_id}`} → #{t?.map_position ?? a.enemy_target_id}
                    </span>
                    <span
                      className={`font-mono font-semibold ${
                        a.is_eligible ? 'text-emerald-300' : 'text-rose-400 line-through'
                      }`}
                    >
                      {a.utility_score.toFixed(1)}
                    </span>
                  </div>
                );
              })}
            </div>
          )}
          <div className="mt-2 font-mono text-[10px] text-slate-500">
            Assessed pairs active: {assessmentMap.size}
          </div>
        </section>
      </div>

      {/* Live Optimization Output */}
      {latestRun && (() => {
        const unassignedAvailable = getUnassignedAvailableTargets(latestRun.unassigned_targets);
        const partialCleanup = latestRun.unassigned_targets.filter(
          (t) => t.is_available && t.attack_capacity > 0 && t.assigned_attacks > 0
        );
        const excludedTargets = latestRun.unassigned_targets.filter(
          (t) => !t.is_available || t.attack_capacity === 0
        );
        return (
        <div className="space-y-5">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <MetricTile
              label="Solver Status"
              value={latestRun.solver_status}
              sublabel={`${latestRun.solver_name} · Single-run ${latestRun.optimizer_execution_time_ms.toFixed(2)} ms`}
              accent={latestRun.is_optimal ? 'green' : latestRun.solver_status === 'INFEASIBLE' ? 'red' : 'amber'}
            />
            <MetricTile
              label="OR-Tools Total Utility"
              value={latestRun.total_utility.toFixed(2)}
              sublabel={`${latestRun.assignment_count} assignments · ${unassignedAvailable.length} unassigned available`}
              accent="blue"
            />
            <MetricTile
              label="Greedy Baseline Utility"
              value={latestRun.baseline_comparison.greedy_total_utility.toFixed(2)}
              sublabel={`${latestRun.baseline_comparison.greedy_assignment_count} assignments · Single-run ${latestRun.baseline_comparison.greedy_execution_time_ms.toFixed(2)} ms`}
              accent="slate"
            />
            <MetricTile
              label="Delta vs Baseline"
              value={`${latestRun.baseline_comparison.utility_delta >= 0 ? '+' : ''}${latestRun.baseline_comparison.utility_delta.toFixed(2)}`}
              sublabel={
                latestRun.baseline_comparison.outperformed_baseline
                  ? 'OR-Tools outperformed greedy'
                  : latestRun.baseline_comparison.utility_delta === 0
                    ? 'Equal utility (no advantage)'
                    : 'No utility gain'
              }
              accent={latestRun.baseline_comparison.outperformed_baseline ? 'green' : 'amber'}
              icon={<Scale className="h-4 w-4" />}
            />
          </div>

          <section className="game-panel-stone p-5">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#3a424d] pb-3">
              <div className="flex items-center gap-2.5">
                <StatusBadge tone={solverStatusTone(latestRun.solver_status)}>
                  {latestRun.solver_status}
                </StatusBadge>
                <span className="text-xs text-slate-300">{latestRun.status_detail}</span>
              </div>
              <button
                type="button"
                onClick={() => setActiveScreen('results')}
                className="rounded-lg border-2 border-amber-400/70 border-b-4 border-b-amber-800 bg-gradient-to-b from-amber-300 via-amber-400 to-amber-600 px-3.5 py-1.5 font-game-display text-xs font-bold tracking-wider text-amber-950 shadow transition hover:brightness-105"
              >
                Inspect Explainability
              </button>
            </div>
            <p className="mt-2 font-mono text-[11px] text-slate-400">
              {latestRun.baseline_comparison.comparison_verdict}
              {latestRun.timing_methodology ? ` · ${latestRun.timing_methodology}` : ''}
            </p>

            {latestRun.assignments.length > 0 ? (
              <div className="mt-4 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-800 font-mono text-[11px] text-slate-400 uppercase">
                      <th className="py-2 pr-3">Target</th>
                      <th className="py-2 pr-3">Assigned Player</th>
                      <th className="py-2 pr-3">Utility</th>
                      <th className="py-2">Optimization Rationale</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {latestRun.assignments.map((a) => (
                      <tr key={`${a.player_id}-${a.enemy_target_id}`} className="hover:bg-slate-900/40">
                        <td className="py-2.5 pr-3 font-medium text-slate-100">
                          #{a.target_position} {a.target_name}{' '}
                          <span className="font-mono text-slate-400">TH{a.target_town_hall}</span>
                        </td>
                        <td className="py-2.5 pr-3 text-slate-200">
                          {a.player_name}{' '}
                          <span className="font-mono text-slate-400">TH{a.player_town_hall}</span>
                        </td>
                        <td className="py-2.5 pr-3 font-mono font-semibold text-emerald-300">
                          {a.utility_score.toFixed(2)}
                        </td>
                        <td className="py-2.5 text-slate-400">{a.explanation.why_selected}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="mt-4 text-xs text-amber-300">
                No assignments generated for this solver execution.
              </p>
            )}

            {/* Unassigned Players & Targets */}
            <div className="mt-5 grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="rounded-lg border-2 border-[#3a424d] bg-[#161b22]/90 p-3">
                <div className="mb-2 font-mono text-[11px] text-slate-400 uppercase">
                  Unassigned Players ({latestRun.unassigned_players.length})
                </div>
                {latestRun.unassigned_players.length > 0 ? (
                  <ul className="space-y-1.5 text-xs">
                    {latestRun.unassigned_players.map((up) => (
                      <li key={up.player_id} className="rounded border border-slate-800/70 p-2">
                        <div className="flex justify-between font-medium text-slate-200">
                          <span>{up.player_name}</span>
                          <span className="font-mono text-amber-300">
                            {up.unused_attacks} unused / {up.remaining_attacks}
                          </span>
                        </div>
                        <div className="mt-0.5 text-[11px] text-slate-400">{up.reason}</div>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-xs text-emerald-300">All remaining player attacks utilized.</p>
                )}
              </div>

              <div className="space-y-3 rounded-lg border-2 border-[#3a424d] bg-[#161b22]/90 p-3">
                <div>
                  <div className="mb-2 font-mono text-[11px] text-slate-400 uppercase">
                    Unassigned Available Targets ({unassignedAvailable.length})
                  </div>
                  {unassignedAvailable.length > 0 ? (
                    <ul className="space-y-1.5 text-xs">
                      {unassignedAvailable.map((ut) => (
                        <li key={ut.enemy_target_id} className="rounded border border-amber-500/25 p-2">
                          <div className="flex justify-between font-medium text-slate-200">
                            <span>
                              #{ut.map_position} {ut.target_name}
                            </span>
                            <span className="font-mono text-amber-300">
                              0/{ut.attack_capacity} filled
                            </span>
                          </div>
                          <div className="mt-0.5 text-[11px] text-slate-400">{ut.reason}</div>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-xs text-emerald-300">
                      All available targets with capacity &gt; 0 received at least one assignment.
                    </p>
                  )}
                </div>

                {partialCleanup.length > 0 && (
                  <div className="border-t border-slate-800 pt-2">
                    <div className="mb-1.5 font-mono text-[10px] text-slate-400 uppercase">
                      Partially Filled Cleanup Slots ({partialCleanup.length})
                    </div>
                    <ul className="space-y-1 text-[11px] text-slate-400">
                      {partialCleanup.map((ut) => (
                        <li key={ut.enemy_target_id} className="flex justify-between">
                          <span>#{ut.map_position} {ut.target_name}</span>
                          <span className="font-mono text-sky-300">
                            {ut.assigned_attacks}/{ut.attack_capacity} assigned
                          </span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {excludedTargets.length > 0 && (
                  <div className="border-t border-slate-800 pt-2">
                    <div className="mb-1.5 font-mono text-[10px] text-slate-500 uppercase">
                      Excluded Closed / Zero-Capacity Targets ({excludedTargets.length})
                    </div>
                    <ul className="space-y-1 text-[11px] text-slate-500">
                      {excludedTargets.map((ut) => (
                        <li key={ut.enemy_target_id} className="flex justify-between">
                          <span>#{ut.map_position} {ut.target_name}</span>
                          <span className="font-mono">
                            {!ut.is_available ? 'CLOSED' : 'CAP 0'}
                          </span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            </div>

            <div className="mt-4 flex flex-wrap gap-2">
              {latestRun.provenance_notes.map((n, idx) => (
                <div
                  key={idx}
                  className="flex items-center gap-2 rounded border border-slate-800 bg-[#070c17] px-2.5 py-1.5 text-[11px]"
                >
                  <ProvenanceTag kind={n.category} />
                  <span className="text-slate-300">{n.detail}</span>
                </div>
              ))}
            </div>
          </section>
        </div>
        );
      })()}
    </div>
  );
}
