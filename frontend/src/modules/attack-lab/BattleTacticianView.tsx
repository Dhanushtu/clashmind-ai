import { Compass, Sparkles } from 'lucide-react';
import { useState } from 'react';
import { useWarRoom } from '../../app/WarRoomContext';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { useVisualLab } from './VisualLabContext';
import { VisualLabHeader } from './VisualLabHeader';
import { VisualProvenanceBadge } from './VisualProvenanceBadge';

export function BattleTacticianView() {
  const { setActiveScreen } = useWarRoom();
  const {
    activeSessionId,
    sessionDetail,
    selectedStrategyId,
    setSelectedStrategyId,
    isLabBusy,
    generateStrategies,
  } = useVisualLab();

  const [maxStrategies, setMaxStrategies] = useState(3);
  const [useLlm, setUseLlm] = useState(true);

  const strategies = sessionDetail?.strategies ?? [];
  const activeStrat = strategies.find((s) => s.id === selectedStrategyId) ?? strategies[0] ?? null;

  return (
    <div className="space-y-6">
      <VisualLabHeader subtitle="Screen 5 // Generate competing attack plans constrained to confirmed base buildings and your supplied army configuration. Spell timings use ordered relative windows." />

      {!activeSessionId ? (
        <div className="game-panel-stone p-8 text-center text-xs text-slate-300">
          Select or create a Visual Session first.
        </div>
      ) : (
        <div className="space-y-5">
          {/* Controls */}
          <div className="game-panel-forest flex flex-wrap items-center justify-between gap-3 p-4">
            <div className="flex flex-wrap items-center gap-3">
              <label className="flex items-center gap-2 text-xs text-slate-300">
                Strategies:
                <select
                  value={maxStrategies}
                  onChange={(e) => setMaxStrategies(Number(e.target.value))}
                  className="rounded border border-slate-700 bg-[#080d1a] px-2 py-1 text-xs text-slate-100"
                >
                  <option value={2}>2 Alternatives</option>
                  <option value={3}>3 Alternatives</option>
                </select>
              </label>
              <label className="flex items-center gap-1.5 text-xs text-slate-300">
                <input
                  type="checkbox"
                  checked={useLlm}
                  onChange={(e) => setUseLlm(e.target.checked)}
                />
                <Sparkles className="h-3.5 w-3.5 text-sky-400" />
                Allow Gemini enrichment (only if configured)
              </label>
            </div>

            <div className="flex gap-2">
              <button
                type="button"
                disabled={isLabBusy || !sessionDetail?.army_config}
                onClick={() => void generateStrategies(maxStrategies, useLlm).catch(() => {})}
                className="inline-flex items-center gap-2 rounded-lg border-2 border-purple-300/70 border-b-4 border-b-purple-900 bg-gradient-to-b from-purple-400 via-purple-500 to-purple-700 px-4 py-1.5 font-game-display text-xs font-bold tracking-wider text-white uppercase shadow hover:brightness-105 disabled:opacity-40"
              >
                <Compass className="h-3.5 w-3.5" />
                Generate Competing Strategies
              </button>
              <button
                type="button"
                onClick={() => setActiveScreen('red-team-critic')}
                className="rounded-md border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-200"
              >
                Challenge in Red Team →
              </button>
            </div>
          </div>

          {!sessionDetail?.army_config && (
            <div className="rounded-md border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-xs text-amber-200">
              Save an Army Configuration on Screen 4 before generating strategies.
            </div>
          )}

          {strategies.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-700 bg-[#0b1222]/70 p-8 text-center text-xs text-slate-400">
              No strategies generated yet for this session.
            </div>
          ) : (
            <>
              {/* Competing Plans Strip */}
              <div className="grid gap-3 md:grid-cols-3">
                {strategies.map((s) => (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => setSelectedStrategyId(s.id)}
                    className={`rounded-xl border-2 p-3.5 text-left transition ${
                      activeStrat?.id === s.id
                        ? 'border-amber-400 bg-emerald-950/60 shadow-lg'
                        : 'border-[#3a424d] bg-[#161b22]/90 hover:border-amber-500/50'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <StatusBadge tone="blue">{s.archetype.replace('_', ' ')}</StatusBadge>
                      <VisualProvenanceBadge tag={s.provenance_tag} />
                    </div>
                    <div className="mt-2 text-xs font-semibold text-slate-100">{s.name}</div>
                    <div className="mt-1 font-mono text-[11px] text-slate-400">
                      Entry: {s.entry_point.compass} · Rev {s.revision_number} · Siege:{' '}
                      {s.siege_recommendation ?? 'None'}
                    </div>
                  </button>
                ))}
              </div>

              {activeStrat && (
                <div className="grid gap-6 lg:grid-cols-12">
                  {/* Deployment Stages & Spell Relative Windows */}
                  <div className="game-panel-forest space-y-4 p-5 lg:col-span-6">
                    <h3 className="font-game-display text-sm font-bold tracking-wider text-amber-200 uppercase">
                      Deployment Stages &amp; Funnel Execution
                    </h3>
                    <p className="text-xs text-slate-400">{activeStrat.funnel_plan.method}</p>
                    <div className="space-y-2">
                      {activeStrat.deployment_stages.map((st) => (
                        <div key={st.stage_order} className="rounded border border-slate-800 bg-[#080d1a] p-3 text-xs">
                          <div className="flex items-center justify-between">
                            <span className="font-semibold text-emerald-300">{st.name}</span>
                            <span className="font-mono text-[10px] text-slate-400">{st.timing_window}</span>
                          </div>
                          <p className="mt-1 text-slate-300">{st.action}</p>
                        </div>
                      ))}
                    </div>

                    <h3 className="pt-2 text-xs font-semibold text-slate-100 uppercase">
                      Spell Recommendations (Relative Stage Windows)
                    </h3>
                    <div className="space-y-2">
                      {activeStrat.spell_stages.map((sp) => (
                        <div key={sp.stage_order} className="rounded border border-slate-800 bg-[#080d1a] p-3 text-xs">
                          <div className="flex items-center justify-between">
                            <span className="font-semibold text-sky-300">
                              #{sp.stage_order} · {sp.spell_name} x{sp.quantity}
                            </span>
                            <span className="font-mono text-[10px] text-slate-400">
                              ({sp.target_x}, {sp.target_y})
                            </span>
                          </div>
                          <div className="mt-0.5 font-mono text-[10px] text-amber-300">
                            Window: {sp.timing_window}
                          </div>
                          <p className="mt-1 text-[11px] text-slate-300">{sp.reason}</p>
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* Tactical Q&A Explanations & Weaknesses */}
                  <div className="game-panel-parchment space-y-3 p-5 text-slate-900 lg:col-span-6">
                    <h3 className="font-game-display text-sm font-bold tracking-wider text-amber-950 uppercase">
                      Tactical Reasoning &amp; Known Weaknesses
                    </h3>
                    {[
                      ['Why this entry point?', activeStrat.explanations.why_entry_point],
                      ['Why this army composition?', activeStrat.explanations.why_army_composition],
                      ['Greatest threats addressed?', activeStrat.explanations.greatest_threats],
                      ['How funneling works?', activeStrat.explanations.funnel_execution],
                      ['Fallback if main path fails?', activeStrat.explanations.fallback_if_path_fails],
                      ['Missing information?', activeStrat.explanations.missing_information],
                    ].map(([q, ans]) => (
                      <div key={q} className="rounded border border-slate-800 bg-[#080d1a] p-3 text-xs">
                        <div className="font-medium text-sky-300">{q}</div>
                        <p className="mt-1 text-slate-300">{ans}</p>
                      </div>
                    ))}

                    <div className="rounded border border-amber-500/30 bg-amber-500/5 p-3 text-xs">
                      <div className="font-medium text-amber-300">Hero Sequence &amp; Assumptions</div>
                      <ul className="mt-1 list-disc space-y-1 pl-4 text-[11px] text-slate-300">
                        {activeStrat.hero_sequence.map((h) => (
                          <li key={h.order}>
                            {h.order}. {h.hero_name} ({h.level ?? 'Lvl ?'}) — {h.role} [{h.timing_window}]
                          </li>
                        ))}
                        {activeStrat.known_weaknesses.map((w, i) => (
                          <li key={`w-${i}`} className="text-amber-200/90">
                            Weakness: {w}
                          </li>
                        ))}
                      </ul>
                    </div>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}
