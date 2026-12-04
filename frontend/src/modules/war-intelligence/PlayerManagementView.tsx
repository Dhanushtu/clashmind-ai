import { Minus, Plus, Trash2, UserPlus } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { useWarRoom } from '../../app/WarRoomContext';
import { StatusBadge } from '../../components/ui/StatusBadge';

export function PlayerManagementView() {
  const { players, intelligenceReport, isMutating, addPlayer, editPlayer, removePlayer } =
    useWarRoom();

  const [name, setName] = useState('');
  const [playerTag, setPlayerTag] = useState('');
  const [townHall, setTownHall] = useState(16);
  const [remainingAttacks, setRemainingAttacks] = useState(2);
  const [notes, setNotes] = useState('');
  const [validationError, setValidationError] = useState<string | null>(null);

  const readinessById = new Map(
    (intelligenceReport?.player_summaries ?? []).map((summary) => [summary.player_id, summary])
  );

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setValidationError(null);
    if (!name.trim()) {
      setValidationError('Player name is required.');
      return;
    }
    if (townHall < 1 || townHall > 19) {
      setValidationError('Town Hall must be between 1 and 19.');
      return;
    }
    if (remainingAttacks < 0 || remainingAttacks > 2) {
      setValidationError('Remaining attacks must be between 0 and 2.');
      return;
    }

    try {
      await addPlayer({
        name: name.trim(),
        player_tag: playerTag.trim() || null,
        town_hall: townHall,
        remaining_attacks: remainingAttacks,
        notes: notes.trim() || null,
      });
      setName('');
      setPlayerTag('');
      setNotes('');
    } catch (err) {
      setValidationError(err instanceof Error ? err.message : 'Failed to create player.');
    }
  }

  return (
    <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
      {/* Add Player Form */}
      <section className="game-panel-forest rounded-2xl p-5">
        <div className="flex items-center gap-2 border-b border-amber-500/25 pb-3">
          <UserPlus className="h-4 w-4 text-amber-300" />
          <h2 className="font-game-display text-sm font-bold text-amber-100 uppercase">
            Add Allied Player
          </h2>
        </div>

        <form onSubmit={(e) => void handleSubmit(e)} className="mt-4 space-y-3.5" noValidate>
          <div>
            <label className="mb-1 block font-mono text-[11px] text-slate-400" htmlFor="player-name">
              Player Name *
            </label>
            <input
              id="player-name"
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. ValkyrieLead"
              className="w-full rounded-md border border-slate-700 bg-[#070c17] px-3 py-2 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="mb-1 block font-mono text-[11px] text-slate-400" htmlFor="player-tag">
              Player Tag (Optional)
            </label>
            <input
              id="player-tag"
              type="text"
              value={playerTag}
              onChange={(e) => setPlayerTag(e.target.value)}
              placeholder="#2PP98VQ"
              className="w-full rounded-md border border-slate-700 bg-[#070c17] px-3 py-2 font-mono text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block font-mono text-[11px] text-slate-400" htmlFor="player-th">
                Town Hall (1-19)
              </label>
              <input
                id="player-th"
                type="number"
                min={1}
                max={19}
                value={townHall}
                onChange={(e) => setTownHall(Number(e.target.value))}
                className="w-full rounded-md border border-slate-700 bg-[#070c17] px-3 py-2 font-mono text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block font-mono text-[11px] text-slate-400" htmlFor="player-attacks">
                Remaining Attacks (0-2)
              </label>
              <input
                id="player-attacks"
                type="number"
                min={0}
                max={2}
                value={remainingAttacks}
                onChange={(e) => setRemainingAttacks(Number(e.target.value))}
                className="w-full rounded-md border border-slate-700 bg-[#070c17] px-3 py-2 font-mono text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block font-mono text-[11px] text-slate-400" htmlFor="player-notes">
              Army / Hero Notes (Verified Only)
            </label>
            <textarea
              id="player-notes"
              rows={3}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="e.g. Maxed Root Riders, Warden Fireball L24"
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
            className="inline-flex w-full items-center justify-center gap-2 rounded-xl border-2 border-[#ffd97d]/80 bg-gradient-to-b from-[#f6c453] via-[#dca027] to-[#b1750f] py-2 font-mono text-xs font-bold text-[#221504] shadow-[0_3px_0_#764b06] transition hover:brightness-110 active:translate-y-0.5 disabled:opacity-50"
          >
            <UserPlus className="h-3.5 w-3.5" />
            Add Player to Roster
          </button>
        </form>
      </section>

      {/* Roster Table */}
      <section className="game-panel-stone rounded-2xl p-5 xl:col-span-2">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-500/25 pb-3">
          <div>
            <h2 className="font-game-display text-sm font-bold text-amber-100 uppercase">
              Active War Roster ({players.length})
            </h2>
            <p className="font-mono text-[11px] text-slate-400">
              Total remaining attack capacity: {players.reduce((sum, p) => sum + p.remaining_attacks, 0)}
            </p>
          </div>
        </div>

        {players.length === 0 ? (
          <div className="py-10 text-center text-xs text-slate-400">
            No allied players persisted for this war yet. Add a player on the left or load the synthetic fixture.
          </div>
        ) : (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 font-mono text-[11px] text-slate-400 uppercase">
                  <th className="py-2 pr-3">Player</th>
                  <th className="py-2 pr-3">TH</th>
                  <th className="py-2 pr-3">Remaining Attacks</th>
                  <th className="py-2 pr-3">Readiness</th>
                  <th className="py-2 pr-3">Notes</th>
                  <th className="py-2 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {players.map((player) => {
                  const summary = readinessById.get(player.id);
                  const statusTone =
                    summary?.status === 'ready'
                      ? 'green'
                      : summary?.status === 'blocked_no_eligible_targets'
                        ? 'red'
                        : summary?.status === 'partial_assessments'
                          ? 'amber'
                          : 'slate';
                  return (
                    <tr key={player.id} className="hover:bg-slate-900/40">
                      <td className="py-3 pr-3">
                        <div className="font-medium text-slate-100">{player.name}</div>
                        {player.player_tag && (
                          <div className="font-mono text-[11px] text-slate-500">
                            {player.player_tag}
                          </div>
                        )}
                      </td>
                      <td className="py-3 pr-3 font-mono text-sky-300">TH{player.town_hall}</td>
                      <td className="py-3 pr-3">
                        <div className="inline-flex items-center gap-1.5 rounded border border-slate-700 bg-[#070c17] px-2 py-1 font-mono">
                          <button
                            type="button"
                            aria-label={`Decrease attacks for ${player.name}`}
                            disabled={isMutating || player.remaining_attacks <= 0}
                            onClick={() =>
                              void editPlayer(player.id, {
                                remaining_attacks: Math.max(0, player.remaining_attacks - 1),
                              })
                            }
                            className="rounded p-0.5 text-slate-400 hover:bg-slate-800 disabled:opacity-30"
                          >
                            <Minus className="h-3 w-3" />
                          </button>
                          <span className="w-4 text-center text-slate-100">
                            {player.remaining_attacks}
                          </span>
                          <button
                            type="button"
                            aria-label={`Increase attacks for ${player.name}`}
                            disabled={isMutating || player.remaining_attacks >= 2}
                            onClick={() =>
                              void editPlayer(player.id, {
                                remaining_attacks: Math.min(2, player.remaining_attacks + 1),
                              })
                            }
                            className="rounded p-0.5 text-slate-400 hover:bg-slate-800 disabled:opacity-30"
                          >
                            <Plus className="h-3 w-3" />
                          </button>
                        </div>
                      </td>
                      <td className="py-3 pr-3">
                        <StatusBadge tone={statusTone}>
                          {summary ? summary.status.replaceAll('_', ' ') : 'UNASSESSED'}
                        </StatusBadge>
                      </td>
                      <td className="max-w-xs truncate py-3 pr-3 text-slate-400">
                        {player.notes ?? '—'}
                      </td>
                      <td className="py-3 text-right">
                        <button
                          type="button"
                          aria-label={`Delete ${player.name}`}
                          disabled={isMutating}
                          onClick={() => void removePlayer(player.id)}
                          className="rounded p-1.5 text-slate-400 transition hover:bg-rose-500/20 hover:text-rose-300 disabled:opacity-40"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
