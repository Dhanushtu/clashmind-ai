import { AlertTriangle, CheckCircle2, Hammer, Plus, Shield, Trash2 } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { useWarRoom } from '../../app/WarRoomContext';
import { GameButton, GoldButton } from '../../components/game/GameButton';
import { GamePanel, ParchmentPanel, StonePanel } from '../../components/game/GamePanels';
import { GameNotification } from '../../components/game/GameWidgets';
import { StatusBadge } from '../../components/ui/StatusBadge';
import type {
  BuilderAssignmentInput,
  ProgressionGoal,
  UpgradeCategory,
  VillageProfile,
} from '../../types/warRoom';
import { useModule3 } from './Module3Context';

const PROGRESSION_GOALS: Array<{ value: ProgressionGoal; label: string }> = [
  { value: 'balanced', label: 'Balanced Progression' },
  { value: 'war_ready', label: 'War Ready Offense' },
  { value: 'strategic_rush', label: 'Strategic Rush (Offense + Storage)' },
  { value: 'hero_max', label: 'Hero Max Focus' },
  { value: 'th_push', label: 'Trophy / TH Push' },
];

function parseKvText(text: string): Record<string, number> {
  const result: Record<string, number> = {};
  for (const rawLine of text.split('\n')) {
    const line = rawLine.trim();
    if (!line || !line.includes(':')) continue;
    const [k, v] = line.split(':', 2);
    const key = k.trim();
    const num = Number(v.trim());
    if (key && Number.isFinite(num) && num >= 0) {
      result[key] = Math.floor(num);
    }
  }
  return result;
}

function formatKvText(record: Record<string, number> | undefined): string {
  if (!record) return '';
  return Object.entries(record)
    .map(([k, v]) => `${k}: ${v}`)
    .join('\n');
}

function parseOptionalInt(val: string): number | null {
  const trimmed = val.trim();
  if (!trimmed) return null;
  const n = Number(trimmed);
  return Number.isFinite(n) && n >= 0 ? Math.floor(n) : null;
}

