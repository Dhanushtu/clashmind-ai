import {
  BookOpen,
  CalendarClock,
  Crown,
  FlaskConical,
  Hammer,
  Plus,
  Shield,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { useEffect, useState, type FormEvent } from 'react';
import { useWarRoom } from '../../app/WarRoomContext';
import { GameButton, GoldButton } from '../../components/game/GameButton';
import { GamePanel, ParchmentPanel, StonePanel } from '../../components/game/GamePanels';
import { GameNotification, ResourceIndicator, UpgradeQueueCard } from '../../components/game/GameWidgets';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { AgentPortrait } from '../agents/AgentPortrait';
import { AgentStatusIndicator } from '../agents/AgentStatusIndicator';
import { useAgentRuntimeStates } from '../agents/useAgentRuntimeStates';

interface VillageUpgradeEntry {
  id: string;
  name: string;
  category: 'defense' | 'lab' | 'hero' | 'economy' | 'army';
  fromLevel: number | null;
  toLevel: number | null;
  durationDays: number;
  resourceType: 'Gold' | 'Elixir' | 'Dark Elixir';
  resourceCost: string;
  priority: 'P1 Core' | 'P2 Offense' | 'P3 Support';
}

interface VillageProfileState {
  townHall: number | null;
  buildersTotal: number | null;
  goldStored: string;
  elixirStored: string;
  darkElixirStored: string;
  magicItems: string[];
  upgrades: VillageUpgradeEntry[];
  memoryNotes: string[];
}

const EMPTY_VILLAGE: VillageProfileState = {
  townHall: null,
  buildersTotal: null,
  goldStored: '',
  elixirStored: '',
  darkElixirStored: '',
  magicItems: [],
  upgrades: [],
  memoryNotes: [],
};

export function VillageProgressionView() {
  const { activeWarId, activeWar, players, history, intelligenceReport, setActiveScreen } =
    useWarRoom();
  const { byId, agents } = useAgentRuntimeStates();

  const storageKey = `clashmind_module3_village_war_${activeWarId ?? 'default'}`;

  const [village, setVillage] = useState<VillageProfileState>(EMPTY_VILLAGE);
  const [setupOpen, setSetupOpen] = useState(false);

  // User setup inputs (never prefilled with fake village stats!)
  const [thInput, setThInput] = useState('');
  const [buildersInput, setBuildersInput] = useState('');
  const [goldInput, setGoldInput] = useState('');
  const [elixirInput, setElixirInput] = useState('');
  const [darkInput, setDarkInput] = useState('');
  const [magicItemInput, setMagicItemInput] = useState('');

  // Upgrade queue form
  const [upName, setUpName] = useState('');
  const [upCat, setUpCat] = useState<VillageUpgradeEntry['category']>('defense');
  const [upFrom, setUpFrom] = useState('');
  const [upTo, setUpTo] = useState('');
  const [upDays, setUpDays] = useState('3');
  const [upRes, setUpRes] = useState<VillageUpgradeEntry['resourceType']>('Gold');
  const [upCost, setUpCost] = useState('');
  const [upPrio, setUpPrio] = useState<VillageUpgradeEntry['priority']>('P1 Core');
  const [noteInput, setNoteInput] = useState('');

  useEffect(() => {
    try {
      const raw = localStorage.getItem(storageKey);
      if (raw) {
        const parsed = JSON.parse(raw) as VillageProfileState;
        setVillage(parsed);
        setThInput(parsed.townHall !== null ? String(parsed.townHall) : '');
        setBuildersInput(parsed.buildersTotal !== null ? String(parsed.buildersTotal) : '');
        setGoldInput(parsed.goldStored ?? '');
        setElixirInput(parsed.elixirStored ?? '');
        setDarkInput(parsed.darkElixirStored ?? '');
      } else {
        setVillage(EMPTY_VILLAGE);
        setThInput('');
        setBuildersInput('');
        setGoldInput('');
        setElixirInput('');
        setDarkInput('');
      }
    } catch {
      setVillage(EMPTY_VILLAGE);
    }
  }, [storageKey]);

  function persist(next: VillageProfileState) {
    setVillage(next);
    try {
      localStorage.setItem(storageKey, JSON.stringify(next));
    } catch {
      // Ignore private-browsing quota issues cleanly
    }
  }

  function handleSaveProfile(e: FormEvent) {
    e.preventDefault();
    persist({
      ...village,
      townHall: thInput.trim() ? Number(thInput) : null,
      buildersTotal: buildersInput.trim() ? Number(buildersInput) : null,
      goldStored: goldInput.trim(),
      elixirStored: elixirInput.trim(),
      darkElixirStored: darkInput.trim(),
    });
    setSetupOpen(false);
  }

  function handleAddMagicItem(e: FormEvent) {
    e.preventDefault();
    if (!magicItemInput.trim()) return;
    persist({
      ...village,
      magicItems: [...village.magicItems, magicItemInput.trim()],
    });
    setMagicItemInput('');
  }

  function handleAddUpgrade(e: FormEvent) {
    e.preventDefault();
    if (!upName.trim()) return;
    const entry: VillageUpgradeEntry = {
      id: `up_${Date.now()}`,
      name: upName.trim(),
      category: upCat,
      fromLevel: upFrom.trim() ? Number(upFrom) : null,
      toLevel: upTo.trim() ? Number(upTo) : null,
      durationDays: Math.max(0.5, Number(upDays) || 1),
      resourceType: upRes,
      resourceCost: upCost.trim() || 'Not specified',
      priority: upPrio,
    };
    persist({
      ...village,
      upgrades: [...village.upgrades, entry],
    });
    setUpName('');
    setUpFrom('');
    setUpTo('');
    setUpCost('');
  }

  function handleAddNote(e: FormEvent) {
    e.preventDefault();
    if (!noteInput.trim()) return;
    persist({
      ...village,
      memoryNotes: [`[${new Date().toLocaleDateString()}] ${noteInput.trim()}`, ...village.memoryNotes],
    });
    setNoteInput('');
  }

  const hasProfile =
    village.townHall !== null ||
    village.buildersTotal !== null ||
    village.upgrades.length > 0 ||
    village.magicItems.length > 0;

  const labUpgrades = village.upgrades.filter((u) => u.category === 'lab' || u.category === 'army');
  const heroUpgrades = village.upgrades.filter((u) => u.category === 'hero');
  const builderQueue = village.upgrades.filter((u) => u.category !== 'lab');

  // 7-day plan computed strictly from user's own queued items!
  const sevenDaySchedule = builderQueue.slice(0, village.buildersTotal ?? 6).map((item, idx) => ({
    daySlot: idx === 0 ? 'Day 1 Open' : `Slot #${idx + 1}`,
    item,
  }));

  return (
    <div className="space-y-6">
      {/* Honest Module 3 Architecture Banner + Trio Character Bar */}
      <GamePanel
        title="Module 3 // Chief Command & Village Progression"
        subtitle="Economy Agent builder planning, Memory Agent archive notes, and Chief Reviewer multi-module command overview."
        badge={<StatusBadge tone="amber">LOCAL WORKSPACE · BACKEND API PLANNED (SPRINT 03)</StatusBadge>}
        headerRight={
          <GoldButton size="sm" onClick={() => setSetupOpen((s) => !s)}>
            {hasProfile ? 'Edit My Village Stats' : 'Enter Village Information'}
          </GoldButton>
        }
      >
        <GameNotification
          tone="warning"
          title="Honest Backend Boundary Disclosure"
          message="Module 3 backend endpoints (/village-progression) are not yet implemented (status: UNAVAILABLE). This screen displays ONLY data you explicitly enter (saved locally per War in your browser) plus real Module 1/2 backend telemetry. Zero fake village stats or fake AI progression outputs are generated."
        />

        <div className="mt-4 grid gap-4 md:grid-cols-3">
          {[byId.economy, byId.memory, byId.chief_reviewer].map((ag) => (
            <div
              key={ag.profile.id}
              className="flex items-start gap-3 rounded-xl border border-amber-500/35 bg-black/35 p-3.5"
            >
              <AgentPortrait profile={ag.profile} status={ag.status} size="md" shape={ag.profile.isChief ? 'shield' : 'circle'} />
              <div className="min-w-0 flex-1 space-y-1">
                <div className="font-game-display text-xs font-bold text-amber-100">{ag.profile.name}</div>
                <AgentStatusIndicator status={ag.status} compact />
                <p className="text-[11px] leading-snug text-slate-300">{ag.statusReason}</p>
              </div>
            </div>
          ))}
        </div>
      </GamePanel>

      {/* Setup / Empty State Card */}
      {(!hasProfile || setupOpen) && (
        <StonePanel
          title={hasProfile ? 'Update Village Profile' : 'Empty Village Setup — Enter Your Actual Stats'}
          subtitle="Provide your Town Hall, available builders, and resources to organize your builder and lab queues without invented metrics."
          badge={<Hammer className="h-4 w-4 text-amber-300" />}
        >
          <form onSubmit={handleSaveProfile} className="grid gap-3 sm:grid-cols-5">
            <div>
              <label className="mb-1 block text-xs text-slate-300">Town Hall (1–19)</label>
              <input
                type="number"
                min={1}
                max={19}
                value={thInput}
                onChange={(e) => setThInput(e.target.value)}
                placeholder="e.g. 16"
                className="w-full rounded-lg border border-slate-600 bg-black/40 px-3 py-1.5 font-mono text-xs text-amber-50"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-300">Builders Available</label>
              <input
                type="number"
                min={1}
                max={6}
                value={buildersInput}
                onChange={(e) => setBuildersInput(e.target.value)}
                placeholder="e.g. 6"
                className="w-full rounded-lg border border-slate-600 bg-black/40 px-3 py-1.5 font-mono text-xs text-amber-50"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-300">Gold Reserve</label>
              <input
                type="text"
                value={goldInput}
                onChange={(e) => setGoldInput(e.target.value)}
                placeholder="e.g. 14.5M"
                className="w-full rounded-lg border border-slate-600 bg-black/40 px-3 py-1.5 font-mono text-xs text-amber-50"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-300">Elixir Reserve</label>
              <input
                type="text"
                value={elixirInput}
                onChange={(e) => setElixirInput(e.target.value)}
                placeholder="e.g. 11.2M"
                className="w-full rounded-lg border border-slate-600 bg-black/40 px-3 py-1.5 font-mono text-xs text-amber-50"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-300">Dark Elixir</label>
              <input
                type="text"
                value={darkInput}
                onChange={(e) => setDarkInput(e.target.value)}
                placeholder="e.g. 210K"
                className="w-full rounded-lg border border-slate-600 bg-black/40 px-3 py-1.5 font-mono text-xs text-amber-50"
              />
            </div>
            <div className="flex items-end gap-2 sm:col-span-5">
              <GoldButton type="submit" size="sm">
                Save Village Profile
              </GoldButton>
              {hasProfile && (
                <GameButton tone="stone" size="sm" onClick={() => setSetupOpen(false)}>
                  Cancel
                </GameButton>
              )}
            </div>
          </form>
        </StonePanel>
      )}

      {/* Resource & Progression Indicators (user-provided only!) */}
      {hasProfile && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <ResourceIndicator
            label="Town Hall"
            value={village.townHall !== null ? `TH${village.townHall}` : 'Not set'}
            tone="gold"
            icon={<Shield className="h-4 w-4" />}
          />
          <ResourceIndicator
            label="Builder Slots"
            value={village.buildersTotal !== null ? `${builderQueue.length} / ${village.buildersTotal} Queued` : `${builderQueue.length} Queued`}
            tone="emerald"
            icon={<Hammer className="h-4 w-4" />}
          />
          <ResourceIndicator
            label="Gold Reserve"
            value={village.goldStored || 'Unentered'}
            tone="gold"
            icon={<Sparkles className="h-4 w-4" />}
          />
          <ResourceIndicator
            label="Elixir Reserve"
            value={village.elixirStored || 'Unentered'}
            tone="arcane"
            icon={<FlaskConical className="h-4 w-4" />}
          />
          <ResourceIndicator
            label="Dark Elixir"
            value={village.darkElixirStored || 'Unentered'}
            tone="crimson"
            icon={<Sparkles className="h-4 w-4" />}
          />
        </div>
      )}

      {/* Builder Scheduling, Lab & Hero Upgrades, Magic Items */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="space-y-5 lg:col-span-7">
          <GamePanel
            title="Builder, Lab & Hero Upgrade Queue"
            subtitle="Add real buildings, troops, spells, or heroes you plan to upgrade; Economy Agent orders priorities locally."
          >
            <form onSubmit={handleAddUpgrade} className="grid gap-2.5 sm:grid-cols-4">
              <input
                type="text"
                value={upName}
                onChange={(e) => setUpName(e.target.value)}
                placeholder="Upgrade name (e.g. Scattershot)"
                className="rounded-lg border border-amber-500/35 bg-black/40 px-2.5 py-1.5 text-xs text-amber-50 sm:col-span-2"
              />
              <select
                aria-label="Upgrade Category"
                value={upCat}
                onChange={(e) => setUpCat(e.target.value as VillageUpgradeEntry['category'])}
                className="rounded-lg border border-amber-500/35 bg-black/40 px-2 py-1.5 text-xs text-amber-50"
              >
                <option value="defense">Defense (Builder)</option>
                <option value="hero">Hero (Builder)</option>
                <option value="lab">Laboratory Troop/Spell</option>
                <option value="army">Army Building</option>
                <option value="economy">Storage / Collector</option>
              </select>
              <select
                aria-label="Priority"
                value={upPrio}
                onChange={(e) => setUpPrio(e.target.value as VillageUpgradeEntry['priority'])}
                className="rounded-lg border border-amber-500/35 bg-black/40 px-2 py-1.5 text-xs text-amber-50"
              >
                <option value="P1 Core">P1 Core</option>
                <option value="P2 Offense">P2 Offense</option>
                <option value="P3 Support">P3 Support</option>
              </select>
              <input
                type="number"
                placeholder="From Lvl"
                value={upFrom}
                onChange={(e) => setUpFrom(e.target.value)}
                className="rounded-lg border border-slate-600 bg-black/40 px-2.5 py-1.5 font-mono text-xs text-slate-100"
              />
              <input
                type="number"
                placeholder="To Lvl"
                value={upTo}
                onChange={(e) => setUpTo(e.target.value)}
                className="rounded-lg border border-slate-600 bg-black/40 px-2.5 py-1.5 font-mono text-xs text-slate-100"
              />
              <input
                type="number"
                step="0.5"
                min="0.5"
                placeholder="Days"
                value={upDays}
                onChange={(e) => setUpDays(e.target.value)}
                className="rounded-lg border border-slate-600 bg-black/40 px-2.5 py-1.5 font-mono text-xs text-slate-100"
              />
              <div className="flex gap-1.5">
                <select
                  aria-label="Resource Type"
                  value={upRes}
                  onChange={(e) => setUpRes(e.target.value as VillageUpgradeEntry['resourceType'])}
                  className="w-24 rounded-lg border border-slate-600 bg-black/40 px-1.5 py-1.5 text-xs text-slate-100"
                >
                  <option value="Gold">Gold</option>
                  <option value="Elixir">Elixir</option>
                  <option value="Dark Elixir">DE</option>
                </select>
                <GameButton type="submit" tone="emerald" size="xs" icon={<Plus className="h-3.5 w-3.5" />}>
                  Queue
                </GameButton>
              </div>
            </form>

            <div className="mt-4 space-y-2">
              {village.upgrades.length === 0 ? (
                <div className="rounded-xl border border-dashed border-amber-500/30 bg-black/25 p-5 text-center text-xs text-slate-400">
                  Your upgrade queue is empty. Add actual defenses, heroes, or laboratory upgrades above.
                </div>
              ) : (
                village.upgrades.map((u) => (
                  <UpgradeQueueCard
                    key={u.id}
                    name={u.name}
                    category={u.category}
                    fromLevel={u.fromLevel}
                    toLevel={u.toLevel}
                    durationLabel={`${u.durationDays}d`}
                    priorityTag={u.priority}
                    resourceNote={`${u.resourceType}`}
                    onRemove={() =>
                      persist({
                        ...village,
                        upgrades: village.upgrades.filter((x) => x.id !== u.id),
                      })
                    }
                  />
                ))
              )}
            </div>
          </GamePanel>

          {/* Lab + Hero + 7-Day Schedule Summary */}
          <div className="grid gap-4 sm:grid-cols-2">
            <StonePanel title="Laboratory & Hero Tracks">
              <div className="space-y-2 text-xs text-slate-300">
                <div>
                  <span className="font-semibold text-purple-300">Lab Queue: </span>
                  {labUpgrades.length > 0 ? labUpgrades.map((l) => l.name).join(', ') : 'None entered'}
                </div>
                <div>
                  <span className="font-semibold text-amber-300">Hero Queue: </span>
                  {heroUpgrades.length > 0 ? heroUpgrades.map((h) => h.name).join(', ') : 'None entered'}
                </div>
              </div>
            </StonePanel>

            <StonePanel
              title="7-Day Upgrade Blueprint"
              badge={<CalendarClock className="h-4 w-4 text-emerald-300" />}
            >
              {sevenDaySchedule.length === 0 ? (
                <p className="text-xs text-slate-400">
                  Queue builder tasks above to populate your 7-day builder timeline.
                </p>
              ) : (
                <ul className="space-y-1 font-mono text-[11px] text-emerald-200">
                  {sevenDaySchedule.map(({ daySlot, item }) => (
                    <li key={item.id}>
                      {daySlot}: {item.name} ({item.durationDays}d · {item.priority})
                    </li>
                  ))}
                </ul>
              )}
            </StonePanel>
          </div>
        </div>

        {/* Right Column: Magic Items + Memory Agent Archive + Chief Reviewer Command Overview */}
        <div className="space-y-5 lg:col-span-5">
          <StonePanel title="Magic Items Inventory">
            <form onSubmit={handleAddMagicItem} className="flex gap-2">
              <input
                type="text"
                value={magicItemInput}
                onChange={(e) => setMagicItemInput(e.target.value)}
                placeholder="e.g. Hammer of Building, Book of Heroes"
                className="flex-1 rounded-lg border border-slate-600 bg-black/40 px-2.5 py-1.5 text-xs text-slate-100"
              />
              <GameButton type="submit" tone="gold" size="xs">
                Add Item
              </GameButton>
            </form>
            {village.magicItems.length === 0 ? (
              <p className="mt-2.5 text-xs text-slate-400">
                No magic items entered. Never assume owned Hammers/Books.
              </p>
            ) : (
              <ul className="mt-3 space-y-1.5 text-xs">
                {village.magicItems.map((mi, idx) => (
                  <li
                    key={`${mi}-${idx}`}
                    className="flex items-center justify-between rounded-lg border border-white/10 bg-black/30 px-3 py-1.5 text-amber-100"
                  >
                    <span>
                      {mi} —{' '}
                      <span className="text-[11px] text-emerald-300">
                        {mi.toLowerCase().includes('book') || mi.toLowerCase().includes('hammer')
                          ? 'Save for longest P1 Core / Hero timer'
                          : 'Hold until storage cap risk'}
                      </span>
                    </span>
                    <button
                      type="button"
                      aria-label={`Remove ${mi}`}
                      onClick={() =>
                        persist({
                          ...village,
                          magicItems: village.magicItems.filter((_, i) => i !== idx),
                        })
                      }
                      className="text-rose-400 hover:text-rose-300"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </StonePanel>

          <ParchmentPanel
            title="Memory Agent Knowledge Archive"
            badge={<BookOpen className="h-4 w-4 text-[#5e3d19]" />}
          >
            <div className="space-y-2 text-xs">
              <p className="text-[#4a3016]">
                War Context: <strong>{activeWar?.name ?? 'Loading...'}</strong> · Players in War:{' '}
                {players.length} · Saved Optimizer Runs: {history.length}
              </p>
              <form onSubmit={handleAddNote} className="flex gap-2">
                <input
                  type="text"
                  value={noteInput}
                  onChange={(e) => setNoteInput(e.target.value)}
                  placeholder="Record verified clan strategy takeaway..."
                  className="flex-1 rounded border border-[#9d753d]/50 bg-white/70 px-2.5 py-1 text-xs text-[#2b1b0d]"
                />
                <GameButton type="submit" tone="stone" size="xs">
                  Archive
                </GameButton>
              </form>
              {village.memoryNotes.length === 0 ? (
                <p className="text-[11px] italic text-[#6d4f28]">No personal war notes archived yet.</p>
              ) : (
                <ul className="max-h-32 space-y-1 overflow-y-auto text-[11px]">
                  {village.memoryNotes.map((n, i) => (
                    <li key={i} className="rounded border border-[#a97f3c]/30 bg-white/40 px-2 py-1">
                      {n}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </ParchmentPanel>

          <GamePanel
            title="Chief Reviewer Command Overview"
            badge={<Crown className="h-4 w-4 text-amber-300" />}
          >
            <div className="space-y-2 text-xs text-slate-200">
              <div>
                <span className="font-semibold text-sky-300">Module 1 Intelligence: </span>
                {intelligenceReport
                  ? `${intelligenceReport.assessment_coverage_pct}% roster readiness`
                  : 'Connect to backend'}
              </div>
              <div>
                <span className="font-semibold text-purple-300">Agents Online/Completed: </span>
                {agents.filter((a) => a.status === 'COMPLETED' || a.status === 'IDLE').length} / 9 active
              </div>
              <div className="flex flex-wrap gap-2 pt-2">
                <GameButton tone="gold" size="xs" onClick={() => setActiveScreen('agent-council')}>
                  Open Full AI Agent Council
                </GameButton>
                <GameButton tone="emerald" size="xs" onClick={() => setActiveScreen('visual-war-room')}>
                  Enter Visual Attack Lab
                </GameButton>
              </div>
            </div>
          </GamePanel>
        </div>
      </div>
    </div>
  );
}
