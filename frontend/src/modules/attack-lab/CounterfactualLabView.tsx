import { GitBranch, Play } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { StatusBadge } from '../../components/ui/StatusBadge';
import type { CounterfactualScenarioType } from '../../types/warRoom';
import { useVisualLab } from './VisualLabContext';
import { VisualLabHeader } from './VisualLabHeader';
import { VisualProvenanceBadge } from './VisualProvenanceBadge';

const SCENARIO_OPTIONS: Array<{ value: CounterfactualScenarioType; label: string }> = [
  { value: 'entry_blocked', label: '1. What if primary entry point is blocked?' },
  { value: 'troop_unavailable', label: '2. What if a key troop becomes unavailable?' },
  { value: 'tank_removed', label: '3. What if main tanking unit is removed?' },
  { value: 'opposite_side_entry', label: '4. What if attack enters from opposite side?' },
  { value: 'avoid_trap_zone', label: '5. What if a predicted trap zone is avoided?' },
  { value: 'early_cc_trigger', label: '6. What if Clan Castle is triggered earlier?' },
  { value: 'key_defense_active', label: '7. What if a key defense remains active?' },
  { value: 'funnel_fails', label: '8. What if proposed funnel fails?' },
];

export function CounterfactualLabView() {
  const {
    activeSessionId,
    sessionDetail,
    selectedStrategyId,
    setSelectedStrategyId,
    isLabBusy,
    runCounterfactual,
  } = useVisualLab();

  const strategies = sessionDetail?.strategies ?? [];
  const activeStrat = strategies.find((s) => s.id === selectedStrategyId) ?? strategies[0] ?? null;
  const confirmedDefs = (sessionDetail?.detections ?? []).filter(
    (d) => d.verification_status === 'confirmed' && d.building_class !== 'unclassified_structure'
  );

  const [scenarioType, setScenarioType] = useState<CounterfactualScenarioType>('entry_blocked');
  const [troopName, setTroopName] = useState('');
  const [defenseId, setDefenseId] = useState<string>('');
  const [notes, setNotes] = useState('');

  async function handleSimulate(e: FormEvent) {
    e.preventDefault();
    if (!activeStrat) return;
    try {
      await runCounterfactual({
        baseline_strategy_id: activeStrat.id,
        scenario_type: scenarioType,
        troop_name: troopName.trim() || undefined,
        defense_detection_id: defenseId ? Number(defenseId) : undefined,
        notes: notes.trim() || undefined,
      });
    } catch {
      // VisualLabContext records labError
    }
  }

  return (
    <div className="space-y-6">
      <VisualLabHeader subtitle="Screen 7 // Simulate tactical disruptions without mutating the stored baseline strategy. Results are hypothetical route/constraint deltas—never fabricated star predictions." />

      {!activeSessionId ? (
        <div className="rounded-lg border border-slate-800 bg-[#0b1222] p-8 text-center text-xs text-slate-400">
          Select or create a Visual Session first.
        </div>
      ) : strategies.length === 0 ? (
        <div className="rounded-lg border border-dashed border-slate-700 bg-[#0b1222]/80 p-8 text-center text-xs text-slate-400">
          Generate tactical strategies on Screen 5 before running counterfactuals.
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-12">
          {/* Scenario Builder Form */}
          <form
            onSubmit={(e) => void handleSimulate(e)}
            className="game-panel-forest space-y-4 p-5 lg:col-span-5"
          >
            <div className="flex items-center justify-between">
              <h2 className="font-game-display flex items-center gap-2 text-sm font-bold tracking-wider text-amber-200 uppercase">
                <GitBranch className="h-4 w-4 text-amber-400" />
                Counterfactual Perturbation Builder
              </h2>
              <VisualProvenanceBadge tag="HYPOTHETICAL_SCENARIO" />
            </div>

            <div>
              <label htmlFor="cf-baseline-strat" className="mb-1 block text-xs text-slate-400">
                Baseline Strategy (Preserved Unchanged)
              </label>
              <select
                id="cf-baseline-strat"
                value={activeStrat?.id ?? ''}
                onChange={(e) => setSelectedStrategyId(Number(e.target.value))}
                className="w-full rounded border border-slate-700 bg-[#080d1a] px-2.5 py-1.5 text-xs text-slate-100"
              >
                {strategies.map((s) => (
                  <option key={s.id} value={s.id}>
                    #{s.id} · {s.name} ({s.entry_point.compass})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="cf-scenario-type" className="mb-1 block text-xs text-slate-400">
                What-If Scenario Question
              </label>
              <select
                id="cf-scenario-type"
                value={scenarioType}
                onChange={(e) => setScenarioType(e.target.value as CounterfactualScenarioType)}
                className="w-full rounded border border-slate-700 bg-[#080d1a] px-2.5 py-1.5 text-xs text-slate-100"
              >
                {SCENARIO_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            {scenarioType === 'troop_unavailable' && (
              <div>
                <label htmlFor="cf-troop-name" className="mb-1 block text-xs text-slate-400">
                  Troop to Remove (optional, defaults to heaviest DPS group)
                </label>
                <input
                  id="cf-troop-name"
                  type="text"
                  value={troopName}
                  onChange={(e) => setTroopName(e.target.value)}
                  placeholder="e.g. Balloon"
                  className="w-full rounded border border-slate-700 bg-[#080d1a] px-2.5 py-1.5 text-xs text-slate-100"
                />
              </div>
            )}

            {scenarioType === 'key_defense_active' && (
              <div>
                <label htmlFor="cf-defense-id" className="mb-1 block text-xs text-slate-400">
                  Surviving Key Defense (optional)
                </label>
                <select
                  id="cf-defense-id"
                  value={defenseId}
                  onChange={(e) => setDefenseId(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-[#080d1a] px-2.5 py-1.5 text-xs text-slate-100"
                >
                  <option value="">-- Highest priority core defense --</option>
                  {confirmedDefs.map((d) => (
                    <option key={d.id} value={d.id}>
                      #{d.id} · {d.label} ({d.center_x}, {d.center_y})
                    </option>
                  ))}
                </select>
              </div>
            )}

            <textarea
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Optional note explaining why this disruption matters in war..."
              className="w-full rounded border border-slate-700 bg-[#080d1a] px-2.5 py-1.5 text-xs text-slate-200"
            />

            <button
              type="submit"
              disabled={isLabBusy}
              className="inline-flex w-full items-center justify-center gap-2 rounded-lg border-2 border-amber-300/80 border-b-4 border-b-amber-800 bg-gradient-to-b from-amber-300 via-amber-400 to-amber-600 px-4 py-2 font-game-display text-xs font-bold tracking-wider text-amber-950 uppercase shadow-md hover:brightness-105 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" />
              Simulate Counterfactual Scenario
            </button>
          </form>

          {/* Stored Counterfactual Comparisons */}
          <div className="game-panel-stone space-y-3 p-5 lg:col-span-7">
            <h3 className="font-game-display text-xs font-bold tracking-wider text-amber-200 uppercase">
              Counterfactual History &amp; Baseline Diffs ({sessionDetail?.counterfactuals.length ?? 0})
            </h3>
            {(sessionDetail?.counterfactuals ?? []).length === 0 ? (
              <div className="rounded border border-dashed border-slate-700 p-8 text-center text-xs text-slate-400">
                No counterfactual simulations recorded yet.
              </div>
            ) : (
              <div className="space-y-3">
                {(sessionDetail?.counterfactuals ?? []).map((cf) => (
                  <div key={cf.id} className="space-y-2 rounded-lg border border-slate-800 bg-[#080d1a] p-4 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="font-semibold text-amber-200">{cf.title}</div>
                      <VisualProvenanceBadge tag={cf.provenance_tag} />
                    </div>
                    <p className="text-slate-300">{cf.explanation}</p>
                    <div className="grid gap-2 sm:grid-cols-2">
                      <div className="rounded border border-slate-800 bg-slate-950 p-2.5">
                        <div className="font-mono text-[10px] text-slate-400 uppercase">Changed Decisions</div>
                        <ul className="mt-1 list-disc space-y-1 pl-4 text-[11px] text-slate-200">
                          {cf.changed_decisions.map((d, i) => (
                            <li key={i}>{d}</li>
                          ))}
                        </ul>
                      </div>
                      <div className="rounded border border-slate-800 bg-slate-950 p-2.5">
                        <div className="font-mono text-[10px] text-slate-400 uppercase">Baseline vs Hypothetical</div>
                        <div className="mt-1 space-y-1 font-mono text-[11px] text-slate-300">
                          <div>
                            Baseline Entry: {cf.comparison_delta.baseline_entry?.compass ?? 'N/A'}
                          </div>
                          <div>
                            Modified Entry: {cf.comparison_delta.modified_entry?.compass ?? 'N/A'}
                          </div>
                          <div className="flex gap-2 pt-1">
                            <StatusBadge tone={cf.constraint_recheck.housing_feasible ? 'green' : 'red'}>
                              Housing: {cf.constraint_recheck.housing_feasible ? 'OK' : 'BROKEN'}
                            </StatusBadge>
                            <StatusBadge tone={cf.constraint_recheck.archetype_preserved ? 'blue' : 'amber'}>
                              Archetype: {cf.constraint_recheck.archetype_preserved ? 'INTACT' : 'SHIFTED'}
                            </StatusBadge>
                          </div>
                        </div>
                      </div>
                    </div>
                    <p className="font-mono text-[10px] text-slate-500">
                      {cf.comparison_delta.outcome_claim_disclosure}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
