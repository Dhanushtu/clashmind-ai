import { BarChart3, CheckCircle2, Clock, FlaskConical, Info, Loader2, Play, TrendingUp } from 'lucide-react';
import { useEffect } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useWarRoom } from '../../app/WarRoomContext';
import { MetricTile } from '../../components/ui/MetricTile';
import { StatusBadge, solverStatusTone } from '../../components/ui/StatusBadge';

export function EvaluationDashboardView() {
  const {
    activeWar,
    history,
    realWarEvaluation,
    syntheticBenchmark,
    isBenchmarking,
    runSyntheticBenchmark,
    setSelectedHistoryRunId,
    setActiveScreen,
  } = useWarRoom();

  useEffect(() => {
    if (!syntheticBenchmark && !isBenchmarking) {
      void runSyntheticBenchmark();
    }
  }, [syntheticBenchmark, isBenchmarking, runSyntheticBenchmark]);

  const latest = history[0] ?? null;
  const chartData = [...history]
    .slice(0, 10)
    .reverse()
    .map((run) => ({
      name: `Run #${run.id}`,
      orToolsUtility: Number(run.total_utility.toFixed(2)),
      greedyUtility: Number(run.greedy_total_utility.toFixed(2)),
      orToolsMs: Number(run.optimizer_execution_time_ms.toFixed(2)),
      greedyMs: Number(run.greedy_execution_time_ms.toFixed(2)),
    }));

  const outperformedRuns = history.filter((r) => r.outperformed_baseline).length;

  const realExplanation =
    realWarEvaluation?.honest_explanation ??
    (latest
      ? latest.total_utility > latest.greedy_total_utility
        ? 'OR-Tools found a higher-utility feasible global allocation than the greedy baseline on this benchmark.'
        : latest.total_utility === latest.greedy_total_utility
          ? 'Both algorithms found the same total utility for this dataset. This result does not establish an optimization advantage for either algorithm.'
          : `OR-Tools achieved ${latest.total_utility.toFixed(2)} vs Greedy ${latest.greedy_total_utility.toFixed(2)}.`
      : 'Run the War Allocation Optimizer to evaluate actual war performance.');

  const realOrToolsUnassigned =
    realWarEvaluation?.ortools_unassigned_available_targets ?? latest?.unassigned_target_count ?? 0;
  const realGreedyUnassigned =
    realWarEvaluation?.greedy_unassigned_available_targets ??
    latest?.greedy_unassigned_target_count ??
    0;

  return (
    <div className="space-y-8">
      {/* SECTION A — REAL WAR EVALUATION */}
      <section className="game-panel-forest space-y-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge tone="blue">A. Real War Evaluation</StatusBadge>
              {activeWar?.is_synthetic_fixture && (
                <StatusBadge tone="amber">Selected War Is Synthetic Fixture</StatusBadge>
              )}
              {latest && (
                <StatusBadge tone={solverStatusTone(latest.solver_status)}>
                  {latest.solver_status}
                </StatusBadge>
              )}
            </div>
            <h2 className="mt-1.5 text-sm font-semibold tracking-wide text-slate-100 uppercase">
              Active War Evaluation — {realWarEvaluation?.war_name ?? activeWar?.name ?? 'Current War'}
            </h2>
          </div>
          <span className="font-mono text-[11px] text-slate-400">
            {history.length} persisted run(s) · {outperformedRuns} outperformed greedy
          </span>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <MetricTile
            label="OR-Tools vs Greedy Utility"
            value={
              latest
                ? `${latest.total_utility.toFixed(2)} vs ${latest.greedy_total_utility.toFixed(2)}`
                : '—'
            }
            sublabel={latest ? `Run #${latest.id} (${latest.solver_status})` : 'No run recorded'}
            accent="blue"
            icon={<BarChart3 className="h-4 w-4" />}
          />
          <MetricTile
            label="Utility Difference"
            value={
              latest
                ? `${latest.utility_delta >= 0 ? '+' : ''}${latest.utility_delta.toFixed(2)}`
                : '—'
            }
            sublabel={
              latest?.outperformed_baseline
                ? 'Measured OR-Tools gain over greedy'
                : latest
                  ? 'No utility delta over greedy'
                  : 'Run optimizer first'
            }
            accent={latest?.outperformed_baseline ? 'green' : 'slate'}
            icon={<TrendingUp className="h-4 w-4" />}
          />
          <MetricTile
            label="Unassigned Available Targets"
            value={latest ? `${realOrToolsUnassigned} vs ${realGreedyUnassigned}` : '—'}
            sublabel="OR-Tools vs Greedy (available, capacity > 0)"
            accent="amber"
          />
          <MetricTile
            label="Single-Run Solve Time"
            value={latest ? `${latest.optimizer_execution_time_ms.toFixed(3)} ms` : '—'}
            sublabel={
              latest
                ? `Greedy: ${latest.greedy_execution_time_ms.toFixed(3)} ms (single run)`
                : 'Measured per run'
            }
            accent="slate"
            icon={<Clock className="h-4 w-4" />}
          />
        </div>

        <div className="flex items-start gap-2.5 rounded-md border border-slate-800 bg-[#070c17] px-4 py-3 text-xs text-slate-200">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-400" />
          <div className="space-y-1">
            <div className="font-medium text-slate-100">{realExplanation}</div>
            <div className="font-mono text-[11px] text-slate-400">
              {realWarEvaluation?.timing_methodology_note ??
                'Single-run measurements exclude DB I/O and UI rendering; refer to the Synthetic Algorithm Benchmark below for warmed median/average timings.'}
            </div>
          </div>
        </div>

        {history.length === 0 ? (
          <div className="rounded-lg border border-slate-800 bg-[#070c17] p-6 text-center">
            <p className="text-sm text-slate-300">
              No optimization history recorded yet for this war. Execute the War Allocation Optimizer
              to compare OR-Tools CP-SAT against the Greedy Baseline.
            </p>
            <button
              type="button"
              onClick={() => setActiveScreen('optimizer')}
              className="mt-4 rounded-md border border-sky-500/40 bg-sky-500/20 px-4 py-2 font-mono text-xs text-sky-100 hover:bg-sky-500/30"
            >
              Run First Optimization
            </button>
          </div>
        ) : (
          <>
            <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
              <div className="rounded-lg border border-slate-800 bg-[#070c17] p-4">
                <h3 className="mb-1 text-xs font-semibold text-slate-100 uppercase">
                  Total Utility: OR-Tools CP-SAT vs Greedy Baseline
                </h3>
                <p className="mb-3 font-mono text-[11px] text-slate-400">
                  Measured directly from persisted SQLite war optimization runs
                </p>
                <div className="h-64 w-full min-w-[260px]">
                  <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 520, height: 256 }}>
                    <BarChart data={chartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="name" stroke="#94a3b8" fontSize={11} />
                      <YAxis stroke="#94a3b8" fontSize={11} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: '#090f1d',
                          borderColor: '#334155',
                          fontSize: '12px',
                        }}
                      />
                      <Legend wrapperStyle={{ fontSize: '11px' }} />
                      <Bar dataKey="orToolsUtility" name="OR-Tools CP-SAT" fill="#38bdf8" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="greedyUtility" name="Greedy Baseline" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="rounded-lg border border-slate-800 bg-[#070c17] p-4">
                <h3 className="mb-1 text-xs font-semibold text-slate-100 uppercase">
                  Single-Run Allocation Time (ms): OR-Tools vs Greedy
                </h3>
                <p className="mb-3 font-mono text-[11px] text-slate-400">
                  Single-run monotonic perf_counter_ns (excludes DB &amp; UI)
                </p>
                <div className="h-64 w-full min-w-[260px]">
                  <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 520, height: 256 }}>
                    <BarChart data={chartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="name" stroke="#94a3b8" fontSize={11} />
                      <YAxis stroke="#94a3b8" fontSize={11} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: '#090f1d',
                          borderColor: '#334155',
                          fontSize: '12px',
                        }}
                      />
                      <Legend wrapperStyle={{ fontSize: '11px' }} />
                      <Bar dataKey="orToolsMs" name="OR-Tools (ms)" fill="#10b981" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="greedyMs" name="Greedy (ms)" fill="#64748b" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>

            <div className="rounded-lg border border-slate-800 bg-[#070c17] p-4">
              <h3 className="mb-3 text-xs font-semibold text-slate-100 uppercase">
                Persisted Real War Optimization History
              </h3>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-800 font-mono text-[11px] text-slate-400 uppercase">
                      <th className="py-2 pr-3">Run</th>
                      <th className="py-2 pr-3">Status</th>
                      <th className="py-2 pr-3">OR-Tools Utility</th>
                      <th className="py-2 pr-3">Greedy Utility</th>
                      <th className="py-2 pr-3">Delta</th>
                      <th className="py-2 pr-3">Assignments</th>
                      <th className="py-2 pr-3">Unassigned Available</th>
                      <th className="py-2 text-right">Inspect</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {history.map((run) => (
                      <tr key={run.id} className="hover:bg-slate-900/40">
                        <td className="py-2.5 pr-3 font-mono text-slate-200">#{run.id}</td>
                        <td className="py-2.5 pr-3">
                          <StatusBadge tone={solverStatusTone(run.solver_status)}>
                            {run.solver_status}
                          </StatusBadge>
                        </td>
                        <td className="py-2.5 pr-3 font-mono font-semibold text-sky-300">
                          {run.total_utility.toFixed(2)}
                        </td>
                        <td className="py-2.5 pr-3 font-mono text-slate-300">
                          {run.greedy_total_utility.toFixed(2)}
                        </td>
                        <td
                          className={`py-2.5 pr-3 font-mono font-semibold ${
                            run.outperformed_baseline ? 'text-emerald-300' : 'text-slate-400'
                          }`}
                        >
                          {run.utility_delta >= 0 ? '+' : ''}
                          {run.utility_delta.toFixed(2)}
                        </td>
                        <td className="py-2.5 pr-3 font-mono text-slate-300">
                          {run.assignment_count} vs {run.greedy_assignment_count}
                        </td>
                        <td className="py-2.5 pr-3 font-mono text-slate-300">
                          {run.unassigned_target_count} vs {run.greedy_unassigned_target_count}
                        </td>
                        <td className="py-2.5 text-right">
                          <button
                            type="button"
                            onClick={() => {
                              setSelectedHistoryRunId(run.id);
                              setActiveScreen('results');
                            }}
                            className="rounded border border-sky-500/40 bg-sky-500/10 px-2.5 py-1 font-mono text-[11px] text-sky-200 hover:bg-sky-500/20"
                          >
                            Inspect
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </>
        )}
      </section>

      {/* SECTION B — SYNTHETIC ALGORITHM BENCHMARK */}
      <section className="game-panel-stone space-y-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge tone="amber">
                <FlaskConical className="h-3 w-3" />
                B. {syntheticBenchmark?.dataset_classification ?? 'SYNTHETIC ADVERSARIAL BENCHMARK'}
              </StatusBadge>
              <StatusBadge tone="slate">Isolated From War History</StatusBadge>
              {syntheticBenchmark && (
                <StatusBadge tone={solverStatusTone(syntheticBenchmark.solver_status)}>
                  {syntheticBenchmark.solver_status}
                </StatusBadge>
              )}
            </div>
            <h2 className="mt-1.5 text-sm font-semibold tracking-wide text-slate-100 uppercase">
              Controlled 2×2 Adversarial Matrix Benchmark (Warmed Repeated Runs)
            </h2>
          </div>

          <button
            type="button"
            onClick={() => void runSyntheticBenchmark()}
            disabled={isBenchmarking}
            className="inline-flex items-center gap-2 rounded-md border border-amber-500/40 bg-amber-500/15 px-3.5 py-2 font-mono text-xs font-medium text-amber-100 hover:bg-amber-500/25 disabled:opacity-50"
          >
            {isBenchmarking ? (
              <>
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                Benchmarking...
              </>
            ) : (
              <>
                <Play className="h-3.5 w-3.5" />
                Run Adversarial Benchmark
              </>
            )}
          </button>
        </div>

        {syntheticBenchmark ? (
          <div className="space-y-4">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <MetricTile
                label="Matrix Size"
                value={`${syntheticBenchmark.player_count}P × ${syntheticBenchmark.target_count}T`}
                sublabel={`${syntheticBenchmark.eligible_assignment_count} verified eligible pairs`}
                accent="slate"
              />
              <MetricTile
                label="OR-Tools vs Greedy Utility"
                value={`${syntheticBenchmark.ortools_total_utility.toFixed(0)} vs ${syntheticBenchmark.greedy_total_utility.toFixed(0)}`}
                sublabel={`Delta +${syntheticBenchmark.utility_difference.toFixed(0)} utility`}
                accent={syntheticBenchmark.utility_difference > 0 ? 'green' : 'slate'}
              />
              <MetricTile
                label="OR-Tools Timing (Median / Avg)"
                value={`${syntheticBenchmark.ortools_timing.median_ms.toFixed(3)} / ${syntheticBenchmark.ortools_timing.average_ms.toFixed(3)} ms`}
                sublabel={`Solver-only median: ${syntheticBenchmark.ortools_solver_only_timing.median_ms.toFixed(3)} ms (${syntheticBenchmark.repetitions} runs)`}
                accent="blue"
              />
              <MetricTile
                label="Greedy Timing (Median / Avg)"
                value={`${syntheticBenchmark.greedy_timing.median_ms.toFixed(4)} / ${syntheticBenchmark.greedy_timing.average_ms.toFixed(4)} ms`}
                sublabel={`${syntheticBenchmark.warmup_runs} warmups · ${syntheticBenchmark.repetitions} repetitions`}
                accent="slate"
              />
            </div>

            <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
              <div className="rounded-md border border-slate-800 bg-[#070c17] p-3 text-xs">
                <div className="mb-2 flex items-center justify-between font-mono text-[11px] text-slate-400 uppercase">
                  <span>Optimality &amp; Exhaustive Verification</span>
                  <span className="inline-flex items-center gap-1 text-emerald-300">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    {syntheticBenchmark.independently_verified_optimal
                      ? `Verified (${syntheticBenchmark.exhaustive_optimal_utility.toFixed(0)})`
                      : 'Unverified'}
                  </span>
                </div>
                <div className="space-y-1 text-slate-300">
                  <div>
                    Solver Status: <strong className="text-slate-100">{syntheticBenchmark.solver_status}</strong> · Optimality Proven:{' '}
                    <strong className="text-slate-100">{syntheticBenchmark.optimality_proven ? 'Yes' : 'No'}</strong>
                  </div>
                  <div>
                    Unassigned Available Targets: OR-Tools{' '}
                    <span className="font-mono text-sky-300">
                      {syntheticBenchmark.ortools_unassigned_available_targets}
                    </span>{' '}
                    vs Greedy{' '}
                    <span className="font-mono text-amber-300">
                      {syntheticBenchmark.greedy_unassigned_available_targets}
                    </span>
                  </div>
                  <div className="text-[11px] text-slate-400">
                    OR-Tools Model Init Median: {syntheticBenchmark.ortools_model_init_timing.median_ms.toFixed(3)} ms · Solve Median:{' '}
                    {syntheticBenchmark.ortools_solver_only_timing.median_ms.toFixed(3)} ms
                  </div>
                </div>
              </div>

              <div className="rounded-md border border-slate-800 bg-[#070c17] p-3 text-xs">
                <div className="mb-2 font-mono text-[11px] text-slate-400 uppercase">
                  Allocation Comparison
                </div>
                <div className="grid grid-cols-2 gap-3 text-[11px]">
                  <div>
                    <div className="mb-1 font-mono text-sky-300">
                      OR-Tools ({syntheticBenchmark.ortools_total_utility.toFixed(0)})
                    </div>
                    {syntheticBenchmark.ortools_assignments.map((a, idx) => (
                      <div key={idx} className="text-slate-300">
                        {a.player_name} → {a.target_name} ({a.utility_score})
                      </div>
                    ))}
                  </div>
                  <div>
                    <div className="mb-1 font-mono text-amber-300">
                      Greedy ({syntheticBenchmark.greedy_total_utility.toFixed(0)})
                    </div>
                    {syntheticBenchmark.greedy_assignments.map((g, idx) => (
                      <div key={idx} className="text-slate-300">
                        {g.player_name} → {g.target_name} ({g.utility_score})
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>

            <div className="rounded-md border border-emerald-500/25 bg-emerald-950/15 px-4 py-3 text-xs text-emerald-100">
              <div className="font-medium">{syntheticBenchmark.honest_explanation}</div>
              <div className="mt-1 font-mono text-[11px] text-slate-400">
                {syntheticBenchmark.timing_methodology}
              </div>
            </div>
          </div>
        ) : (
          <div className="py-4 text-xs text-slate-400">
            Click &ldquo;Run Adversarial Benchmark&rdquo; to execute the live 2×2 benchmark.
          </div>
        )}
      </section>
    </div>
  );
}
