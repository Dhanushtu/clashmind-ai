import {
  Coins,
  Download,
  FlaskConical,
  Gem,
  Hammer,
  Plus,
  Sparkles,
  Swords,
  Zap,
} from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { GameButton, GoldButton } from '../../components/game/GameButton';
import { GamePanel, ParchmentPanel, StonePanel } from '../../components/game/GamePanels';
import {
  GameNotification,
  ResourceIndicator,
  UpgradeQueueCard,
} from '../../components/game/GameWidgets';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { downloadTextFile, serializeUpgradePlanToCsv } from '../../utils/exportUtils';
import type {
  ProgressionPlanSnapshot,
  ResourceType,
  UpgradeCategory,
  UpgradePriority,
  UpgradeStatus,
  VillageProfile,
  VillageUpgradeItem,
} from '../../types/warRoom';
import { useModule3 } from './Module3Context';

export function EconomyPlannerPanel({
  profile,
  upgrades,
  plan,
}: {
  profile: VillageProfile;
  upgrades: VillageUpgradeItem[];
  plan: ProgressionPlanSnapshot | null;
}) {
  const {
    addResourceSnapshot,
    addUpgradeItem,
    updateUpgradeItem,
    deleteUpgradeItem,
    generateEconomyPlan,
    isMutating,
  } = useModule3();

  const [snapGold, setSnapGold] = useState('');
  const [snapElixir, setSnapElixir] = useState('');
  const [snapDe, setSnapDe] = useState('');
  const [snapGems, setSnapGems] = useState('');

  const [upgName, setUpgName] = useState('');
  const [upgCat, setUpgCat] = useState<UpgradeCategory>('defense');
  const [upgFrom, setUpgFrom] = useState('');
  const [upgTo, setUpgTo] = useState('');
  const [upgHours, setUpgHours] = useState('');
  const [upgResType, setUpgResType] = useState<ResourceType>('gold');
  const [upgCost, setUpgCost] = useState('');
  const [upgPrio, setUpgPrio] = useState<UpgradePriority>('high');
  const [upgStatus, setUpgStatus] = useState<UpgradeStatus>('queued');
  const [upgSlot, setUpgSlot] = useState('');
  const [formErr, setFormErr] = useState<string | null>(null);

  async function handleAddResource(e: FormEvent) {
    e.preventDefault();
    setFormErr(null);
    try {
      await addResourceSnapshot({
        gold: snapGold.trim() ? Number(snapGold) : null,
        elixir: snapElixir.trim() ? Number(snapElixir) : null,
        dark_elixir: snapDe.trim() ? Number(snapDe) : null,
        gems: snapGems.trim() ? Number(snapGems) : null,
      });
      setSnapGold('');
      setSnapElixir('');
      setSnapDe('');
      setSnapGems('');
    } catch (err) {
      setFormErr(err instanceof Error ? err.message : 'Unable to save resource snapshot.');
    }
  }

  async function handleAddUpgrade(e: FormEvent) {
    e.preventDefault();
    setFormErr(null);
    if (!upgName.trim()) {
      setFormErr('Upgrade item name is required.');
      return;
    }
    try {
      await addUpgradeItem({
        name: upgName.trim(),
        category: upgCat,
        from_level: upgFrom.trim() ? Number(upgFrom) : null,
        to_level: upgTo.trim() ? Number(upgTo) : null,
        duration_hours: upgHours.trim() ? Number(upgHours) : null,
        resource_type: upgResType,
        resource_cost: upgCost.trim() ? Number(upgCost) : null,
        priority: upgPrio,
        status: upgStatus,
        builder_slot: upgSlot.trim() ? Number(upgSlot) : null,
      });
      setUpgName('');
      setUpgFrom('');
      setUpgTo('');
      setUpgHours('');
      setUpgCost('');
      setUpgSlot('');
    } catch (err) {
      setFormErr(err instanceof Error ? err.message : 'Unable to add upgrade item.');
    }
  }

  return (
    <div className="space-y-6">
      {/* Live Resource Indicators */}
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <ResourceIndicator
          label="Gold Reserve"
          tone="gold"
          value={profile.gold !== null ? profile.gold.toLocaleString() : 'Not entered'}
          subtext={
            plan?.resource_analysis.gold_shortfall !== null && plan?.resource_analysis.gold_shortfall !== undefined
              ? `Shortfall: ${plan.resource_analysis.gold_shortfall.toLocaleString()}`
              : 'Add queued costs to track deficit'
          }
          icon={<Coins className="h-4 w-4" />}
        />
        <ResourceIndicator
          label="Elixir Reserve"
          tone="arcane"
          value={profile.elixir !== null ? profile.elixir.toLocaleString() : 'Not entered'}
          subtext={
            plan?.resource_analysis.elixir_shortfall !== null && plan?.resource_analysis.elixir_shortfall !== undefined
              ? `Shortfall: ${plan.resource_analysis.elixir_shortfall.toLocaleString()}`
              : 'Elixir queue tracked separately'
          }
          icon={<FlaskConical className="h-4 w-4" />}
        />
        <ResourceIndicator
          label="Dark Elixir"
          tone="crimson"
          value={profile.dark_elixir !== null ? profile.dark_elixir.toLocaleString() : 'Not entered'}
          subtext={
            plan?.resource_analysis.dark_elixir_shortfall !== null &&
            plan?.resource_analysis.dark_elixir_shortfall !== undefined
              ? `Shortfall: ${plan.resource_analysis.dark_elixir_shortfall.toLocaleString()}`
              : 'Hero & DE Lab tracking'
          }
          icon={<Zap className="h-4 w-4" />}
        />
        <ResourceIndicator
          label="Gems / Builders"
          tone="emerald"
          value={`${profile.gems !== null ? profile.gems.toLocaleString() : '—'} Gems`}
          subtext={`${profile.completeness.available_builders_count}/${profile.builders_total} builders free`}
          icon={<Gem className="h-4 w-4" />}
        />
      </div>

      {/* Quick Resource Update & Queue Builder */}
      <div className="grid gap-6 lg:grid-cols-2">
        <StonePanel
          title="Quick Resource Balance Update"
          subtitle="Logs a timestamped SQLite ResourceSnapshot and updates active village reserves."
        >
          <form onSubmit={(e) => void handleAddResource(e)} className="space-y-3">
            <div className="grid grid-cols-2 gap-2.5">
              <input
                type="number"
                min={0}
                value={snapGold}
                onChange={(e) => setSnapGold(e.target.value)}
                placeholder="Gold"
                aria-label="Snapshot Gold"
                className="rounded-lg border border-amber-500/35 bg-black/45 px-3 py-1.5 font-mono text-xs text-amber-100"
              />
              <input
                type="number"
                min={0}
                value={snapElixir}
                onChange={(e) => setSnapElixir(e.target.value)}
                placeholder="Elixir"
                aria-label="Snapshot Elixir"
                className="rounded-lg border border-purple-500/35 bg-black/45 px-3 py-1.5 font-mono text-xs text-purple-100"
              />
              <input
                type="number"
                min={0}
                value={snapDe}
                onChange={(e) => setSnapDe(e.target.value)}
                placeholder="Dark Elixir"
                aria-label="Snapshot Dark Elixir"
                className="rounded-lg border border-rose-500/35 bg-black/45 px-3 py-1.5 font-mono text-xs text-rose-100"
              />
              <input
                type="number"
                min={0}
                value={snapGems}
                onChange={(e) => setSnapGems(e.target.value)}
                placeholder="Gems"
                aria-label="Snapshot Gems"
                className="rounded-lg border border-emerald-500/35 bg-black/45 px-3 py-1.5 font-mono text-xs text-emerald-100"
              />
            </div>
            <GameButton type="submit" size="sm" tone="emerald" loading={isMutating}>
              Log Resource Snapshot
            </GameButton>
          </form>
        </StonePanel>

        <StonePanel
          title="Add Village Upgrade / Lab / Hero Task"
          subtitle="Leave cost or hours blank if unknown — Economy Agent marks missing timings provisional."
        >
          <form onSubmit={(e) => void handleAddUpgrade(e)} className="space-y-2.5">
            <div className="grid gap-2 sm:grid-cols-3">
              <input
                type="text"
                required
                value={upgName}
                onChange={(e) => setUpgName(e.target.value)}
                placeholder="Upgrade name (e.g. Archer Queen)"
                className="sm:col-span-2 rounded-lg border border-amber-500/35 bg-black/45 px-3 py-1.5 text-xs text-amber-50"
              />
              <select
                value={upgCat}
                onChange={(e) => setUpgCat(e.target.value as UpgradeCategory)}
                aria-label="Upgrade Category"
                className="rounded-lg border border-amber-500/35 bg-[#121a14] px-2 py-1.5 text-xs text-amber-50"
              >
                <option value="defense">defense</option>
                <option value="hero">hero</option>
                <option value="lab">lab</option>
                <option value="army">army</option>
                <option value="economy">economy</option>
                <option value="siege">siege</option>
                <option value="wall">wall</option>
              </select>
            </div>
            <div className="grid grid-cols-3 gap-2 sm:grid-cols-6">
              <input
                type="number"
                min={0}
                max={120}
                value={upgFrom}
                onChange={(e) => setUpgFrom(e.target.value)}
                placeholder="From"
                className="rounded border border-slate-500/35 bg-black/45 px-2 py-1 font-mono text-xs text-slate-100"
              />
              <input
                type="number"
                min={1}
                max={120}
                value={upgTo}
                onChange={(e) => setUpgTo(e.target.value)}
                placeholder="To"
                className="rounded border border-slate-500/35 bg-black/45 px-2 py-1 font-mono text-xs text-slate-100"
              />
              <input
                type="number"
                min={0}
                step="0.5"
                value={upgHours}
                onChange={(e) => setUpgHours(e.target.value)}
                placeholder="Hours"
                className="rounded border border-slate-500/35 bg-black/45 px-2 py-1 font-mono text-xs text-slate-100"
              />
              <select
                value={upgResType}
                onChange={(e) => setUpgResType(e.target.value as ResourceType)}
                className="rounded border border-slate-500/35 bg-[#121a14] px-2 py-1 text-xs text-slate-100"
              >
                <option value="gold">Gold</option>
                <option value="elixir">Elixir</option>
                <option value="dark_elixir">Dark Elixir</option>
                <option value="unknown">Unknown</option>
              </select>
              <input
                type="number"
                min={0}
                value={upgCost}
                onChange={(e) => setUpgCost(e.target.value)}
                placeholder="Cost"
                className="rounded border border-slate-500/35 bg-black/45 px-2 py-1 font-mono text-xs text-slate-100"
              />
              <select
                value={upgPrio}
                onChange={(e) => setUpgPrio(e.target.value as UpgradePriority)}
                className="rounded border border-slate-500/35 bg-[#121a14] px-2 py-1 text-xs text-slate-100"
              >
                <option value="critical">critical</option>
                <option value="high">high</option>
                <option value="medium">medium</option>
                <option value="low">low</option>
              </select>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={upgStatus}
                onChange={(e) => setUpgStatus(e.target.value as UpgradeStatus)}
                className="rounded border border-slate-500/35 bg-[#121a14] px-2.5 py-1 text-xs text-slate-100"
              >
                <option value="queued">queued</option>
                <option value="in_progress">in_progress</option>
                <option value="completed">completed</option>
              </select>
              <input
                type="number"
                min={1}
                max={profile.builders_total}
                value={upgSlot}
                onChange={(e) => setUpgSlot(e.target.value)}
                placeholder="Slot (optional)"
                className="w-28 rounded border border-slate-500/35 bg-black/45 px-2.5 py-1 font-mono text-xs text-slate-100"
              />
              <GoldButton type="submit" size="xs" loading={isMutating} icon={<Plus className="h-3.5 w-3.5" />}>
                Queue Upgrade
              </GoldButton>
            </div>
          </form>
        </StonePanel>
      </div>

      {formErr && (
        <GameNotification tone="error" title="Economy Queue Error" message={formErr} />
      )}

      {/* Upgrade Queue List */}
      <GamePanel
        title={`Persisted Upgrade Queue (${upgrades.length})`}
        subtitle="Mark upgrades in progress or completed, or recompute conflict-free Economy schedule."
        headerRight={
          <GoldButton
            size="sm"
            loading={isMutating}
            icon={<Hammer className="h-3.5 w-3.5" />}
            onClick={() => void generateEconomyPlan(false)}
          >
            Run Economy Planner
          </GoldButton>
        }
      >
        {upgrades.length === 0 ? (
          <p className="text-xs text-slate-300">
            No upgrade tasks queued yet for {profile.player_name}. Add buildings, heroes, or Lab research above.
          </p>
        ) : (
          <div className="space-y-2.5">
            {upgrades.map((u) => (
              <div key={u.id} className="space-y-1.5">
                <UpgradeQueueCard
                  name={`${u.name} [${u.status.toUpperCase()}]`}
                  category={u.category}
                  fromLevel={u.from_level}
                  toLevel={u.to_level}
                  durationLabel={u.duration_hours !== null ? `${u.duration_hours}h` : 'Provisional / Unspecified'}
                  priorityTag={u.priority}
                  resourceNote={
                    u.resource_cost !== null
                      ? `${u.resource_cost.toLocaleString()} ${u.resource_type}`
                      : `Cost unknown (${u.resource_type})`
                  }
                  onRemove={() => void deleteUpgradeItem(u.id)}
                />
                {u.status !== 'completed' && (
                  <div className="flex flex-wrap gap-2 pl-2">
                    {u.status === 'queued' && (
                      <GameButton
                        size="xs"
                        tone="royal"
                        onClick={() => void updateUpgradeItem(u.id, { status: 'in_progress' })}
                      >
                        Start Now
                      </GameButton>
                    )}
                    <GameButton
                      size="xs"
                      tone="emerald"
                      onClick={() => void updateUpgradeItem(u.id, { status: 'completed' })}
                    >
                      Mark Completed (Logs to Memory on Sync)
                    </GameButton>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </GamePanel>

      {/* Generated Economy Output */}
      {plan && (
        <div className="space-y-6">
          {plan.warnings.length > 0 && (
            <GameNotification
              tone={plan.is_provisional ? 'warning' : 'info'}
              title={plan.is_provisional ? 'Provisional Schedule Warnings' : 'Economy Agent Notices'}
              message={plan.warnings.join(' · ')}
            />
          )}

          {/* Non-overlapping Builder Schedule */}
          <StonePanel
            title="Non-Overlapping Builder Schedule"
            subtitle={plan.economy_summary}
            badge={
              <StatusBadge tone={plan.is_provisional ? 'amber' : 'green'}>
                {plan.is_provisional ? 'PROVISIONAL TIMINGS' : 'VERIFIED TIMINGS'}
              </StatusBadge>
            }
            headerRight={
              <div className="flex flex-wrap gap-1.5">
                <GameButton
                  size="xs"
                  tone="stone"
                  icon={<Download className="h-3 w-3" />}
                  onClick={() =>
                    downloadTextFile(
                      serializeUpgradePlanToCsv(profile, plan, upgrades),
                      `clashmind-economy-schedule-th${profile.town_hall}.csv`,
                      'text/csv'
                    )
                  }
                >
                  Export Plan CSV
                </GameButton>
                <GameButton
                  size="xs"
                  tone="stone"
                  icon={<Download className="h-3 w-3" />}
                  onClick={() =>
                    downloadTextFile(
                      JSON.stringify({ profile, plan, upgrades }, null, 2),
                      `clashmind-economy-schedule-th${profile.town_hall}.json`,
                      'application/json'
                    )
                  }
                >
                  Export Plan JSON
                </GameButton>
              </div>
            }
          >
            <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
              {plan.builder_schedule.map((slot) => (
                <div
                  key={slot.builder_slot}
                  className="rounded-xl border border-amber-500/30 bg-black/35 p-3.5 text-xs"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-game-display font-bold text-amber-200">
                      Builder Slot #{slot.builder_slot}
                    </span>
                    <StatusBadge tone={slot.is_provisional ? 'amber' : 'green'}>
                      Next Free: {slot.idle_until_hour.toFixed(1)}h
                    </StatusBadge>
                  </div>
                  <div className="mt-1.5 text-[11px] text-slate-300">
                    Active: {slot.current_task ?? 'Idle'}
                    {slot.current_remaining_hours !== null ? ` (${slot.current_remaining_hours}h left)` : ''}
                  </div>
                  {slot.assigned_upgrades.length > 0 ? (
                    <ul className="mt-2 space-y-1 border-t border-slate-700/60 pt-2">
                      {slot.assigned_upgrades.map((a) => (
                        <li key={a.upgrade_id} className="font-mono text-[11px] text-emerald-200">
                          {a.start_hour}h → {a.end_hour !== null ? `${a.end_hour}h` : 'prov.'}: {a.name}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="mt-2 text-[11px] text-slate-400">{slot.note}</p>
                  )}
                </div>
              ))}
            </div>
          </StonePanel>

          {/* Lab, Hero War Check & Owned Magic Items */}
          <div className="grid gap-6 lg:grid-cols-3">
            <ParchmentPanel title={`Laboratory Priorities (${plan.lab_recommendations.length})`}>
              {plan.lab_recommendations.length === 0 ? (
                <p className="text-xs text-[#5d4021]">No Lab items queued yet.</p>
              ) : (
                <div className="space-y-2">
                  {plan.lab_recommendations.map((lab, idx) => (
                    <div key={`${lab.upgrade_name}-${idx}`} className="rounded-lg border border-[#a97f3c]/40 bg-white/60 p-2.5 text-xs">
                      <div className="flex items-center justify-between font-bold text-[#38230e]">
                        <span>{lab.upgrade_name}</span>
                        <span className="font-mono text-[10px] uppercase text-[#6d4b23]">{lab.priority}</span>
                      </div>
                      <p className="mt-1 text-[11px] text-[#55381b]">{lab.rationale}</p>
                    </div>
                  ))}
                </div>
              )}
            </ParchmentPanel>

            <ParchmentPanel title={`Hero Progression & War Check (${plan.hero_recommendations.length})`} badge={<Swords className="h-4 w-4 text-[#6d4b23]" />}>
              {plan.hero_recommendations.length === 0 ? (
                <p className="text-xs text-[#5d4021]">No Hero levels entered yet.</p>
              ) : (
                <div className="space-y-2">
                  {plan.hero_recommendations.map((h) => (
                    <div key={h.hero_name} className="rounded-lg border border-[#a97f3c]/40 bg-white/60 p-2.5 text-xs">
                      <div className="flex items-center justify-between font-bold text-[#38230e]">
                        <span>{h.hero_name} {h.current_level !== null ? `(L${h.current_level})` : ''}</span>
                        <StatusBadge tone={h.war_conflict_risk === 'high' ? 'red' : h.war_conflict_risk === 'moderate' ? 'amber' : 'green'}>
                          Risk: {h.war_conflict_risk}
                        </StatusBadge>
                      </div>
                      <div className="mt-0.5 font-mono text-[11px] text-[#4b3116]">{h.action}</div>
                      <p className="mt-1 text-[11px] text-[#5e4021]">{h.rationale}</p>
                    </div>
                  ))}
                </div>
              )}
            </ParchmentPanel>

            <ParchmentPanel title={`Owned Magic Items (${plan.magic_item_recommendations.length})`} badge={<Sparkles className="h-4 w-4 text-[#6d4b23]" />}>
              {plan.magic_item_recommendations.length === 0 ? (
                <p className="text-xs text-[#5d4021]">
                  No owned Magic Items (&gt; 0) entered. Unowned Magic Items are strictly never recommended.
                </p>
              ) : (
                <div className="space-y-2">
                  {plan.magic_item_recommendations.map((m) => (
                    <div key={m.item_name} className="rounded-lg border border-[#a97f3c]/40 bg-white/60 p-2.5 text-xs">
                      <div className="flex items-center justify-between font-bold text-[#38230e]">
                        <span>{m.item_name} (x{m.owned_count})</span>
                        <StatusBadge tone={m.verdict === 'USE_NOW' ? 'green' : 'amber'}>{m.verdict}</StatusBadge>
                      </div>
                      {m.target_upgrade && (
                        <div className="mt-0.5 font-mono text-[11px] text-[#4b3116]">Target: {m.target_upgrade}</div>
                      )}
                      <p className="mt-1 text-[11px] text-[#5e4021]">{m.opportunity_cost_note}</p>
                    </div>
                  ))}
                </div>
              )}
            </ParchmentPanel>
          </div>
        </div>
      )}
    </div>
  );
}
