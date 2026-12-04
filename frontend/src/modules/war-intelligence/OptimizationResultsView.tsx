import { useEffect, useState } from 'react';
import { useWarRoom } from '../../app/WarRoomContext';
import { StatusBadge, solverStatusTone } from '../../components/ui/StatusBadge';
import {
  countUnassignedAvailableTargets,
  type AssignedAttack,
  type UnassignedPlayer,
  type UnassignedTarget,
} from '../../types/warRoom';
import { ExplainabilityPanel } from './ExplainabilityPanel';

export function OptimizationResultsView() {
  const { latestRun, history, selectedHistoryRunId, setSelectedHistoryRunId, setActiveScreen } =
    useWarRoom();

  const selectedHistoryItem =
    history.find((h) => h.id === selectedHistoryRunId) ?? history[0] ?? null;

  const activeData =
    latestRun && (!selectedHistoryRunId || latestRun.run_id === selectedHistoryRunId)
      ? {
          runId: latestRun.run_id,
          solverStatus: latestRun.solver_status,
          statusDetail: latestRun.status_detail,
          totalUtility: latestRun.total_utility,
          assignments: latestRun.assignments,
          unassignedPlayers: latestRun.unassigned_players,
          unassignedTargets: latestRun.unassigned_targets,
        }
      : selectedHistoryItem
        ? {
            runId: selectedHistoryItem.id,
            solverStatus: selectedHistoryItem.solver_status,
            statusDetail:
              selectedHistoryItem.result_payload_json.status_detail ??
              `Persisted optimization run #${selectedHistoryItem.id}`,
            totalUtility: selectedHistoryItem.total_utility,
            assignments: (selectedHistoryItem.result_payload_json.assignments ?? []) as AssignedAttack[],
            unassignedPlayers: (selectedHistoryItem.result_payload_json.unassigned_players ??
              []) as UnassignedPlayer[],
            unassignedTargets: (selectedHistoryItem.result_payload_json.unassigned_targets ??
              []) as UnassignedTarget[],
          }
        : null;

  const [selectedPairKey, setSelectedPairKey] = useState<string>('');

  useEffect(() => {
    if (activeData && activeData.assignments.length > 0) {
      const first = activeData.assignments[0];
      setSelectedPairKey(`${first.player_id}-${first.enemy_target_id}`);
    } else {
      setSelectedPairKey('');
    }
  }, [activeData?.runId, activeData?.assignments.length]);

  const selectedAssignment =
    activeData?.assignments.find(
      (a) => `${a.player_id}-${a.enemy_target_id}` === selectedPairKey
    ) ??
    activeData?.assignments[0] ??
    null;

  if (!activeData) {
    return (
      <div className="game-panel-stone p-8 text-center">
        <p className="text-sm text-slate-300">No optimization runs recorded for this war yet.</p>
        <button
          type="button"
          onClick={() => setActiveScreen('optimizer')}
          className="mt-4 rounded-md border border-sky-500/40 bg-sky-500/20 px-4 py-2 font-mono text-xs text-sky-100 hover:bg-sky-500/30"
        >
          Go to War Allocation Optimizer
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div className="game-wood-bar flex flex-wrap items-center justify-between gap-3 rounded-xl p-4">
        <div className="flex items-center gap-3">
          <StatusBadge tone={solverStatusTone(activeData.solverStatus)}>
            {activeData.solverStatus}
          </StatusBadge>
          <div>
            <div className="text-sm font-semibold text-slate-100">
              Run #{activeData.runId} · Total Utility {activeData.totalUtility.toFixed(2)}
            </div>
            <div className="text-xs text-slate-400">{activeData.statusDetail}</div>
          </div>
        </div>

        {history.length > 0 && (
          <div className="flex items-center gap-2">
            <label className="font-mono text-xs text-slate-400" htmlFor="history-run-select">
              Inspect Run:
            </label>
            <select
              id="history-run-select"
              value={activeData.runId}
              onChange={(e) => setSelectedHistoryRunId(Number(e.target.value))}
              className="rounded border border-slate-700 bg-[#070c17] px-3 py-1.5 font-mono text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
            >
              {history.map((h) => (
                <option key={h.id} value={h.id}>
                  Run #{h.id} ({h.solver_status} · {h.total_utility.toFixed(1)})
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-5">
        <section className="game-panel-forest p-4 xl:col-span-2">
          <h3 className="mb-3 font-mono text-xs font-semibold text-slate-200 uppercase">
            Selected Assignments ({activeData.assignments.length})
          </h3>
          {activeData.assignments.length === 0 ? (
            <p className="text-xs text-amber-300">No assignments placed in this run.</p>
          ) : (
            <div className="space-y-2">
              {activeData.assignments.map((a) => {
                const key = `${a.player_id}-${a.enemy_target_id}`;
                const isSelected = selectedAssignment
                  ? `${selectedAssignment.player_id}-${selectedAssignment.enemy_target_id}` === key
                  : false;
                return (
                  <button
                    key={key}
                    type="button"
                    onClick={() => setSelectedPairKey(key)}
                    className={`w-full rounded-md border p-3 text-left transition ${
                      isSelected
                        ? 'border-sky-500/60 bg-sky-500/15'
                        : 'border-slate-800 bg-[#070c17] hover:border-slate-700'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold text-slate-100">
                        {a.player_name} → #{a.target_position} {a.target_name}
                      </span>
                      <span className="font-mono text-xs font-bold text-emerald-300">
                        {a.utility_score.toFixed(2)}
                      </span>
                    </div>
                    <div className="mt-1 font-mono text-[11px] text-slate-400">
                      TH{a.player_town_hall} vs TH{a.target_town_hall} · Cap {a.target_attack_capacity}
                    </div>
                  </button>
                );
              })}
            </div>
          )}

          {(activeData.unassignedPlayers.length > 0 || activeData.unassignedTargets.length > 0) && (
            <div className="mt-4 space-y-2 border-t border-slate-800 pt-3 text-xs">
              <div className="font-mono text-[11px] text-slate-400 uppercase">
                Unassigned Summary
              </div>
              <div className="text-slate-400">
                Unassigned Players: {activeData.unassignedPlayers.length} · Unassigned Available Targets:{' '}
                {countUnassignedAvailableTargets(activeData.unassignedTargets)}
              </div>
            </div>
          )}
        </section>

        <section className="xl:col-span-3">
          <ExplainabilityPanel assignment={selectedAssignment} />
        </section>
      </div>
    </div>
  );
}