export function VillageSetupPanel({ profile }: { profile: VillageProfile | null }) {
  const { activeWar, wars, players } = useWarRoom();
  const { createProfile, updateProfile, deleteProfile, isMutating } = useModule3();

  const [playerName, setPlayerName] = useState('');
  const [profileLabel, setProfileLabel] = useState('');
  const [linkedWarId, setLinkedWarId] = useState<string>('');
  const [linkedPlayerId, setLinkedPlayerId] = useState<string>('');
  const [townHall, setTownHall] = useState(13);
  const [buildersTotal, setBuildersTotal] = useState(5);
  const [labLevel, setLabLevel] = useState('');
  const [researchName, setResearchName] = useState('');
  const [researchHours, setResearchHours] = useState('');
  const [gold, setGold] = useState('');
  const [elixir, setElixir] = useState('');
  const [darkElixir, setDarkElixir] = useState('');
  const [gems, setGems] = useState('');
  const [preferredArmy, setPreferredArmy] = useState('');
  const [progressionGoal, setProgressionGoal] = useState<ProgressionGoal>('balanced');
  const [heroText, setHeroText] = useState('');
  const [troopText, setTroopText] = useState('');
  const [spellText, setSpellText] = useState('');
  const [siegeText, setSiegeText] = useState('');
  const [buildingText, setBuildingText] = useState('');
  const [magicItemsText, setMagicItemsText] = useState('');
  const [builderSlots, setBuilderSlots] = useState<BuilderAssignmentInput[]>([]);
  const [newSlotNum, setNewSlotNum] = useState(1);
  const [newSlotTask, setNewSlotTask] = useState('');
  const [newSlotCat, setNewSlotCat] = useState<UpgradeCategory>('defense');
  const [newSlotHours, setNewSlotHours] = useState('');
  const [statusNotice, setStatusNotice] = useState<string | null>(null);
  const [localError, setLocalError] = useState<string | null>(null);
  const [mode, setMode] = useState<'edit' | 'create'>(profile ? 'edit' : 'create');
  const setupSyncKey = `${profile?.id ?? 'none'}-${profile?.updated_at ?? 'none'}-${activeWar?.id ?? 'none'}`;
  const [prevSetupSyncKey, setPrevSetupSyncKey] = useState(setupSyncKey);

  if (setupSyncKey !== prevSetupSyncKey) {
    setPrevSetupSyncKey(setupSyncKey);
    if (!profile) {
      setMode('create');
      setLinkedWarId(activeWar ? String(activeWar.id) : '');
    } else {
      setMode('edit');
      setPlayerName(profile.player_name);
      setProfileLabel(profile.profile_label ?? '');
      setLinkedWarId(profile.war_id ? String(profile.war_id) : '');
      setLinkedPlayerId(profile.player_id ? String(profile.player_id) : '');
      setTownHall(profile.town_hall);
      setBuildersTotal(profile.builders_total);
      setLabLevel(profile.lab_level !== null ? String(profile.lab_level) : '');
      setResearchName(profile.current_research?.name ?? '');
      setResearchHours(
        profile.current_research?.remaining_hours !== null &&
          profile.current_research?.remaining_hours !== undefined
          ? String(profile.current_research.remaining_hours)
          : ''
      );
      setGold(profile.gold !== null ? String(profile.gold) : '');
      setElixir(profile.elixir !== null ? String(profile.elixir) : '');
      setDarkElixir(profile.dark_elixir !== null ? String(profile.dark_elixir) : '');
      setGems(profile.gems !== null ? String(profile.gems) : '');
      setPreferredArmy(profile.preferred_army ?? '');
      setProgressionGoal(profile.progression_goal);
      setHeroText(formatKvText(profile.hero_levels));
      setTroopText(formatKvText(profile.troop_levels));
      setSpellText(formatKvText(profile.spell_levels));
      setSiegeText(formatKvText(profile.siege_levels));
      setBuildingText(formatKvText(profile.building_levels));
      setMagicItemsText(formatKvText(profile.magic_items));
      setBuilderSlots(profile.builder_assignments ?? []);
    }
  }

  function startNewProfileDraft() {
    setMode('create');
    setPlayerName('');
    setProfileLabel('');
    setLinkedWarId(activeWar ? String(activeWar.id) : '');
    setLinkedPlayerId('');
    setTownHall(13);
    setBuildersTotal(5);
    setLabLevel('');
    setResearchName('');
    setResearchHours('');
    setGold('');
    setElixir('');
    setDarkElixir('');
    setGems('');
    setPreferredArmy('');
    setProgressionGoal('balanced');
    setHeroText('');
    setTroopText('');
    setSpellText('');
    setSiegeText('');
    setBuildingText('');
    setMagicItemsText('');
    setBuilderSlots([]);
    setStatusNotice(null);
    setLocalError(null);
  }

  function addBuilderAssignmentRow() {
    if (!newSlotTask.trim()) return;
    const remNum = newSlotHours.trim() ? Number(newSlotHours) : null;
    const filtered = builderSlots.filter((b) => b.builder_slot !== newSlotNum);
    setBuilderSlots([
      ...filtered,
      {
        builder_slot: newSlotNum,
        task_name: newSlotTask.trim(),
        category: newSlotCat,
        remaining_hours: remNum !== null && Number.isFinite(remNum) ? remNum : null,
        is_timer_known: remNum !== null && Number.isFinite(remNum),
      },
    ]);
    setNewSlotTask('');
    setNewSlotHours('');
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setLocalError(null);
    setStatusNotice(null);
    if (!playerName.trim()) {
      setLocalError('Player name / profile handle is required.');
      return;
    }

    const resHr = researchHours.trim() ? Number(researchHours) : null;
    const commonPayload = {
      player_name: playerName.trim(),
      profile_label: profileLabel.trim() || null,
      war_id: linkedWarId ? Number(linkedWarId) : null,
      player_id: linkedPlayerId ? Number(linkedPlayerId) : null,
      town_hall: townHall,
      builders_total: buildersTotal,
      builder_assignments: builderSlots,
      lab_level: parseOptionalInt(labLevel),
      current_research: researchName.trim()
        ? {
            name: researchName.trim(),
            category: 'troop' as const,
            remaining_hours: resHr !== null && Number.isFinite(resHr) ? resHr : null,
            is_timer_known: resHr !== null && Number.isFinite(resHr),
          }
        : null,
      gold: parseOptionalInt(gold),
      elixir: parseOptionalInt(elixir),
      dark_elixir: parseOptionalInt(darkElixir),
      gems: parseOptionalInt(gems),
      hero_levels: parseKvText(heroText),
      troop_levels: parseKvText(troopText),
      spell_levels: parseKvText(spellText),
      siege_levels: parseKvText(siegeText),
      building_levels: parseKvText(buildingText),
      magic_items: parseKvText(magicItemsText),
      preferred_army: preferredArmy.trim() || null,
      progression_goal: progressionGoal,
    };

    try {
      if (mode === 'edit' && profile) {
        await updateProfile(profile.id, {
          ...commonPayload,
          clear_current_research: !researchName.trim(),
        });
        setStatusNotice(`Saved changes to ${commonPayload.player_name} (SQLite persisted).`);
      } else {
        await createProfile(commonPayload);
        setStatusNotice(`Created Village Profile "${commonPayload.player_name}" in SQLite.`);
        setMode('edit');
      }
    } catch (err) {
      setLocalError(err instanceof Error ? err.message : 'Unable to save village profile.');
    }
  }

  return (
    <div className="space-y-5">
      <GameNotification
        tone="info"
        title="Manual User-Verified Village Inventory (No CoC Live Sync Claim)"
        message="Enter only your actual Town Hall, Builders, Resources, Lab, Hero/Troop levels, and owned Magic Items. Unentered fields stay blank and are never fabricated by AI agents."
      />

      {profile && profile.completeness.missing_fields.length > 0 && (
        <GameNotification
          tone="warning"
          title={`Village Setup Incomplete (${profile.completeness.completeness_pct}% Complete)`}
          message={`Missing inputs: ${profile.completeness.missing_fields.join(', ')}. Economy plans remain PROVISIONAL until provided.`}
        />
      )}

      <GamePanel
        title={mode === 'edit' && profile ? `Edit Village Profile: ${profile.player_name}` : 'Create Village Profile'}
        subtitle="Persisted in SQLite and shared with Economy Agent, Memory Agent, and Chief Reviewer."
        badge={
          profile ? (
            <StatusBadge tone={profile.completeness.is_complete_for_planning ? 'green' : 'amber'}>
              {profile.completeness.completeness_pct}% Ready
            </StatusBadge>
          ) : (
            <StatusBadge tone="blue">NEW VILLAGE</StatusBadge>
          )
        }
        headerRight={
          <div className="flex flex-wrap gap-2">
            {profile && (
              <GameButton size="xs" tone="royal" icon={<Plus className="h-3.5 w-3.5" />} onClick={startNewProfileDraft}>
                New Village Profile
              </GameButton>
            )}
            {profile && mode === 'edit' && (
              <GameButton
                size="xs"
                tone="crimson"
                icon={<Trash2 className="h-3.5 w-3.5" />}
                loading={isMutating}
                onClick={() => void deleteProfile(profile.id)}
              >
                Delete Profile
              </GameButton>
            )}
          </div>
        }
      >
        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-5">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label className="mb-1 block font-mono text-[11px] text-amber-200" htmlFor="m3-player-name">
                Player Name *
              </label>
              <input
                id="m3-player-name"
                type="text"
                required
                value={playerName}
                onChange={(e) => setPlayerName(e.target.value)}
                placeholder="e.g. ChiefKael"
                className="w-full rounded-lg border-2 border-amber-600/35 bg-black/45 px-3 py-2 text-xs text-amber-50 focus:border-amber-400 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block font-mono text-[11px] text-amber-200" htmlFor="m3-profile-label">
                Account Label (Optional)
              </label>
              <input
                id="m3-profile-label"
                type="text"
                value={profileLabel}
                onChange={(e) => setProfileLabel(e.target.value)}
                placeholder="e.g. Main / Mini / Donation"
                className="w-full rounded-lg border-2 border-amber-600/35 bg-black/45 px-3 py-2 text-xs text-amber-50 focus:border-amber-400 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block font-mono text-[11px] text-amber-200" htmlFor="m3-th">
                Town Hall (1-19)
              </label>
              <input
                id="m3-th"
                type="number"
                min={1}
                max={19}
                value={townHall}
                onChange={(e) => setTownHall(Number(e.target.value))}
                className="w-full rounded-lg border-2 border-amber-600/35 bg-black/45 px-3 py-2 font-mono text-xs text-amber-50 focus:border-amber-400 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block font-mono text-[11px] text-amber-200" htmlFor="m3-builders">
                Builders Unlocked (1-6)
              </label>
              <input
                id="m3-builders"
                type="number"
                min={1}
                max={6}
                value={buildersTotal}
                onChange={(e) => setBuildersTotal(Number(e.target.value))}
                className="w-full rounded-lg border-2 border-amber-600/35 bg-black/45 px-3 py-2 font-mono text-xs text-amber-50 focus:border-amber-400 focus:outline-none"
              />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label className="mb-1 block font-mono text-[11px] text-amber-200" htmlFor="m3-war-link">
                Linked Module 1 War
              </label>
              <select
                id="m3-war-link"
                value={linkedWarId}
                onChange={(e) => setLinkedWarId(e.target.value)}
                className="w-full rounded-lg border-2 border-amber-600/35 bg-[#121a14] px-3 py-2 text-xs text-amber-50"
              >
                <option value="">No specific War link</option>
                {wars.map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.name} ({w.clan_name})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block font-mono text-[11px] text-amber-200" htmlFor="m3-player-link">
                Linked War Player Roster
              </label>
              <select
                id="m3-player-link"
                value={linkedPlayerId}
                onChange={(e) => setLinkedPlayerId(e.target.value)}
                className="w-full rounded-lg border-2 border-amber-600/35 bg-[#121a14] px-3 py-2 text-xs text-amber-50"
              >
                <option value="">No specific War player linked</option>
                {players.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} (TH{p.town_hall} · {p.remaining_attacks} hits left)
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block font-mono text-[11px] text-amber-200" htmlFor="m3-pref-army">
                Preferred War / Farming Army
              </label>
              <input
                id="m3-pref-army"
                type="text"
                value={preferredArmy}
                onChange={(e) => setPreferredArmy(e.target.value)}
                placeholder="e.g. Queen Charge LaLo, Hydra"
                className="w-full rounded-lg border-2 border-amber-600/35 bg-black/45 px-3 py-2 text-xs text-amber-50"
              />
            </div>
            <div>
              <label className="mb-1 block font-mono text-[11px] text-amber-200" htmlFor="m3-goal">
                Progression Strategy Goal
              </label>
              <select
                id="m3-goal"
                value={progressionGoal}
                onChange={(e) => setProgressionGoal(e.target.value as ProgressionGoal)}
                className="w-full rounded-lg border-2 border-amber-600/35 bg-[#121a14] px-3 py-2 text-xs text-amber-50"
              >
                {PROGRESSION_GOALS.map((g) => (
                  <option key={g.value} value={g.value}>
                    {g.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Resources & Laboratory */}
          <StonePanel title="Resources & Laboratory State" subtitle="Leave blank if unknown — blanks are marked missing, never guessed.">
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <label className="mb-1 block font-mono text-[11px] text-amber-200" htmlFor="m3-gold">Gold</label>
                <input
                  id="m3-gold"
                  type="number"
                  min={0}
                  value={gold}
                  onChange={(e) => setGold(e.target.value)}
                  placeholder="Unknown"
                  className="w-full rounded-lg border border-amber-500/35 bg-black/45 px-3 py-1.5 font-mono text-xs text-amber-100"
                />
              </div>
              <div>
                <label className="mb-1 block font-mono text-[11px] text-purple-200" htmlFor="m3-elixir">Elixir</label>
                <input
                  id="m3-elixir"
                  type="number"
                  min={0}
                  value={elixir}
                  onChange={(e) => setElixir(e.target.value)}
                  placeholder="Unknown"
                  className="w-full rounded-lg border border-purple-500/35 bg-black/45 px-3 py-1.5 font-mono text-xs text-purple-100"
                />
              </div>
              <div>
                <label className="mb-1 block font-mono text-[11px] text-slate-200" htmlFor="m3-de">Dark Elixir</label>
                <input
                  id="m3-de"
                  type="number"
                  min={0}
                  value={darkElixir}
                  onChange={(e) => setDarkElixir(e.target.value)}
                  placeholder="Unknown"
                  className="w-full rounded-lg border border-slate-500/35 bg-black/45 px-3 py-1.5 font-mono text-xs text-slate-100"
                />
              </div>
              <div>
                <label className="mb-1 block font-mono text-[11px] text-emerald-200" htmlFor="m3-gems">Gems</label>
                <input
                  id="m3-gems"
                  type="number"
                  min={0}
                  value={gems}
                  onChange={(e) => setGems(e.target.value)}
                  placeholder="Optional"
                  className="w-full rounded-lg border border-emerald-500/35 bg-black/45 px-3 py-1.5 font-mono text-xs text-emerald-100"
                />
              </div>
            </div>
            <div className="mt-3 grid gap-3 sm:grid-cols-3">
              <div>
                <label className="mb-1 block font-mono text-[11px] text-sky-200" htmlFor="m3-lab-lvl">Lab Level</label>
                <input
                  id="m3-lab-lvl"
                  type="number"
                  min={0}
                  max={16}
                  value={labLevel}
                  onChange={(e) => setLabLevel(e.target.value)}
                  placeholder="e.g. 11"
                  className="w-full rounded-lg border border-sky-500/35 bg-black/45 px-3 py-1.5 font-mono text-xs text-sky-100"
                />
              </div>
              <div>
                <label className="mb-1 block font-mono text-[11px] text-sky-200" htmlFor="m3-res-name">Current Research</label>
                <input
                  id="m3-res-name"
                  type="text"
                  value={researchName}
                  onChange={(e) => setResearchName(e.target.value)}
                  placeholder="e.g. Balloon (idle if blank)"
                  className="w-full rounded-lg border border-sky-500/35 bg-black/45 px-3 py-1.5 text-xs text-sky-100"
                />
              </div>
              <div>
                <label className="mb-1 block font-mono text-[11px] text-sky-200" htmlFor="m3-res-hr">Research Hours Left</label>
                <input
                  id="m3-res-hr"
                  type="number"
                  min={0}
                  step="0.5"
                  value={researchHours}
                  onChange={(e) => setResearchHours(e.target.value)}
                  placeholder="Optional hours"
                  className="w-full rounded-lg border border-sky-500/35 bg-black/45 px-3 py-1.5 font-mono text-xs text-sky-100"
                />
              </div>
            </div>
          </StonePanel>

          {/* Active Builders */}
          <StonePanel title="Current Busy Builders" subtitle="Assign active timers per slot so Economy Agent schedules non-overlapping queues.">
            <div className="flex flex-wrap items-end gap-2">
              <div>
                <label htmlFor="m3-slot-num" className="mb-1 block font-mono text-[10px] text-amber-200">Slot</label>
                <input
                  id="m3-slot-num"
                  type="number"
                  min={1}
                  max={buildersTotal}
                  value={newSlotNum}
                  onChange={(e) => setNewSlotNum(Number(e.target.value))}
                  className="w-16 rounded border border-amber-500/35 bg-black/45 px-2 py-1.5 font-mono text-xs text-amber-100"
                />
              </div>
              <div className="min-w-[180px] flex-1">
                <label htmlFor="m3-slot-task" className="mb-1 block font-mono text-[10px] text-amber-200">Current Building / Hero</label>
                <input
                  id="m3-slot-task"
                  type="text"
                  value={newSlotTask}
                  onChange={(e) => setNewSlotTask(e.target.value)}
                  placeholder="e.g. Scattershot -> Lvl 2"
                  className="w-full rounded border border-amber-500/35 bg-black/45 px-2.5 py-1.5 text-xs text-amber-100"
                />
              </div>
              <div>
                <label htmlFor="m3-slot-cat" className="mb-1 block font-mono text-[10px] text-amber-200">Category</label>
                <select
                  id="m3-slot-cat"
                  value={newSlotCat}
                  onChange={(e) => setNewSlotCat(e.target.value as UpgradeCategory)}
                  className="rounded border border-amber-500/35 bg-[#121a14] px-2 py-1.5 text-xs text-amber-100"
                >
                  <option value="defense">defense</option>
                  <option value="hero">hero</option>
                  <option value="army">army</option>
                  <option value="economy">economy</option>
                </select>
              </div>
              <div>
                <label htmlFor="m3-slot-hrs" className="mb-1 block font-mono text-[10px] text-amber-200">Hours Left</label>
                <input
                  id="m3-slot-hrs"
                  type="number"
                  min={0}
                  step="0.5"
                  value={newSlotHours}
                  onChange={(e) => setNewSlotHours(e.target.value)}
                  placeholder="hrs"
                  className="w-20 rounded border border-amber-500/35 bg-black/45 px-2 py-1.5 font-mono text-xs text-amber-100"
                />
              </div>
              <GameButton type="button" size="xs" tone="emerald" icon={<Hammer className="h-3.5 w-3.5" />} onClick={addBuilderAssignmentRow}>
                Set Slot
              </GameButton>
            </div>
            {builderSlots.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-2">
                {builderSlots
                  .slice()
                  .sort((a, b) => a.builder_slot - b.builder_slot)
                  .map((slot) => (
                    <span
                      key={slot.builder_slot}
                      className="inline-flex items-center gap-2 rounded-lg border border-amber-500/35 bg-black/40 px-2.5 py-1 font-mono text-[11px] text-amber-100"
                    >
                      B{slot.builder_slot}: {slot.task_name} ({slot.remaining_hours !== null ? `${slot.remaining_hours}h` : 'timer unknown'})
                      <button
                        type="button"
                        onClick={() => setBuilderSlots(builderSlots.filter((x) => x.builder_slot !== slot.builder_slot))}
                        className="text-rose-300 hover:text-rose-200"
                        aria-label={`Clear builder ${slot.builder_slot}`}
                      >
                        ×
                      </button>
                    </span>
                  ))}
              </div>
            )}
          </StonePanel>

          {/* Levels & Owned Magic Items */}
          <ParchmentPanel
            title="Hero, Troop, Spell, Siege, Building & Magic Item Inventory"
            subtitle="One entry per line using Name: Level or Name: Count. Magic Item advisor recommends ONLY owned items (> 0)."
          >
            <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
              <div>
                <label htmlFor="m3-inv-heroes" className="mb-1 block font-mono text-[11px] font-bold text-[#422a11]">Heroes (Name: Level)</label>
                <textarea
                  id="m3-inv-heroes"
                  rows={4}
                  value={heroText}
                  onChange={(e) => setHeroText(e.target.value)}
                  placeholder={'Barbarian King: 68\nArcher Queen: 72\nGrand Warden: 45'}
                  className="w-full rounded-lg border border-[#a97f3c]/50 bg-white/80 p-2 font-mono text-xs text-[#281b0e]"
                />
              </div>
              <div>
                <label htmlFor="m3-inv-troops" className="mb-1 block font-mono text-[11px] font-bold text-[#422a11]">Troops (Name: Level)</label>
                <textarea
                  id="m3-inv-troops"
                  rows={4}
                  value={troopText}
                  onChange={(e) => setTroopText(e.target.value)}
                  placeholder={'Balloon: 9\nLava Hound: 6\nDragon: 8'}
                  className="w-full rounded-lg border border-[#a97f3c]/50 bg-white/80 p-2 font-mono text-xs text-[#281b0e]"
                />
              </div>
              <div>
                <label htmlFor="m3-inv-spells" className="mb-1 block font-mono text-[11px] font-bold text-[#422a11]">Spells (Name: Level)</label>
                <textarea
                  id="m3-inv-spells"
                  rows={4}
                  value={spellText}
                  onChange={(e) => setSpellText(e.target.value)}
                  placeholder={'Rage Spell: 6\nFreeze Spell: 7'}
                  className="w-full rounded-lg border border-[#a97f3c]/50 bg-white/80 p-2 font-mono text-xs text-[#281b0e]"
                />
              </div>
              <div>
                <label htmlFor="m3-inv-sieges" className="mb-1 block font-mono text-[11px] font-bold text-[#422a11]">Siege Machines (Name: Level)</label>
                <textarea
                  id="m3-inv-sieges"
                  rows={3}
                  value={siegeText}
                  onChange={(e) => setSiegeText(e.target.value)}
                  placeholder={'Battle Blimp: 4\nFlame Flinger: 3'}
                  className="w-full rounded-lg border border-[#a97f3c]/50 bg-white/80 p-2 font-mono text-xs text-[#281b0e]"
                />
              </div>
              <div>
                <label htmlFor="m3-inv-buildings" className="mb-1 block font-mono text-[11px] font-bold text-[#422a11]">Key Buildings (Name: Level)</label>
                <textarea
                  id="m3-inv-buildings"
                  rows={3}
                  value={buildingText}
                  onChange={(e) => setBuildingText(e.target.value)}
                  placeholder={'Clan Castle: 9\nEagle Artillery: 4'}
                  className="w-full rounded-lg border border-[#a97f3c]/50 bg-white/80 p-2 font-mono text-xs text-[#281b0e]"
                />
              </div>
              <div>
                <label htmlFor="m3-inv-magic" className="mb-1 block font-mono text-[11px] font-bold text-[#422a11]">Owned Magic Items (Name: Count)</label>
                <textarea
                  id="m3-inv-magic"
                  rows={3}
                  value={magicItemsText}
                  onChange={(e) => setMagicItemsText(e.target.value)}
                  placeholder={'Book of Fighting: 1\nBook of Heroes: 1\nBuilder Potion: 2'}
                  className="w-full rounded-lg border border-[#a97f3c]/50 bg-white/80 p-2 font-mono text-xs text-[#281b0e]"
                />
              </div>
            </div>
          </ParchmentPanel>

          {localError && (
            <div className="flex items-center gap-2 rounded-lg border border-rose-500/40 bg-rose-950/50 px-3 py-2 text-xs text-rose-200">
              <AlertTriangle className="h-4 w-4 shrink-0" />
              <span>{localError}</span>
            </div>
          )}
          {statusNotice && (
            <div className="flex items-center gap-2 rounded-lg border border-emerald-500/40 bg-emerald-950/50 px-3 py-2 text-xs text-emerald-200">
              <CheckCircle2 className="h-4 w-4 shrink-0" />
              <span>{statusNotice}</span>
            </div>
          )}

          <div className="flex justify-end">
            <GoldButton type="submit" loading={isMutating} icon={<Shield className="h-4 w-4" />}>
              {mode === 'edit' && profile ? 'Save Village Profile to SQLite' : 'Create Village Profile'}
            </GoldButton>
          </div>
        </form>
      </GamePanel>
    </div>
  );
}
