import { Plus, Save, Swords, Trash2 } from 'lucide-react';
import { useEffect, useState, type FormEvent } from 'react';
import { useWarRoom } from '../../app/WarRoomContext';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { gameDataApi } from '../../services/api';
import type { HeroItemInput, SiegeItemInput, SpellItemInput, TownHallLimitsResponse, TroopItemInput } from '../../types/warRoom';
import { useVisualLab } from './VisualLabContext';
import { VisualLabHeader } from './VisualLabHeader';

const DEFAULT_TROOPS: TroopItemInput[] = [
  { name: 'Dragon', quantity: 10, level: null },
  { name: 'Balloon', quantity: 14, level: null },
];

const DEFAULT_HEROES: HeroItemInput[] = [
  { name: 'Barbarian King', level: null, available: true, equipment: [] },
  { name: 'Archer Queen', level: null, available: true, equipment: [] },
  { name: 'Grand Warden', level: null, available: true, equipment: [] },
  { name: 'Royal Champion', level: null, available: true, equipment: [] },
];

const DEFAULT_SPELLS: SpellItemInput[] = [
  { name: 'Rage', quantity: 3, level: null },
  { name: 'Freeze', quantity: 3, level: null },
  { name: 'Poison', quantity: 1, level: null },
];

const DEFAULT_SIEGES: SiegeItemInput[] = [{ name: 'Battle Blimp', quantity: 1, level: null }];

const TROOP_HOUSING_WEIGHTS: Record<string, number> = {
  barbarian: 1,
  archer: 1,
  giant: 5,
  goblin: 1,
  'wall breaker': 2,
  balloon: 5,
  wizard: 4,
  healer: 14,
  dragon: 20,
  pekka: 25,
  'baby dragon': 10,
  miner: 6,
  'electro dragon': 30,
  yeti: 18,
  'dragon rider': 25,
  'electro titan': 32,
  'root rider': 20,
  minion: 2,
  'hog rider': 5,
  valkyrie: 8,
  golem: 30,
  witch: 12,
  'lava hound': 30,
  bowler: 6,
  'ice golem': 15,
  headhunter: 6,
  'apprentice warden': 20,
  'super barbarian': 5,
  'super archer': 12,
  'super wall breaker': 8,
  'sneaky goblin': 3,
  'super wizard': 10,
  'super balloon': 8,
  'super minion': 12,
  'super hog rider': 12,
};

const SPELL_HOUSING_WEIGHTS: Record<string, number> = {
  lightning: 1,
  healing: 2,
  heal: 2,
  rage: 2,
  jump: 2,
  freeze: 1,
  clone: 3,
  invisibility: 1,
  recall: 2,
  overgrowth: 2,
  poison: 1,
  earthquake: 1,
  haste: 1,
  skeleton: 1,
  bat: 1,
};

