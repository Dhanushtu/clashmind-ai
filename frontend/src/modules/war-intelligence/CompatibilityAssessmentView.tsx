import { AlertTriangle, CheckCircle2, Info, Save, Trash2 } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { useWarRoom } from '../../app/WarRoomContext';
import { StatusBadge } from '../../components/ui/StatusBadge';

export function CompatibilityAssessmentView() {
  const { players, targets, assessments, isMutating, saveAssessment, removeAssessment } =
    useWarRoom();

  const [selectedPlayerId, setSelectedPlayerId] = useState<number>(players[0]?.id ?? 0);
  const [selectedTargetId, setSelectedTargetId] = useState<number>(targets[0]?.id ?? 0);
  const effectivePlayerId =
    players.length === 0
      ? 0
      : players.some((p) => p.id === selectedPlayerId)
        ? selectedPlayerId
        : players[0].id;
  const effectiveTargetId =
    targets.length === 0
      ? 0
      : targets.some((t) => t.id === selectedTargetId)
        ? selectedTargetId
        : targets[0].id;

  const [utilityScore, setUtilityScore] = useState<string>('');
  const [isEligible, setIsEligible] = useState<boolean>(true);
  const [eligibilityReason, setEligibilityReason] = useState<string>('');
  const [verifiedBy, setVerifiedBy] = useState<string>('War Strategist');
  const [notes, setNotes] = useState<string>('');
  const [formError, setFormError] = useState<string | null>(null);
  const [saveSuccess, setSaveSuccess] = useState<string | null>(null);

  const assessmentMap = new Map(
    assessments.map((a) => [`${a.player_id}-${a.enemy_target_id}`, a])
  );

  const existingPair = assessments.find(
    (a) => a.player_id === effectivePlayerId && a.enemy_target_id === effectiveTargetId
  );
  const pairSyncKey = `${effectivePlayerId}-${effectiveTargetId}-${existingPair?.updated_at ?? 'none'}`;
  const [prevPairSyncKey, setPrevPairSyncKey] = useState(pairSyncKey);

  if (pairSyncKey !== prevPairSyncKey) {
    setPrevPairSyncKey(pairSyncKey);
    setSelectedPlayerId(effectivePlayerId);
    setSelectedTargetId(effectiveTargetId);
    if (existingPair) {
      setUtilityScore(String(existingPair.utility_score));
      setIsEligible(existingPair.is_eligible);
      setEligibilityReason(existingPair.eligibility_reason ?? '');
      setVerifiedBy(existingPair.verified_by ?? 'War Strategist');
      setNotes(existingPair.notes ?? '');
    } else {
      setUtilityScore('');
      setIsEligible(true);
      setEligibilityReason('');
      setNotes('');
    }
  }

  function selectCell(playerId: number, targetId: number) {
    setSelectedPlayerId(playerId);
    setSelectedTargetId(targetId);
    setFormError(null);
    setSaveSuccess(null);
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setFormError(null);
    setSaveSuccess(null);

    if (!selectedPlayerId || !selectedTargetId) {
      setFormError('Select both an allied player and an enemy target.');
      return;
    }
    if (utilityScore.trim() === '') {
      setFormError('Utility score must be a finite number between 0 and 100.');
      return;
    }
    const parsedScore = Number(utilityScore);
    if (!Number.isFinite(parsedScore) || parsedScore < 0 || parsedScore > 100) {
      setFormError('Utility score must be a finite number between 0 and 100.');
      return;
    }

    try {
      await saveAssessment({
        player_id: selectedPlayerId,
        enemy_target_id: selectedTargetId,
        utility_score: parsedScore,
        is_eligible: isEligible,
        eligibility_reason: eligibilityReason.trim() || null,
        confidence_label: 'manual_verified',
        verified_by: verifiedBy.trim() || null,
        notes: notes.trim() || null,
      });
      setSaveSuccess('Compatibility assessment persisted to SQLite.');
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Unable to save assessment.');
    }
  }

  return (
    <div className="space-y-5">
      <div className="game-panel-parchment flex items-start gap-2.5 rounded-xl px-4 py-3 text-xs text-[#2b1d0f]">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#8a5514]" />
        <span>
          <strong>No Fabricated Scores:</strong> Unassessed cells stay explicitly marked{' '}
          <span className="font-mono font-bold text-[#9a4d09]">MISSING</span> and are forbidden by the OR-Tools
          optimizer. Utility scores (0–100) represent verified assignment weights — never treat them
          as guaranteed attack success probabilities.
        </span>
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        {/* Matrix View */}
        <section className="game-panel-stone rounded-2xl p-5 xl:col-span-2">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-game-display text-sm font-bold text-amber-100 uppercase">
                Verified Compatibility Matrix
              </h2>
              <p className="font-mono text-[11px] text-slate-400">
                Click any cell to edit or submit a verified score
              </p>
            </div>
            <div className="flex items-center gap-2 font-mono text-[10px]">
              <StatusBadge tone="green">ELIGIBLE</StatusBadge>
              <StatusBadge tone="red">INELIGIBLE</StatusBadge>
              <StatusBadge tone="amber">MISSING</StatusBadge>
            </div>
          </div>

          {players.length === 0 || targets.length === 0 ? (
            <div className="py-10 text-center text-xs text-slate-400">
              Add at least one allied player and one enemy target to populate the compatibility matrix.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-xs">
                <thead>
                  <tr className="border-b border-slate-800 font-mono text-[11px] text-slate-400">
                    <th className="py-2 pr-3 text-left">Player \ Target</th>
                    {targets.map((t) => (
                      <th key={t.id} className="min-w-[96px] px-2 py-2 text-center">
                        <div className="text-slate-200">#{t.map_position}</div>
                        <div className="truncate text-[10px] text-slate-500">
                          TH{t.town_hall} {!t.is_available ? '(Closed)' : ''}
                        </div>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {players.map((p) => (
                    <tr key={p.id}>
                      <td className="py-2.5 pr-3 font-medium text-slate-200">
                        <div>{p.name}</div>
                        <div className="font-mono text-[10px] text-slate-500">
                          TH{p.town_hall} · {p.remaining_attacks} atk
                        </div>
                      </td>
                      {targets.map((t) => {
                        const cell = assessmentMap.get(`${p.id}-${t.id}`);
                        const isSelected = selectedPlayerId === p.id && selectedTargetId === t.id;
                        return (
                          <td key={t.id} className="p-1.5 text-center">
                            <button
                              type="button"
                              onClick={() => selectCell(p.id, t.id)}
                              className={`w-full rounded border px-2 py-2 font-mono text-xs transition ${
                                isSelected ? 'ring-2 ring-sky-400 ' : ''
                              }${
                                cell
                                  ? cell.is_eligible
                                    ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-200 hover:bg-emerald-500/20'
                                    : 'border-rose-500/40 bg-rose-500/10 text-rose-300 hover:bg-rose-500/20'
                                  : 'border-amber-500/25 bg-amber-500/5 text-amber-300/80 hover:bg-amber-500/15'
                              }`}
                            >
                              {cell ? (
                                <>
                                  <div className="font-semibold">{cell.utility_score.toFixed(1)}</div>
                                  <div className="text-[9px] uppercase">
                                    {cell.is_eligible ? 'ELIG' : 'BLOCK'}
                                  </div>
                                </>
                              ) : (
                                <div className="text-[10px]">MISSING</div>
                              )}
                            </button>
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        {/* Assessment Editor */}
        <section className="game-panel-forest rounded-2xl p-5">
          <h2 className="font-game-display border-b border-amber-500/25 pb-3 text-sm font-bold text-amber-100 uppercase">
            Submit Verified Assessment
          </h2>

          <form onSubmit={(e) => void handleSubmit(e)} className="mt-4 space-y-3.5" noValidate>
            <div>
              <label className="mb-1 block font-mono text-[11px] text-slate-400" htmlFor="assess-player">
                Allied Player
              </label>
              <select
                id="assess-player"
                value={selectedPlayerId}
                onChange={(e) => selectCell(Number(e.target.value), selectedTargetId)}
                className="w-full rounded-md border border-slate-700 bg-[#070c17] px-3 py-2 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
              >
                {players.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} (TH{p.town_hall}, {p.remaining_attacks} atk)
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block font-mono text-[11px] text-slate-400" htmlFor="assess-target">
                Enemy Target
              </label>
              <select
                id="assess-target"
                value={selectedTargetId}
                onChange={(e) => selectCell(selectedPlayerId, Number(e.target.value))}
                className="w-full rounded-md border border-slate-700 bg-[#070c17] px-3 py-2 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
              >
                {targets.map((t) => (
                  <option key={t.id} value={t.id}>
                    #{t.map_position} {t.name} (TH{t.town_hall})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block font-mono text-[11px] text-slate-400" htmlFor="assess-utility">
                Utility Score (0.0 – 100.0)
              </label>
              <input
                id="assess-utility"
                type="number"
                step="0.5"
                value={utilityScore}
                onChange={(e) => setUtilityScore(e.target.value)}
                className="w-full rounded-md border border-slate-700 bg-[#070c17] px-3 py-2 font-mono text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
              />
            </div>

            <label className="flex items-center gap-2 text-xs text-slate-200">
              <input
                type="checkbox"
                checked={isEligible}
                onChange={(e) => setIsEligible(e.target.checked)}
                className="rounded border-slate-600 bg-slate-900 text-sky-500"
              />
              Eligible for War Assignment
            </label>

            <div>
              <label className="mb-1 block font-mono text-[11px] text-slate-400" htmlFor="assess-reason">
                Eligibility / Matchup Reason
              </label>
              <input
                id="assess-reason"
                type="text"
                value={eligibilityReason}
                onChange={(e) => setEligibilityReason(e.target.value)}
                placeholder="e.g. Verified Warden Walk + Root Rider funnel"
                className="w-full rounded-md border border-slate-700 bg-[#070c17] px-3 py-2 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block font-mono text-[11px] text-slate-400" htmlFor="assess-verifier">
                Verified By
              </label>
              <input
                id="assess-verifier"
                type="text"
                value={verifiedBy}
                onChange={(e) => setVerifiedBy(e.target.value)}
                className="w-full rounded-md border border-slate-700 bg-[#070c17] px-3 py-2 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
              />
            </div>

            {formError && (
              <div role="alert" className="flex items-center gap-1.5 text-xs text-rose-400">
                <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                <span>{formError}</span>
              </div>
            )}

            {saveSuccess && (
              <div className="flex items-center gap-1.5 text-xs text-emerald-300">
                <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                <span>{saveSuccess}</span>
              </div>
            )}

            <div className="flex gap-2">
              <button
                type="submit"
                disabled={isMutating || players.length === 0 || targets.length === 0}
                className="inline-flex flex-1 items-center justify-center gap-2 rounded-xl border-2 border-[#ffd97d]/80 bg-gradient-to-b from-[#f6c453] via-[#dca027] to-[#b1750f] py-2 font-mono text-xs font-bold text-[#221504] shadow-[0_3px_0_#764b06] transition hover:brightness-110 active:translate-y-0.5 disabled:opacity-50"
              >
                <Save className="h-3.5 w-3.5" />
                Save Assessment
              </button>

              {assessmentMap.has(`${selectedPlayerId}-${selectedTargetId}`) && (
                <button
                  type="button"
                  aria-label="Delete selected assessment"
                  disabled={isMutating}
                  onClick={() => {
                    const existing = assessmentMap.get(`${selectedPlayerId}-${selectedTargetId}`);
                    if (existing) void removeAssessment(existing.id);
                  }}
                  className="inline-flex items-center justify-center rounded-md border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-rose-300 hover:bg-rose-500/20"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              )}
            </div>
          </form>
        </section>
      </div>
    </div>
  );
}
