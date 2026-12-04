import {
  Activity,
  AlertTriangle,
  Brain,
  CheckCircle2,
  Database,
  RefreshCw,
  ShieldAlert,
  Sparkles,
} from 'lucide-react';
import { useEffect, useState, type FormEvent } from 'react';
import { useWarRoom } from '../../app/WarRoomContext';
import { GameButton, GoldButton } from '../../components/game/GameButton';
import { GamePanel, ParchmentPanel, StonePanel } from '../../components/game/GamePanels';
import { ErrorBanner } from '../../components/ui/ErrorBanner';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { warPredictorApi } from '../../services/api';
import type {
  CocApiIngestResult,
  WarAttackPredictionResult,
  WarPredictorStatus,
} from '../../types/warRoom';

export function WarAttackPredictorView() {
  const { activeWar, players, targets } = useWarRoom();

  const [status, setStatus] = useState<WarPredictorStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [ingestResult, setIngestResult] = useState<CocApiIngestResult | null>(null);
  const [clanTag, setClanTag] = useState('#2PP');

  // Mode 1 Pre-Attack Form State (strictly zero post-attack fields)
  const [attackerTag, setAttackerTag] = useState('');
  const [attackerTh, setAttackerTh] = useState(16);
  const [attackerMapPos, setAttackerMapPos] = useState(1);
  const [attackerHeroSum, setAttackerHeroSum] = useState('');
  const [defenderTh, setDefenderTh] = useState(16);
  const [defenderMapPos, setDefenderMapPos] = useState(1);
  const [warSize, setWarSize] = useState(15);
  const [attackOrder, setAttackOrder] = useState(1);
  const [isCleanup, setIsCleanup] = useState(false);
  const [priorStars, setPriorStars] = useState(0);

  const [mode1Result, setMode1Result] = useState<WarAttackPredictionResult | null>(null);
  const [mode2Result, setMode2Result] = useState<WarAttackPredictionResult | null>(null);

  async function refreshStatus() {
    setLoading(true);
    setError(null);
    try {
      const s = await warPredictorApi.getStatus();
      setStatus(s);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load War Predictor status.');
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    let active = true;
    void Promise.resolve().then(() => {
      if (active) void refreshStatus();
    });
    return () => {
      active = false;
    };
  }, []);

  async function handleIngestClan(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await warPredictorApi.ingestCocWar(clanTag);
      setIngestResult(res);
      await refreshStatus();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'CoC API ingestion failed.');
    } finally {
      setBusy(false);
    }
  }

  async function handleTrainModel() {
    setBusy(true);
    setError(null);
    try {
      await warPredictorApi.trainModel('Trained via Module 1 War Attack Predictor UI');
      await refreshStatus();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Pre-Attack model training failed.');
    } finally {
      setBusy(false);
    }
  }

  async function handleRunMode1(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await warPredictorApi.predict({
        war_id: activeWar?.id ?? null,
        mode: 'pre_attack',
        attacker_tag: attackerTag.trim() || null,
        attacker_th: attackerTh,
        attacker_map_pos: attackerMapPos,
        attacker_hero_sum: attackerHeroSum.trim() ? Number(attackerHeroSum) : null,
        defender_th: defenderTh,
        defender_map_pos: defenderMapPos,
        war_size: warSize,
        attack_order: attackOrder,
        is_cleanup_attempt: isCleanup,
        prior_best_stars_on_defender: priorStars,
      });
      setMode1Result(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Pre-Attack prediction failed.');
    } finally {
      setBusy(false);
    }
  }

  async function handleCheckMode2() {
    setBusy(true);
    setError(null);
    try {
      const res = await warPredictorApi.predict({
        war_id: activeWar?.id ?? null,
        mode: 'in_attack_live',
        attacker_th: attackerTh,
        attacker_map_pos: attackerMapPos,
        defender_th: defenderTh,
        defender_map_pos: defenderMapPos,
        war_size: warSize,
        attack_order: attackOrder,
        is_cleanup_attempt: isCleanup,
        prior_best_stars_on_defender: priorStars,
      });
      setMode2Result(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Mode 2 check failed.');
    } finally {
      setBusy(false);
    }
  }

  const latestMetrics = (status?.latest_model?.metrics ?? {}) as Record<string, unknown>;
  const cm = latestMetrics.confusion_matrix as number[][] | undefined;

  return (
    <div className="space-y-6">
      <GamePanel
        title="Module 1 · War Attack Predictor (Anti-Leakage ML Engine)"
        subtitle="Calibrated Pre-Attack 3-Star Likelihood & Official CoC API War History Ingestion"
        badge={
          status ? (
            <StatusBadge tone={status.mode_1_ready ? 'green' : 'amber'}>
              {status.mode_1_ready
                ? `MODE 1 READY (${status.dataset_rows} attacks / ${status.distinct_wars} wars)`
                : `INSUFFICIENT DATA (${status.dataset_rows}/${status.min_rows_required})`}
            </StatusBadge>
          ) : (
            <StatusBadge tone="slate">LOADING...</StatusBadge>
          )
        }
        headerRight={
          <GameButton
            size="sm"
            tone="stone"
            loading={loading}
            icon={<RefreshCw className="h-3.5 w-3.5" />}
            onClick={() => void refreshStatus()}
          >
            Refresh Status
          </GameButton>
        }
      >
        {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

        <div className="grid gap-3 md:grid-cols-4">
          <div className="rounded-xl border border-amber-500/30 bg-black/35 p-3 text-xs">
            <div className="font-mono text-[10px] text-amber-300/80 uppercase">Official CoC API Key</div>
            <div className="mt-1 font-bold text-amber-100">
              {status?.coc_api_configured ? 'CONFIGURED (Backend Only)' : 'NOT CONFIGURED'}
            </div>
          </div>
          <div className="rounded-xl border border-amber-500/30 bg-black/35 p-3 text-xs">
            <div className="font-mono text-[10px] text-amber-300/80 uppercase">Ingested War Attacks</div>
            <div className="mt-1 font-mono font-bold text-emerald-200">
              {status?.dataset_rows ?? 0} rows · {status?.distinct_wars ?? 0} wars
            </div>
          </div>
          <div className="rounded-xl border border-amber-500/30 bg-black/35 p-3 text-xs">
            <div className="font-mono text-[10px] text-amber-300/80 uppercase">Mode 1 · Pre-Attack ML</div>
            <div className="mt-1 font-bold text-sky-200">
              {status?.latest_model?.model_version ?? 'No trained artifact yet'}
            </div>
          </div>
          <div className="rounded-xl border border-rose-500/35 bg-rose-950/35 p-3 text-xs">
            <div className="font-mono text-[10px] text-rose-200 uppercase">Mode 2 · In-Attack Live</div>
            <div className="mt-1 font-bold text-rose-100">
              {status?.mode_2_status ?? 'NOT_IMPLEMENTED'}
            </div>
          </div>
        </div>
      </GamePanel>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Mode 1 Pre-Attack Form + Mode 2 Explicit Boundary */}
        <div className="space-y-5 lg:col-span-7">
          <StonePanel
            title="Mode 1 · Pre-Attack 3-Star Likelihood Estimator"
            subtitle="Strictly pre-attack inputs only (post-attack duration_seconds, destruction_pct, and stars are excluded)."
            badge={<Brain className="h-4 w-4 text-sky-300" />}
          >
            <form onSubmit={(e) => void handleRunMode1(e)} className="space-y-4 text-xs">
              {(players.length > 0 || targets.length > 0) && (
                <div className="grid gap-3 rounded-lg border border-slate-700/70 bg-black/30 p-3 sm:grid-cols-2">
                  <div>
                    <label htmlFor="pred-prefill-att" className="mb-1 block font-mono text-[10px] text-amber-200">
                      Prefill from Active War Roster
                    </label>
                    <select
                      id="pred-prefill-att"
                      aria-label="Prefill Attacker"
                      defaultValue=""
                      onChange={(e) => {
                        const p = players.find((pl) => pl.id === Number(e.target.value));
                        if (p) {
                          setAttackerTh(p.town_hall);
                          if (p.player_tag) setAttackerTag(p.player_tag);
                        }
                      }}
                      className="w-full rounded border border-slate-700 bg-[#080d1a] px-2 py-1.5 text-slate-100"
                    >
                      <option value="">Manual attacker input</option>
                      {players.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.name} (TH{p.town_hall})
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label htmlFor="pred-prefill-def" className="mb-1 block font-mono text-[10px] text-amber-200">
                      Prefill Enemy Target
                    </label>
                    <select
                      id="pred-prefill-def"
                      aria-label="Prefill Defender"
                      defaultValue=""
                      onChange={(e) => {
                        const t = targets.find((tg) => tg.id === Number(e.target.value));
                        if (t) {
                          setDefenderTh(t.town_hall);
                          setDefenderMapPos(t.map_position);
                          setPriorStars(t.stars_earned);
                          setIsCleanup(t.stars_earned > 0);
                        }
                      }}
                      className="w-full rounded border border-slate-700 bg-[#080d1a] px-2 py-1.5 text-slate-100"
                    >
                      <option value="">Manual target input</option>
                      {targets.map((t) => (
                        <option key={t.id} value={t.id}>
                          #{t.map_position} {t.name} (TH{t.town_hall})
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
              )}

              <div className="grid gap-3 sm:grid-cols-3">
                <div>
                  <label htmlFor="pred-att-th" className="mb-1 block text-slate-300">Attacker TH</label>
                  <input
                    id="pred-att-th"
                    type="number"
                    min={1}
                    max={19}
                    value={attackerTh}
                    onChange={(e) => setAttackerTh(Number(e.target.value))}
                    className="w-full rounded border border-slate-700 bg-[#080d1a] px-2.5 py-1.5 font-mono text-slate-100"
                  />
                </div>
                <div>
                  <label htmlFor="pred-def-th" className="mb-1 block text-slate-300">Defender TH</label>
                  <input
                    id="pred-def-th"
                    type="number"
                    min={1}
                    max={19}
                    value={defenderTh}
                    onChange={(e) => setDefenderTh(Number(e.target.value))}
                    className="w-full rounded border border-slate-700 bg-[#080d1a] px-2.5 py-1.5 font-mono text-slate-100"
                  />
                </div>
                <div>
                  <label htmlFor="pred-att-tag" className="mb-1 block text-slate-300">Attacker Tag (Opt)</label>
                  <input
                    id="pred-att-tag"
                    type="text"
                    placeholder="#PLAYER"
                    value={attackerTag}
                    onChange={(e) => setAttackerTag(e.target.value)}
                    className="w-full rounded border border-slate-700 bg-[#080d1a] px-2.5 py-1.5 font-mono text-slate-100"
                  />
                </div>
                <div>
                  <label htmlFor="pred-att-pos" className="mb-1 block text-slate-300">Attacker Map #</label>
                  <input
                    id="pred-att-pos"
                    type="number"
                    min={1}
                    max={50}
                    value={attackerMapPos}
                    onChange={(e) => setAttackerMapPos(Number(e.target.value))}
                    className="w-full rounded border border-slate-700 bg-[#080d1a] px-2.5 py-1.5 font-mono text-slate-100"
                  />
                </div>
                <div>
                  <label htmlFor="pred-def-pos" className="mb-1 block text-slate-300">Defender Map #</label>
                  <input
                    id="pred-def-pos"
                    type="number"
                    min={1}
                    max={50}
                    value={defenderMapPos}
                    onChange={(e) => setDefenderMapPos(Number(e.target.value))}
                    className="w-full rounded border border-slate-700 bg-[#080d1a] px-2.5 py-1.5 font-mono text-slate-100"
                  />
                </div>
                <div>
                  <label htmlFor="pred-hero-sum" className="mb-1 block text-slate-300">Hero Sum (Opt)</label>
                  <input
                    id="pred-hero-sum"
                    type="number"
                    placeholder="Unknown"
                    value={attackerHeroSum}
                    onChange={(e) => setAttackerHeroSum(e.target.value)}
                    className="w-full rounded border border-slate-700 bg-[#080d1a] px-2.5 py-1.5 font-mono text-slate-100"
                  />
                </div>
                <div>
                  <label htmlFor="pred-war-size" className="mb-1 block text-slate-300">War Size</label>
                  <input
                    id="pred-war-size"
                    type="number"
                    min={5}
                    max={50}
                    value={warSize}
                    onChange={(e) => setWarSize(Number(e.target.value))}
                    className="w-full rounded border border-slate-700 bg-[#080d1a] px-2.5 py-1.5 font-mono text-slate-100"
                  />
                </div>
                <div>
                  <label htmlFor="pred-atk-order" className="mb-1 block text-slate-300">Attack Order #</label>
                  <input
                    id="pred-atk-order"
                    type="number"
                    min={1}
                    max={200}
                    value={attackOrder}
                    onChange={(e) => setAttackOrder(Number(e.target.value))}
                    className="w-full rounded border border-slate-700 bg-[#080d1a] px-2.5 py-1.5 font-mono text-slate-100"
                  />
                </div>
                <div>
                  <label htmlFor="pred-prior-stars" className="mb-1 block text-slate-300">Prior Best Stars</label>
                  <input
                    id="pred-prior-stars"
                    type="number"
                    min={0}
                    max={3}
                    value={priorStars}
                    onChange={(e) => setPriorStars(Number(e.target.value))}
                    className="w-full rounded border border-slate-700 bg-[#080d1a] px-2.5 py-1.5 font-mono text-slate-100"
                  />
                </div>
                <div className="flex items-end pb-1">
                  <label className="flex items-center gap-2 text-slate-200">
                    <input
                      type="checkbox"
                      checked={isCleanup}
                      onChange={(e) => setIsCleanup(e.target.checked)}
                    />
                    Cleanup Attempt
                  </label>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-3">
                <GoldButton type="submit" loading={busy} icon={<Sparkles className="h-3.5 w-3.5" />}>
                  Predict Pre-Attack 3-Star Odds
                </GoldButton>
                <GameButton
                  type="button"
                  tone="stone"
                  loading={busy}
                  icon={<Activity className="h-3.5 w-3.5" />}
                  onClick={() => void handleCheckMode2()}
                >
                  Check Mode 2 Live Predictor
                </GameButton>
              </div>
            </form>

            {mode1Result && (
              <div className="mt-4 space-y-2 rounded-xl border border-amber-500/35 bg-black/45 p-4 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <StatusBadge
                    tone={
                      mode1Result.status === 'PREDICTED'
                        ? 'green'
                        : mode1Result.status === 'INSUFFICIENT_DATA'
                          ? 'amber'
                          : 'red'
                    }
                  >
                    {mode1Result.status} · {mode1Result.provenance_tag}
                  </StatusBadge>
                  {mode1Result.three_star_probability_pct != null && (
                    <span className="font-mono text-base font-bold text-emerald-300">
                      {mode1Result.three_star_probability_pct}% 3-Star Likelihood
                    </span>
                  )}
                </div>
                <p className="text-slate-200">{mode1Result.confidence_note}</p>
                {mode1Result.top_feature_importances.length > 0 && (
                  <div className="grid gap-1.5 pt-1 sm:grid-cols-2">
                    {mode1Result.top_feature_importances.map((f) => (
                      <div
                        key={f.feature}
                        className="flex items-center justify-between rounded border border-slate-700/70 bg-black/35 px-2 py-1 font-mono text-[10px]"
                      >
                        <span className="text-slate-300">{f.feature}</span>
                        <span className="text-amber-300">{(f.importance * 100).toFixed(1)}%</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {mode2Result && (
              <div className="mt-3 rounded-xl border border-rose-500/40 bg-rose-950/40 p-3 text-xs text-rose-100">
                <div className="flex items-center gap-2 font-bold">
                  <ShieldAlert className="h-4 w-4 text-rose-300" />
                  Mode 2 Status: {mode2Result.status}
                </div>
                <p className="mt-1">{mode2Result.confidence_note}</p>
              </div>
            )}
          </StonePanel>
        </div>

        {/* Right: CoC API Ingestion & Model Evaluation Panel */}
        <div className="space-y-5 lg:col-span-5">
          <StonePanel
            title="Official CoC API Polling & Training"
            subtitle="Polls backend `/clans/{tag}/currentwar` with server-side key and deduplicates wars."
            badge={<Database className="h-4 w-4 text-amber-300" />}
          >
            <form onSubmit={(e) => void handleIngestClan(e)} className="space-y-3 text-xs">
              <div className="flex gap-2">
                <input
                  type="text"
                  aria-label="Clan Tag"
                  value={clanTag}
                  onChange={(e) => setClanTag(e.target.value)}
                  placeholder="#2PP"
                  className="flex-1 rounded border border-slate-700 bg-[#080d1a] px-2.5 py-1.5 font-mono text-slate-100"
                />
                <GameButton type="submit" tone="royal" loading={busy}>
                  Poll CoC War
                </GameButton>
              </div>
            </form>

            {ingestResult && (
              <div className="mt-3 rounded border border-emerald-500/35 bg-emerald-950/35 p-2.5 text-xs text-emerald-100">
                {ingestResult.message}
              </div>
            )}

            <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-700/70 pt-3">
              <span className="text-[11px] text-slate-300">
                Requires {status?.min_rows_required ?? 30}+ attacks across {status?.min_wars_required ?? 3}+ wars
              </span>
              <GoldButton
                type="button"
                size="sm"
                loading={busy}
                disabled={!status?.mode_1_ready}
                onClick={() => void handleTrainModel()}
              >
                Train Calibrated Model
              </GoldButton>
            </div>
          </StonePanel>

          <ParchmentPanel
            title="War-Grouped Cross-Validation Report"
            subtitle="Evaluated with StratifiedGroupKFold(group=war_key) and calibrated probabilities."
            badge={<CheckCircle2 className="h-4 w-4 text-emerald-800" />}
          >
            {!status?.latest_model ? (
              <div className="flex items-start gap-2 text-xs text-amber-950">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-800" />
                <span>
                  No serialized model artifact exists yet. Ingest real Clan Wars via CoC API or verified war logs, then train Mode 1.
                </span>
              </div>
            ) : (
              <div className="space-y-2 text-xs text-amber-950">
                <div className="font-mono text-[11px] font-bold">
                  {status.latest_model.model_version} · {status.latest_model.algorithm}
                </div>
                <div className="grid grid-cols-2 gap-2 font-mono text-[11px]">
                  <div>CV Accuracy: {String(latestMetrics.cv_accuracy ?? 'N/A')}</div>
                  <div>Majority Base: {String(latestMetrics.majority_baseline_accuracy ?? 'N/A')}</div>
                  <div>CV ROC-AUC: {String(latestMetrics.cv_roc_auc ?? 'N/A')}</div>
                  <div>CV Brier Score: {String(latestMetrics.cv_brier_score ?? 'N/A')}</div>
                  <div>CV F1: {String(latestMetrics.cv_f1 ?? 'N/A')}</div>
                  <div>3★ Rate: {(status.latest_model.positive_rate * 100).toFixed(1)}%</div>
                </div>
                {cm && (
                  <div className="rounded border border-amber-900/25 bg-white/50 p-2 font-mono text-[10px]">
                    Confusion Matrix [[TN, FP], [FN, TP]]: {JSON.stringify(cm)}
                  </div>
                )}
                <div className="text-[10px] text-amber-900">
                  Excluded post-attack columns: {status.latest_model.forbidden_post_attack_features.join(', ')}
                </div>
              </div>
            )}
          </ParchmentPanel>
        </div>
      </div>
    </div>
  );
}