export function ArmyConfigurationView() {
  const { setActiveScreen } = useWarRoom();
  const { activeSessionId, sessionDetail, isLabBusy, saveArmyConfig } = useVisualLab();

  const [troopCap, setTroopCap] = useState(320);
  const [spellCap, setSpellCap] = useState(11);
  const [thLimits, setThLimits] = useState<TownHallLimitsResponse | null>(null);
  const [playerTh, setPlayerTh] = useState<string>('15');
  const [targetTh, setTargetTh] = useState<string>('');
  const [attackObjective, setAttackObjective] = useState('3_star_push');
  const [preference, setPreference] = useState('balanced');
  const [troops, setTroops] = useState<TroopItemInput[]>(DEFAULT_TROOPS);
  const [heroes, setHeroes] = useState<HeroItemInput[]>(DEFAULT_HEROES);
  const [spells, setSpells] = useState<SpellItemInput[]>(DEFAULT_SPELLS);
  const [sieges, setSieges] = useState<SiegeItemInput[]>(DEFAULT_SIEGES);
  const [ccTroops, setCcTroops] = useState<TroopItemInput[]>([]);
  const [notes, setNotes] = useState('');
  const [savedBanner, setSavedBanner] = useState(false);
  const cfgSyncKey = `${activeSessionId ?? 'none'}-${sessionDetail?.army_config?.updated_at ?? 'none'}`;
  const [prevCfgSyncKey, setPrevCfgSyncKey] = useState(cfgSyncKey);

  if (cfgSyncKey !== prevCfgSyncKey) {
    setPrevCfgSyncKey(cfgSyncKey);
    setSavedBanner(false);
    const cfg = sessionDetail?.army_config;
    if (cfg) {
      setTroopCap(cfg.troop_capacity_limit);
      setSpellCap(cfg.spell_capacity_limit);
      setPlayerTh(cfg.player_town_hall ? String(cfg.player_town_hall) : '');
      setTargetTh(cfg.target_town_hall ? String(cfg.target_town_hall) : '');
      setAttackObjective(cfg.attack_objective ?? '3_star_push');
      setPreference(cfg.strategy_preference);
      setTroops(cfg.troops.length > 0 ? cfg.troops : [{ name: 'Dragon', quantity: 10, level: null }]);
      setHeroes(cfg.heroes);
      setSpells(cfg.spells);
      setSieges(cfg.siege_machines);
      setCcTroops(cfg.clan_castle_troops ?? []);
      setNotes(cfg.notes ?? '');
    } else {
      setTroopCap(320);
      setSpellCap(11);
      setPlayerTh('15');
      setTargetTh('');
      setAttackObjective('3_star_push');
      setPreference('balanced');
      setTroops(DEFAULT_TROOPS);
      setHeroes(DEFAULT_HEROES);
      setSpells(DEFAULT_SPELLS);
      setSieges(DEFAULT_SIEGES);
      setCcTroops([]);
      setNotes('');
    }
  }

  useEffect(() => {
    const thNum = Number(playerTh);
    let cancelled = false;
    if (!Number.isFinite(thNum) || thNum < 1 || thNum > 19) {
      void Promise.resolve().then(() => {
        if (!cancelled) setThLimits(null);
      });
      return () => {
        cancelled = true;
      };
    }
    gameDataApi
      .getTownHallLimits(thNum)
      .then((res) => {
        if (!cancelled) setThLimits(res);
      })
      .catch(() => {
        if (!cancelled) setThLimits(null);
      });
    return () => {
      cancelled = true;
    };
  }, [playerTh]);

  const liveTroopHousing = troops.reduce(
    (sum, t) => sum + (TROOP_HOUSING_WEIGHTS[t.name.trim().toLowerCase()] ?? 0) * (Number(t.quantity) || 0),
    0
  );
  const liveSpellHousing = spells.reduce(
    (sum, s) => sum + (SPELL_HOUSING_WEIGHTS[s.name.trim().toLowerCase()] ?? 0) * (Number(s.quantity) || 0),
    0
  );

  async function handleSave(e: FormEvent) {
    e.preventDefault();
    setSavedBanner(false);
    try {
      await saveArmyConfig({
        troop_capacity_limit: troopCap,
        spell_capacity_limit: spellCap,
        player_town_hall: playerTh ? Number(playerTh) : null,
        target_town_hall: targetTh ? Number(targetTh) : null,
        attack_objective: attackObjective,
        troops: troops.filter((t) => t.name.trim().length > 0 && t.quantity > 0),
        heroes: heroes.filter((h) => h.name.trim().length > 0),
        spells: spells.filter((s) => s.name.trim().length > 0 && s.quantity > 0),
        siege_machines: sieges.filter((sm) => sm.name.trim().length > 0 && sm.quantity > 0),
        clan_castle_troops: ccTroops.filter((c) => c.name.trim().length > 0 && c.quantity > 0),
        strategy_preference: preference,
        notes: notes.trim() || null,
      });
      setSavedBanner(true);
    } catch {
      // VisualLabContext already records labError for ErrorBanner
      setSavedBanner(false);
    }
  }

  return (
    <div className="space-y-6">
      <VisualLabHeader subtitle="Screen 4 // Supply your ACTUAL available troops, optional verified levels, heroes, spells, and siege machines. Battle Tactician is strictly constrained to this inventory." />

      {!activeSessionId ? (
        <div className="game-panel-stone p-8 text-center text-xs text-slate-300">
          Select or create a Visual Session first.
        </div>
      ) : (
        <form onSubmit={(e) => void handleSave(e)} className="space-y-5">
          {savedBanner && sessionDetail?.army_config && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border-2 border-emerald-500/45 bg-emerald-950/50 px-4 py-2.5 text-xs text-emerald-100">
              <span>
                Army saved ({sessionDetail.army_config.computed_troop_housing}/{sessionDetail.army_config.troop_capacity_limit} troop housing ·{' '}
                {sessionDetail.army_config.computed_spell_housing}/{sessionDetail.army_config.spell_capacity_limit} spell housing).
              </span>
              <button
                type="button"
                onClick={() => setActiveScreen('battle-tactician')}
                className="font-mono underline"
              >
                Open Screen 5 — Battle Tactician →
              </button>
            </div>
          )}

          {/* Capacity & Preference Bar */}
          <div className="game-panel-forest grid gap-4 p-4 sm:grid-cols-3 lg:grid-cols-6">
            <div>
              <label htmlFor="army-player-th" className="mb-1 block text-xs text-slate-400">
                Player TH
              </label>
              <input
                id="army-player-th"
                type="number"
                min={1}
                max={19}
                placeholder="1-19"
                value={playerTh}
                onChange={(e) => setPlayerTh(e.target.value)}
                className="w-full rounded border border-slate-700 bg-[#080d1a] px-2.5 py-1.5 font-mono text-xs text-slate-100"
              />
            </div>
            <div>
              <label htmlFor="army-target-th" className="mb-1 block text-xs text-slate-400">
                Target TH (Opt)
              </label>
              <input
                id="army-target-th"
                type="number"
                min={1}
                max={19}
                placeholder="1-19"
                value={targetTh}
                onChange={(e) => setTargetTh(e.target.value)}
                className="w-full rounded border border-slate-700 bg-[#080d1a] px-2.5 py-1.5 font-mono text-xs text-slate-100"
              />
            </div>
            <div>
              <label htmlFor="army-objective" className="mb-1 block text-xs text-slate-400">
                Attack Objective
              </label>
              <select
                id="army-objective"
                value={attackObjective}
                onChange={(e) => setAttackObjective(e.target.value)}
                className="w-full rounded border border-slate-700 bg-[#080d1a] px-2.5 py-1.5 text-xs text-slate-100"
              >
                <option value="3_star_push">3-Star Full Clear</option>
                <option value="safe_2_star">Safe 2-Star Reach</option>
                <option value="th_snipe_blimp">TH Core Snipe / Blimp</option>
                <option value="anti_time_fail">Anti-Time-Fail Pace</option>
              </select>
            </div>
            <div>
              <label htmlFor="army-troop-cap" className="mb-1 block text-xs text-slate-400">
                Troop Camp Limit
              </label>
              <input
                id="army-troop-cap"
                type="number"
                min={20}
                max={400}
                value={troopCap}
                onChange={(e) => setTroopCap(Number(e.target.value))}
                className="w-full rounded border border-slate-700 bg-[#080d1a] px-2.5 py-1.5 font-mono text-xs text-slate-100"
              />
            </div>
            <div>
              <label htmlFor="army-spell-cap" className="mb-1 block text-xs text-slate-400">
                Spell Storage Limit
              </label>
              <input
                id="army-spell-cap"
                type="number"
                min={0}
                max={20}
                value={spellCap}
                onChange={(e) => setSpellCap(Number(e.target.value))}
                className="w-full rounded border border-slate-700 bg-[#080d1a] px-2.5 py-1.5 font-mono text-xs text-slate-100"
              />
            </div>
            <div>
              <label htmlFor="army-preference" className="mb-1 block text-xs text-slate-400">
                Strategy Preference
              </label>
              <select
                id="army-preference"
                value={preference}
                onChange={(e) => setPreference(e.target.value)}
                className="w-full rounded border border-slate-700 bg-[#080d1a] px-2.5 py-1.5 text-xs text-slate-100"
              >
                <option value="balanced">Balanced (Auto-derive)</option>
                <option value="air">Air Attack</option>
                <option value="ground">Ground Attack</option>
                <option value="hybrid">Hybrid</option>
                <option value="queen_charge">Queen Charge</option>
                <option value="smash">Smash</option>
              </select>
            </div>
            <div className="flex items-end">
              <button
                type="submit"
                disabled={isLabBusy}
                className="inline-flex w-full items-center justify-center gap-2 rounded-lg border-2 border-amber-300/80 border-b-4 border-b-amber-800 bg-gradient-to-b from-amber-300 via-amber-400 to-amber-600 px-4 py-2 font-game-display text-xs font-bold tracking-wider text-amber-950 uppercase shadow hover:brightness-105 disabled:opacity-50"
              >
                <Save className="h-3.5 w-3.5" />
                Save Army Configuration
              </button>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge tone={liveTroopHousing > troopCap ? 'red' : 'blue'}>
              Live Troop Draft: {liveTroopHousing}/{troopCap}
            </StatusBadge>
            <StatusBadge tone={liveSpellHousing > spellCap ? 'red' : 'blue'}>
              Live Spell Draft: {liveSpellHousing}/{spellCap}
            </StatusBadge>
            {sessionDetail?.army_config && (
              <>
                <StatusBadge
                  tone={
                    sessionDetail.army_config.computed_troop_housing > sessionDetail.army_config.troop_capacity_limit
                      ? 'red'
                      : 'green'
                  }
                >
                  Saved Troop Space: {sessionDetail.army_config.computed_troop_housing}/
                  {sessionDetail.army_config.troop_capacity_limit}
                </StatusBadge>
                <StatusBadge
                  tone={
                    sessionDetail.army_config.computed_spell_housing > sessionDetail.army_config.spell_capacity_limit
                      ? 'red'
                      : 'green'
                  }
                >
                  Saved Spell Space: {sessionDetail.army_config.computed_spell_housing}/
                  {sessionDetail.army_config.spell_capacity_limit}
                </StatusBadge>
              </>
            )}
          </div>

          {sessionDetail?.army_config && sessionDetail.army_config.unknown_unit_warnings.length > 0 && (
            <div className="rounded border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
              {sessionDetail.army_config.unknown_unit_warnings.join(' · ')}
            </div>
          )}

          {thLimits && (
            <div className="rounded border border-sky-500/35 bg-sky-950/35 px-3 py-2 text-xs text-sky-100">
              MIT GameData ({thLimits.source_version}) TH{thLimits.town_hall}:{' '}
              {thLimits.supported_in_snapshot
                ? `Max Army Camp ${thLimits.max_army_camp_housing ?? '?'} · Max Spell Cap ${thLimits.max_spell_capacity ?? '?'} · Max Siege ${thLimits.max_siege_machines ?? '?'}`
                : thLimits.note}
            </div>
          )}

          {/* Troops & Spells */}
          <div className="grid gap-6 lg:grid-cols-2">
            {/* Troops */}
            <div className="space-y-3 rounded-lg border border-slate-800 bg-[#0b1222]/90 p-4">
              <div className="flex items-center justify-between">
                <h3 className="flex items-center gap-2 text-xs font-semibold text-slate-100">
                  <Swords className="h-4 w-4 text-sky-400" />
                  Available Troops (Leave level blank if unverified)
                </h3>
                <button
                  type="button"
                  onClick={() => setTroops((p) => [...p, { name: 'Root Rider', quantity: 4, level: null }])}
                  className="inline-flex items-center gap-1 rounded border border-slate-700 px-2 py-1 text-[11px] text-slate-200 hover:border-sky-500"
                >
                  <Plus className="h-3 w-3" /> Add Troop
                </button>
              </div>
              {troops.map((t, idx) => (
                <div key={idx} className="grid grid-cols-12 gap-2">
                  <input
                    type="text"
                    placeholder="Troop name"
                    value={t.name}
                    onChange={(e) =>
                      setTroops((prev) =>
                        prev.map((row, i) => (i === idx ? { ...row, name: e.target.value } : row))
                      )
                    }
                    className="col-span-5 rounded border border-slate-700 bg-[#080d1a] px-2 py-1.5 text-xs text-slate-100"
                  />
                  <input
                    type="number"
                    min={1}
                    placeholder="Qty"
                    value={t.quantity}
                    onChange={(e) =>
                      setTroops((prev) =>
                        prev.map((row, i) => (i === idx ? { ...row, quantity: Number(e.target.value) } : row))
                      )
                    }
                    className="col-span-3 rounded border border-slate-700 bg-[#080d1a] px-2 py-1.5 font-mono text-xs text-slate-100"
                  />
                  <input
                    type="number"
                    min={1}
                    max={20}
                    placeholder="Lvl (opt)"
                    value={t.level ?? ''}
                    onChange={(e) =>
                      setTroops((prev) =>
                        prev.map((row, i) =>
                          i === idx ? { ...row, level: e.target.value ? Number(e.target.value) : null } : row
                        )
                      )
                    }
                    className="col-span-3 rounded border border-slate-700 bg-[#080d1a] px-2 py-1.5 font-mono text-xs text-slate-100"
                  />
                  <button
                    type="button"
                    aria-label="Remove troop"
                    onClick={() => setTroops((prev) => prev.filter((_, i) => i !== idx))}
                    className="col-span-1 flex items-center justify-center rounded border border-slate-800 text-rose-400 hover:bg-rose-500/10"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>

            {/* Spells */}
            <div className="space-y-3 rounded-lg border border-slate-800 bg-[#0b1222]/90 p-4">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-semibold text-slate-100">Spell Inventory</h3>
                <button
                  type="button"
                  onClick={() => setSpells((p) => [...p, { name: 'Freeze', quantity: 1, level: null }])}
                  className="inline-flex items-center gap-1 rounded border border-slate-700 px-2 py-1 text-[11px] text-slate-200 hover:border-sky-500"
                >
                  <Plus className="h-3 w-3" /> Add Spell
                </button>
              </div>
              {spells.map((sp, idx) => (
                <div key={idx} className="grid grid-cols-12 gap-2">
                  <input
                    type="text"
                    placeholder="Spell name"
                    value={sp.name}
                    onChange={(e) =>
                      setSpells((prev) =>
                        prev.map((row, i) => (i === idx ? { ...row, name: e.target.value } : row))
                      )
                    }
                    className="col-span-5 rounded border border-slate-700 bg-[#080d1a] px-2 py-1.5 text-xs text-slate-100"
                  />
                  <input
                    type="number"
                    min={1}
                    max={15}
                    value={sp.quantity}
                    onChange={(e) =>
                      setSpells((prev) =>
                        prev.map((row, i) => (i === idx ? { ...row, quantity: Number(e.target.value) } : row))
                      )
                    }
                    className="col-span-3 rounded border border-slate-700 bg-[#080d1a] px-2 py-1.5 font-mono text-xs text-slate-100"
                  />
                  <input
                    type="number"
                    min={1}
                    max={20}
                    placeholder="Lvl (opt)"
                    value={sp.level ?? ''}
                    onChange={(e) =>
                      setSpells((prev) =>
                        prev.map((row, i) =>
                          i === idx ? { ...row, level: e.target.value ? Number(e.target.value) : null } : row
                        )
                      )
                    }
                    className="col-span-3 rounded border border-slate-700 bg-[#080d1a] px-2 py-1.5 font-mono text-xs text-slate-100"
                  />
                  <button
                    type="button"
                    aria-label="Remove spell"
                    onClick={() => setSpells((prev) => prev.filter((_, i) => i !== idx))}
                    className="col-span-1 flex items-center justify-center rounded border border-slate-800 text-rose-400 hover:bg-rose-500/10"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>

            {/* Heroes */}
            <div className="space-y-3 rounded-lg border border-slate-800 bg-[#0b1222]/90 p-4">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-semibold text-slate-100">Available Heroes &amp; Equipment</h3>
                <button
                  type="button"
                  onClick={() =>
                    setHeroes((p) => [
                      ...p,
                      { name: 'Minion Prince', level: null, available: true, equipment: [] },
                    ])
                  }
                  className="inline-flex items-center gap-1 rounded border border-slate-700 px-2 py-1 text-[11px] text-slate-200"
                >
                  <Plus className="h-3 w-3" /> Add Hero
                </button>
              </div>
              {heroes.map((h, idx) => (
                <div key={idx} className="space-y-1.5 rounded border border-slate-800/80 bg-[#080d1a]/60 p-2">
                  <div className="grid grid-cols-12 gap-2 items-center">
                    <label className="col-span-2 flex items-center gap-1 font-mono text-[10px] text-emerald-200">
                      <input
                        type="checkbox"
                        checked={h.available !== false}
                        onChange={(e) =>
                          setHeroes((prev) =>
                            prev.map((row, i) => (i === idx ? { ...row, available: e.target.checked } : row))
                          )
                        }
                      />
                      Ready
                    </label>
                    <input
                      type="text"
                      value={h.name}
                      onChange={(e) =>
                        setHeroes((prev) =>
                          prev.map((row, i) => (i === idx ? { ...row, name: e.target.value } : row))
                        )
                      }
                      className="col-span-5 rounded border border-slate-700 bg-[#080d1a] px-2 py-1.5 text-xs text-slate-100"
                    />
                    <input
                      type="number"
                      min={1}
                      max={120}
                      placeholder="Level (opt)"
                      value={h.level ?? ''}
                      onChange={(e) =>
                        setHeroes((prev) =>
                          prev.map((row, i) =>
                            i === idx ? { ...row, level: e.target.value ? Number(e.target.value) : null } : row
                          )
                        )
                      }
                      className="col-span-4 rounded border border-slate-700 bg-[#080d1a] px-2 py-1.5 font-mono text-xs text-slate-100"
                    />
                    <button
                      type="button"
                      aria-label="Remove hero"
                      onClick={() => setHeroes((prev) => prev.filter((_, i) => i !== idx))}
                      className="col-span-1 flex items-center justify-center rounded border border-slate-800 text-rose-400 hover:bg-rose-500/10"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                  <input
                    type="text"
                    placeholder="Equipment (comma separated, e.g. Eternal Tome, Rage Gem)"
                    value={(h.equipment ?? []).join(', ')}
                    onChange={(e) =>
                      setHeroes((prev) =>
                        prev.map((row, i) =>
                          i === idx
                            ? {
                                ...row,
                                equipment: e.target.value
                                  .split(',')
                                  .map((item) => item.trim())
                                  .filter(Boolean),
                              }
                            : row
                        )
                      )
                    }
                    className="w-full rounded border border-slate-800 bg-[#050811] px-2 py-1 font-mono text-[10px] text-slate-300"
                  />
                </div>
              ))}
            </div>

            {/* Siege Machines, Clan Castle Reinforcements & Notes */}
            <div className="game-panel-stone space-y-3 p-4">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-semibold text-slate-100">Siege Machines, CC &amp; Notes</h3>
                <div className="flex gap-1.5">
                  <button
                    type="button"
                    onClick={() => setSieges((p) => [...p, { name: 'Log Launcher', quantity: 1, level: null }])}
                    className="inline-flex items-center gap-1 rounded border border-slate-700 px-2 py-1 text-[11px] text-slate-200"
                  >
                    <Plus className="h-3 w-3" /> Add Siege
                  </button>
                  <button
                    type="button"
                    onClick={() => setCcTroops((p) => [...p, { name: 'Yeti', quantity: 2, level: null }])}
                    className="inline-flex items-center gap-1 rounded border border-slate-700 px-2 py-1 text-[11px] text-slate-200"
                  >
                    <Plus className="h-3 w-3" /> Add CC Troop
                  </button>
                </div>
              </div>
              {sieges.map((sm, idx) => (
                <div key={idx} className="grid grid-cols-12 gap-2">
                  <input
                    type="text"
                    placeholder="Siege machine"
                    value={sm.name}
                    onChange={(e) =>
                      setSieges((prev) =>
                        prev.map((row, i) => (i === idx ? { ...row, name: e.target.value } : row))
                      )
                    }
                    className="col-span-5 rounded border border-slate-700 bg-[#080d1a] px-2 py-1.5 text-xs text-slate-100"
                  />
                  <input
                    type="number"
                    min={1}
                    max={3}
                    placeholder="Qty"
                    aria-label="Siege quantity"
                    value={sm.quantity}
                    onChange={(e) =>
                      setSieges((prev) =>
                        prev.map((row, i) => (i === idx ? { ...row, quantity: Number(e.target.value) } : row))
                      )
                    }
                    className="col-span-3 rounded border border-slate-700 bg-[#080d1a] px-2 py-1.5 font-mono text-xs text-slate-100"
                  />
                  <input
                    type="number"
                    min={1}
                    max={10}
                    placeholder="Level (opt)"
                    value={sm.level ?? ''}
                    onChange={(e) =>
                      setSieges((prev) =>
                        prev.map((row, i) =>
                          i === idx ? { ...row, level: e.target.value ? Number(e.target.value) : null } : row
                        )
                      )
                    }
                    className="col-span-3 rounded border border-slate-700 bg-[#080d1a] px-2 py-1.5 font-mono text-xs text-slate-100"
                  />
                  <button
                    type="button"
                    aria-label="Remove siege"
                    onClick={() => setSieges((prev) => prev.filter((_, i) => i !== idx))}
                    className="col-span-1 flex items-center justify-center rounded border border-slate-800 text-rose-400 hover:bg-rose-500/10"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
              {ccTroops.length > 0 && (
                <div className="space-y-2 border-t border-slate-800 pt-2">
                  <div className="font-mono text-[10px] text-slate-400 uppercase">
                    Offensive Clan Castle Reinforcements
                  </div>
                  {ccTroops.map((cc, idx) => (
                    <div key={idx} className="grid grid-cols-12 gap-2">
                      <input
                        type="text"
                        placeholder="CC troop"
                        value={cc.name}
                        onChange={(e) =>
                          setCcTroops((prev) =>
                            prev.map((row, i) => (i === idx ? { ...row, name: e.target.value } : row))
                          )
                        }
                        className="col-span-5 rounded border border-slate-700 bg-[#080d1a] px-2 py-1.5 text-xs text-slate-100"
                      />
                      <input
                        type="number"
                        min={1}
                        max={60}
                        value={cc.quantity}
                        onChange={(e) =>
                          setCcTroops((prev) =>
                            prev.map((row, i) => (i === idx ? { ...row, quantity: Number(e.target.value) } : row))
                          )
                        }
                        className="col-span-3 rounded border border-slate-700 bg-[#080d1a] px-2 py-1.5 font-mono text-xs text-slate-100"
                      />
                      <input
                        type="number"
                        min={1}
                        max={20}
                        placeholder="Lvl (opt)"
                        value={cc.level ?? ''}
                        onChange={(e) =>
                          setCcTroops((prev) =>
                            prev.map((row, i) =>
                              i === idx ? { ...row, level: e.target.value ? Number(e.target.value) : null } : row
                            )
                          )
                        }
                        className="col-span-3 rounded border border-slate-700 bg-[#080d1a] px-2 py-1.5 font-mono text-xs text-slate-100"
                      />
                      <button
                        type="button"
                        aria-label="Remove CC troop"
                        onClick={() => setCcTroops((prev) => prev.filter((_, i) => i !== idx))}
                        className="col-span-1 flex items-center justify-center rounded border border-slate-800 text-rose-400 hover:bg-rose-500/10"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
              <textarea
                rows={2}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Optional equipment notes (e.g. Eternal Tome, Giant Arrow)..."
                className="w-full rounded border border-slate-700 bg-[#080d1a] px-2.5 py-1.5 text-xs text-slate-200"
              />
            </div>
          </div>
        </form>
      )}
    </div>
  );
}
