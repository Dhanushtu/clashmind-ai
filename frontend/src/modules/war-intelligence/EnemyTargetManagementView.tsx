import { Crosshair, Minus, Plus, Trash2 } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { useWarRoom } from '../../app/WarRoomContext';
import { StatusBadge } from '../../components/ui/StatusBadge';

export function EnemyTargetManagementView() {
  const { activeWarId, targets, isMutating, addTarget, editTarget, removeTarget } = useWarRoom();

  const nextAvailablePos =
    targets.length > 0 ? Math.min(50, Math.max(...targets.map((t) => t.map_position)) + 1) : 1;

  const [mapPosition, setMapPosition] = useState<number>(nextAvailablePos);
  const [name, setName] = useState('');
  const [townHall, setTownHall] = useState(16);
  const [attackCapacity, setAttackCapacity] = useState(1);
  const [isAvailable, setIsAvailable] = useState(true);
  const [starsEarned, setStarsEarned] = useState(0);
  const [destructionPct, setDestructionPct] = useState(0);
  const [baseNotes, setBaseNotes] = useState('');
  const [validationError, setValidationError] = useState<string | null>(null);
  const targetSyncKey = `${activeWarId ?? 'none'}-${nextAvailablePos}`;
  const [prevTargetSyncKey, setPrevTargetSyncKey] = useState(targetSyncKey);

  if (targetSyncKey !== prevTargetSyncKey) {
    setPrevTargetSyncKey(targetSyncKey);
    setMapPosition(nextAvailablePos);
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setValidationError(null);
    if (!name.trim()) {
      setValidationError('Target base label is required.');
      return;
    }
    if (!Number.isInteger(mapPosition) || mapPosition < 1 || mapPosition > 50) {
      setValidationError('Map position must be an integer between 1 and 50.');
      return;
    }
    if (!Number.isInteger(townHall) || townHall < 1 || townHall > 19) {
      setValidationError('Enemy Town Hall must be between 1 and 19.');
      return;
    }
    if (!Number.isInteger(attackCapacity) || attackCapacity < 0 || attackCapacity > 10) {
      setValidationError('Attack capacity must be between 0 and 10.');
      return;
    }
    if (!Number.isInteger(starsEarned) || starsEarned < 0 || starsEarned > 3) {
      setValidationError('Stars earned must be between 0 and 3.');
      return;
    }
    if (!Number.isFinite(destructionPct) || destructionPct < 0 || destructionPct > 100) {
      setValidationError('Destruction percentage must be between 0 and 100.');
      return;
    }

    try {
      await addTarget({
        map_position: mapPosition,
        name: name.trim(),
        town_hall: townHall,
        is_available: isAvailable,
        attack_capacity: attackCapacity,
        stars_earned: starsEarned,
        destruction_pct: destructionPct,
        base_notes: baseNotes.trim() || null,
      });
      setName('');
      setBaseNotes('');
      setMapPosition((prev) => Math.min(50, prev + 1));
    } catch (err) {
      setValidationError(err instanceof Error ? err.message : 'Failed to create enemy target.');
    }
  }

  return (
    <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
      {/* Add Target Form */}
      <section className="game-panel-forest rounded-2xl p-5">
        <div className="flex items-center gap-2 border-b border-amber-500/25 pb-3">
          <Crosshair className="h-4 w-4 text-rose-400" />
          <h2 className="font-game-display text-sm font-bold text-amber-100 uppercase">
            Add Enemy Target
          </h2>
        </div>

        <form onSubmit={(e) => void handleSubmit(e)} className="mt-4 space-y-3.5" noValidate>
          <div className="grid grid-cols-3 gap-2.5">
            <div>
              <label className="mb-1 block font-mono text-[11px] text-slate-400" htmlFor="target-pos">
                Map #
              </label>
              <input
                id="target-pos"
                type="number"
                min={1}
                max={50}
                value={mapPosition}
                onChange={(e) => setMapPosition(Number(e.target.value))}
                className="w-full rounded-md border border-slate-700 bg-[#070c17] px-3 py-2 font-mono text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
              />
            </div>
            <div className="col-span-2">
              <label className="mb-1 block font-mono text-[11px] text-slate-400" htmlFor="target-name">
                Base Name / Label *
              </label>
              <input
                id="target-name"
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. Citadel Box #1"
                className="w-full rounded-md border border-slate-700 bg-[#070c17] px-3 py-2 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block font-mono text-[11px] text-slate-400" htmlFor="target-th">
                Town Hall (1-19)
              </label>
              <input
                id="target-th"
                type="number"
                min={1}
                max={19}
                value={townHall}
                onChange={(e) => setTownHall(Number(e.target.value))}
                className="w-full rounded-md border border-slate-700 bg-[#070c17] px-3 py-2 font-mono text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block font-mono text-[11px] text-slate-400" htmlFor="target-cap">
                Attack Capacity
              </label>
              <input
                id="target-cap"
                type="number"
                min={0}
                max={10}
                value={attackCapacity}
                onChange={(e) => setAttackCapacity(Number(e.target.value))}
                className="w-full rounded-md border border-slate-700 bg-[#070c17] px-3 py-2 font-mono text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block font-mono text-[11px] text-slate-400" htmlFor="target-stars">
                Stars Earned (0-3)
              </label>
              <input
                id="target-stars"
                type="number"
                min={0}
                max={3}
                value={starsEarned}
                onChange={(e) => setStarsEarned(Number(e.target.value))}
                className="w-full rounded-md border border-slate-700 bg-[#070c17] px-3 py-2 font-mono text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block font-mono text-[11px] text-slate-400" htmlFor="target-dest">
                Destruction %
              </label>
              <input
                id="target-dest"
                type="number"
                min={0}
                max={100}
                step={0.1}
                value={destructionPct}
                onChange={(e) => setDestructionPct(Number(e.target.value))}
                className="w-full rounded-md border border-slate-700 bg-[#070c17] px-3 py-2 font-mono text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
              />
            </div>
          </div>

          <label className="flex items-center gap-2 text-xs text-slate-300">
            <input
              type="checkbox"
              checked={isAvailable}
              onChange={(e) => setIsAvailable(e.target.checked)}
              className="rounded border-slate-600 bg-slate-900 text-sky-500"
            />
            Target Available for Assignment
          </label>

          <div>
            <label className="mb-1 block font-mono text-[11px] text-slate-400" htmlFor="target-notes">
              Verified Scout Notes
            </label>
            <textarea
              id="target-notes"
              rows={2}
              value={baseNotes}
              onChange={(e) => setBaseNotes(e.target.value)}
              placeholder="e.g. Double poison towers, single infernos"
              className="w-full rounded-md border border-slate-700 bg-[#070c17] px-3 py-2 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
            />
          </div>

          {validationError && (
            <p role="alert" className="text-xs text-rose-400">
              {validationError}
            </p>
          )}

          <button
            type="submit"
            disabled={isMutating}
            className="inline-flex w-full items-center justify-center gap-2 rounded-xl border-2 border-[#fda4af]/60 bg-gradient-to-b from-[#dc3d4b] via-[#b82534] to-[#871722] py-2 font-mono text-xs font-bold text-rose-50 shadow-[0_3px_0_#520b12] transition hover:brightness-110 active:translate-y-0.5 disabled:opacity-50"
          >
            <Crosshair className="h-3.5 w-3.5" />
            Add Enemy Target
          </button>
        </form>
      </section>

      {/* Targets Table */}
      <section className="game-panel-stone rounded-2xl p-5 xl:col-span-2">
        <div className="flex items-center justify-between border-b border-slate-500/25 pb-3">
          <div>
            <h2 className="font-game-display text-sm font-bold text-amber-100 uppercase">
              Enemy Base Roster ({targets.length})
            </h2>
            <p className="font-mono text-[11px] text-slate-400">
              Available slots:{' '}
              {targets
                .filter((t) => t.is_available)
                .reduce((sum, t) => sum + t.attack_capacity, 0)}
            </p>
          </div>
        </div>

        {targets.length === 0 ? (
          <div className="py-10 text-center text-xs text-slate-400">
            No enemy targets persisted for this war yet. Add bases on the left or load the synthetic fixture.
          </div>
        ) : (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 font-mono text-[11px] text-slate-400 uppercase">
                  <th className="py-2 pr-3">#</th>
                  <th className="py-2 pr-3">Target</th>
                  <th className="py-2 pr-3">TH</th>
                  <th className="py-2 pr-3">Availability</th>
                  <th className="py-2 pr-3">Capacity</th>
                  <th className="py-2 pr-3">Stars / %</th>
                  <th className="py-2 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {targets.map((target) => (
                  <tr key={target.id} className="hover:bg-slate-900/40">
                    <td className="py-3 pr-3 font-mono font-semibold text-slate-300">
                      #{target.map_position}
                    </td>
                    <td className="py-3 pr-3">
                      <div className="font-medium text-slate-100">{target.name}</div>
                      {target.base_notes && (
                        <div className="max-w-xs truncate text-[11px] text-slate-500">
                          {target.base_notes}
                        </div>
                      )}
                    </td>
                    <td className="py-3 pr-3 font-mono text-sky-300">TH{target.town_hall}</td>
                    <td className="py-3 pr-3">
                      <button
                        type="button"
                        disabled={isMutating}
                        onClick={() =>
                          void editTarget(target.id, { is_available: !target.is_available })
                        }
                        className="cursor-pointer"
                      >
                        <StatusBadge tone={target.is_available ? 'green' : 'slate'}>
                          {target.is_available ? 'AVAILABLE' : 'CLOSED'}
                        </StatusBadge>
                      </button>
                    </td>
                    <td className="py-3 pr-3">
                      <div className="inline-flex items-center gap-1.5 rounded border border-slate-700 bg-[#070c17] px-2 py-1 font-mono">
                        <button
                          type="button"
                          aria-label={`Decrease capacity for ${target.name}`}
                          disabled={isMutating || target.attack_capacity <= 0}
                          onClick={() =>
                            void editTarget(target.id, {
                              attack_capacity: Math.max(0, target.attack_capacity - 1),
                            })
                          }
                          className="rounded p-0.5 text-slate-400 hover:bg-slate-800 disabled:opacity-30"
                        >
                          <Minus className="h-3 w-3" />
                        </button>
                        <span className="w-4 text-center text-slate-100">
                          {target.attack_capacity}
                        </span>
                        <button
                          type="button"
                          aria-label={`Increase capacity for ${target.name}`}
                          disabled={isMutating || target.attack_capacity >= 10}
                          onClick={() =>
                            void editTarget(target.id, {
                              attack_capacity: Math.min(10, target.attack_capacity + 1),
                            })
                          }
                          className="rounded p-0.5 text-slate-400 hover:bg-slate-800 disabled:opacity-30"
                        >
                          <Plus className="h-3 w-3" />
                        </button>
                      </div>
                    </td>
                    <td className="py-3 pr-3 font-mono text-slate-300">
                      {target.stars_earned}★ / {target.destruction_pct}%
                    </td>
                    <td className="py-3 text-right">
                      <button
                        type="button"
                        aria-label={`Delete ${target.name}`}
                        disabled={isMutating}
                        onClick={() => void removeTarget(target.id)}
                        className="rounded p-1.5 text-slate-400 transition hover:bg-rose-500/20 hover:text-rose-300 disabled:opacity-40"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
