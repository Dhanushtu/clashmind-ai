import {
  AlertCircle,
  Camera,
  Cpu,
  Crown,
  Database,
  FlaskConical,
  Hammer,
  Plus,
  ShieldCheck,
  Swords,
  Target,
  Users,
} from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { useWarRoom } from '../../app/WarRoomContext';
import { GameButton, GoldButton } from '../../components/game/GameButton';
import { GamePanel, ParchmentPanel, StonePanel } from '../../components/game/GamePanels';
import { MissionCard, ResourceIndicator } from '../../components/game/GameWidgets';
import { MetricTile } from '../../components/ui/MetricTile';
import { ProvenanceTag } from '../../components/ui/ProvenanceTag';
import { StatusBadge, solverStatusTone } from '../../components/ui/StatusBadge';
import { AgentActivityPanel } from '../agents/AgentActivityPanel';
import { AgentCommandPanel } from '../agents/AgentCommandPanel';

export function WarCommandCenterView() {
  const {
    health,
    activeWar,
    intelligenceReport,
    latestRun,
    history,
    isMutating,
    createWar,
    loadSyntheticFixture,
    setActiveScreen,
  } = useWarRoom();

  const [warName, setWarName] = useState('');
  const [clanName, setClanName] = useState('Allied Clan');
  const [opponentName, setOpponentName] = useState('Opponent Clan');
  const [teamSize, setTeamSize] = useState(15);
  const [formError, setFormError] = useState<string | null>(null);

  async function handleCreateWar(e: FormEvent) {
    e.preventDefault();
    setFormError(null);
    if (warName.trim().length < 2) {
      setFormError('War name must be at least 2 characters.');
      return;
    }
    try {
      await createWar({
        name: warName.trim(),
        clan_name: clanName.trim() || 'Allied Clan',
        opponent_name: opponentName.trim() || 'Opponent Clan',
        team_size: teamSize,
      });
      setWarName('');
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Unable to create war.');
    }
  }

  const latestSummary = latestRun ?? (history[0] ? history[0] : null);

  return (
    <div className="space-y-6">
      {/* GAME LOBBY HERO — Village Citadel Banner & Enter War Room */}
      <section className="relative overflow-hidden rounded-2xl border-2 border-amber-400/55 bg-gradient-to-br from-[#1b3d24] via-[#11261a] to-[#1a1829] p-6 shadow-[0_14px_40px_rgba(0,0,0,0.55)]">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-16 -right-16 h-64 w-64 rounded-full bg-amber-500/10 blur-3xl"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -bottom-16 left-1/3 h-56 w-56 rounded-full bg-emerald-400/10 blur-3xl"
        />

        <div className="relative flex flex-col justify-between gap-6 xl:flex-row xl:items-center">
          <div className="flex items-start gap-4">
            <img
              src="/assets/clashmind-emblem.png"
              alt="ClashMind AI Citadel Crest"
              className="hidden h-20 w-20 shrink-0 rounded-2xl border-2 border-amber-400/80 bg-black/40 object-cover shadow-xl sm:block"
            />
            <div className="space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge tone="green">
                  SQLite: {health?.database_connected ? 'ONLINE' : 'OFFLINE'}
                </StatusBadge>
                <StatusBadge tone="blue">MODULE 1 // DETERMINISTIC INTELLIGENCE</StatusBadge>
                {activeWar?.is_synthetic_fixture && (
                  <StatusBadge tone="amber">SYNTHETIC TEST FIXTURE</StatusBadge>
                )}
              </div>
              <h2 className="font-game-display text-xl font-black text-amber-100 sm:text-2xl">
                {activeWar
                  ? `${activeWar.clan_name} vs ${activeWar.opponent_name}`
                  : 'Initializing War Citadel...'}
              </h2>
              <p className="max-w-3xl text-xs leading-relaxed text-emerald-100/80">
                {intelligenceReport?.processor_disclosure ??
                  'Deterministic intelligence processing service (non-LLM). Evaluates verified inputs only; never fabricates player capabilities, base layouts, or scores.'}
              </p>
              <p className="font-mono text-[11px] text-amber-300/80">
                Gemini Adapter:{' '}
                {intelligenceReport?.gemini_adapter_status ?? 'not_configured_deterministic_only'}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <GoldButton
              size="md"
              icon={<Swords className="h-4 w-4" />}
              onClick={() => setActiveScreen('optimizer')}
            >
              Open War Optimizer
            </GoldButton>
            <GameButton
              tone="emerald"
              size="md"
              icon={<Camera className="h-4 w-4" />}
              onClick={() => setActiveScreen('visual-war-room')}
            >
              Enter Visual Attack Lab
            </GameButton>
            <GameButton
              tone="stone"
              size="sm"
              loading={isMutating}
              icon={<FlaskConical className="h-4 w-4" />}
              onClick={() => void loadSyntheticFixture()}
            >
              Load Synthetic 5v5 Fixture
            </GameButton>
          </div>
        </div>

        {/* Resource HUD Bar inside Lobby Hero */}
        <div className="relative mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <ResourceIndicator
            label="Allied War Force"
            value={`${intelligenceReport?.total_players ?? 0} Players`}
            subtext={`${intelligenceReport?.total_remaining_attacks ?? 0} attacks ready`}
            tone="royal"
            icon={<Users className="h-4 w-4" />}
          />
          <ResourceIndicator
            label="Enemy Strongholds"
            value={`${intelligenceReport?.available_targets ?? 0} / ${intelligenceReport?.total_targets ?? 0} Open`}
            subtext={`${intelligenceReport?.total_target_attack_slots ?? 0} attack slots`}
            tone="crimson"
            icon={<Target className="h-4 w-4" />}
          />
          <ResourceIndicator
            label="Pair Verification"
            value={`${intelligenceReport?.assessed_active_pairs ?? 0} / ${intelligenceReport?.total_possible_active_pairs ?? 0}`}
            subtext={`${intelligenceReport?.eligible_active_pairs ?? 0} eligible pairs`}
            tone="gold"
            icon={<ShieldCheck className="h-4 w-4" />}
          />
          <ResourceIndicator
            label="War Capacity Balance"
            value={
              intelligenceReport
                ? `${intelligenceReport.attack_capacity_balance >= 0 ? '+' : ''}${intelligenceReport.attack_capacity_balance}`
                : '0'
            }
            subtext={intelligenceReport?.capacity_status ?? 'awaiting_sync'}
            tone="emerald"
            icon={<Database className="h-4 w-4" />}
          />
        </div>
      </section>

      {/* ACTIVE WAR MISSIONS */}
      <div className="grid gap-4 md:grid-cols-3">
        <MissionCard
          title="Module 1: Global War Allocation"
          description="Verify roster compatibility matrix and compute the optimal attack schedule using Google OR-Tools CP-SAT."
          statusLabel={`${intelligenceReport?.eligible_active_pairs ?? 0} ELIGIBLE`}
          progressPct={intelligenceReport?.assessment_coverage_pct ?? 0}
          tone="gold"
          icon={<Cpu className="h-4 w-4" />}
          actionLabel="Command War Room"
          onAction={() => setActiveScreen('optimizer')}
        />
        <MissionCard
          title="Module 2: Visual Attack Lab"
          description="Ingest an enemy base screenshot or video, map confirmed defenses, challenge traps via Red Team, and build an annotated blueprint."
          statusLabel="LIVE PIPELINE"
          tone="emerald"
          icon={<Camera className="h-4 w-4" />}
          actionLabel="Launch Visual Scout"
          onAction={() => setActiveScreen('visual-war-room')}
        />
        <MissionCard
          title="Module 3: Village & Chief Command"
          description="Plan local builder/lab queues, track your hero goals, record Clan War lessons, and inspect Chief Reviewer readiness."
          statusLabel="LOCAL WORKSPACE"
          tone="arcane"
          icon={<Hammer className="h-4 w-4" />}
          actionLabel="Enter Village Progression"
          onAction={() => setActiveScreen('village-progression')}
        />
      </div>

      {/* NINE-CHARACTER AI AGENT COUNCIL ON LOBBY */}
      <AgentCommandPanel
        title="AI Agent Council — War Citadel High Command"
        subtitle="Chief Reviewer commands all eight specialists. Click any fantasy portrait to inspect real backend execution status and actions."
      />

      {/* KPI Metric Strip + Diagnostics Parchment & Latest Snapshot */}
      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricTile
          label="Allied Roster"
          value={`${intelligenceReport?.total_players ?? 0} Players`}
          sublabel={`${intelligenceReport?.total_remaining_attacks ?? 0} remaining attacks (${intelligenceReport?.active_attackers ?? 0} active)`}
          accent="blue"
          icon={<Users className="h-4 w-4" />}
        />
        <MetricTile
          label="Enemy Targets"
          value={`${intelligenceReport?.available_targets ?? 0} / ${intelligenceReport?.total_targets ?? 0}`}
          sublabel={`${intelligenceReport?.total_target_attack_slots ?? 0} available target attack slots`}
          accent="slate"
          icon={<Target className="h-4 w-4" />}
        />
        <MetricTile
          label="Assessment Coverage"
          value={`${intelligenceReport?.assessment_coverage_pct ?? 0}%`}
          sublabel={`${intelligenceReport?.eligible_active_pairs ?? 0} eligible / ${intelligenceReport?.assessed_active_pairs ?? 0} assessed of ${intelligenceReport?.total_possible_active_pairs ?? 0} pairs`}
          accent={
            (intelligenceReport?.assessment_coverage_pct ?? 0) >= 80
              ? 'green'
              : (intelligenceReport?.assessment_coverage_pct ?? 0) > 0
                ? 'amber'
                : 'slate'
          }
          icon={<ShieldCheck className="h-4 w-4" />}
        />
        <MetricTile
          label="Capacity Balance"
          value={
            intelligenceReport
              ? `${intelligenceReport.attack_capacity_balance >= 0 ? '+' : ''}${intelligenceReport.attack_capacity_balance}`
              : '0'
          }
          sublabel={`Status: ${intelligenceReport?.capacity_status ?? 'empty_roster'}`}
          accent={
            intelligenceReport?.capacity_status === 'attack_deficit'
              ? 'amber'
              : intelligenceReport?.capacity_status === 'attack_surplus' ||
                  intelligenceReport?.capacity_status === 'balanced'
                ? 'green'
                : 'slate'
          }
          icon={<Database className="h-4 w-4" />}
        />
      </section>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <div className="space-y-6 xl:col-span-2">
          <ParchmentPanel
            title="Intelligence Diagnostics & Missing Information"
            subtitle="Deterministic non-LLM data verification scroll"
            headerRight={
              <span className="font-mono text-xs font-bold text-[#61421e]">
                {intelligenceReport?.missing_information_flags?.length ?? 0} flagged gap(s)
              </span>
            }
          >
            {!intelligenceReport ? (
              <div className="rounded-lg border border-rose-700/35 bg-rose-100/80 px-3 py-2.5 text-xs text-rose-950">
                Intelligence report unavailable — connect and sync with backend to inspect war readiness.
              </div>
            ) : (intelligenceReport.missing_information_flags?.length ?? 0) > 0 ? (
              <ul className="space-y-2">
                {intelligenceReport.missing_information_flags.map((flag, idx) => (
                  <li
                    key={idx}
                    className="flex items-start gap-2.5 rounded-lg border border-amber-700/35 bg-amber-100/80 px-3 py-2 text-xs text-amber-950"
                  >
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
                    <span>{flag}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <div className="rounded-lg border border-emerald-700/35 bg-emerald-100/80 px-3 py-2.5 text-xs text-emerald-950">
                All active player-target pairs have verified assessments and positive capacity balance.
              </div>
            )}

            <div className="mt-4 space-y-2">
              <div className="font-mono text-[11px] font-bold tracking-wider text-[#5b3d1e] uppercase">
                Data Provenance Classification
              </div>
              {(intelligenceReport?.provenance_notes ?? []).map((note, idx) => (
                <div
                  key={idx}
                  className="flex flex-col gap-1.5 rounded-lg border border-[#a97f3c]/40 bg-white/55 p-3 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="space-y-0.5">
                    <div className="text-xs font-semibold text-[#2d1d0e]">{note.label}</div>
                    <div className="text-xs text-[#5d4022]">{note.detail}</div>
                  </div>
                  <ProvenanceTag kind={note.category} />
                </div>
              ))}
            </div>

            <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="rounded-lg border border-[#a97f3c]/45 bg-white/50 p-3">
                <div className="mb-2 flex items-center justify-between">
                  <span className="font-mono text-[11px] font-bold text-[#52371b] uppercase">
                    Player Readiness
                  </span>
                  <button
                    type="button"
                    onClick={() => setActiveScreen('players')}
                    className="font-mono text-[11px] font-semibold text-[#1d5f94] hover:underline"
                  >
                    Manage
                  </button>
                </div>
                {intelligenceReport && intelligenceReport.player_summaries.length > 0 ? (
                  <div className="space-y-1.5">
                    {intelligenceReport.player_summaries.map((p) => (
                      <div
                        key={p.player_id}
                        className="flex items-center justify-between rounded border border-[#a97f3c]/30 bg-white/60 px-2.5 py-1.5 text-xs text-[#2b1c0e]"
                      >
                        <span className="truncate font-semibold">
                          {p.player_name} <span className="font-mono opacity-70">TH{p.town_hall}</span>
                        </span>
                        <span className="font-mono text-[11px] opacity-80">
                          {p.remaining_attacks} atk · {p.eligible_target_count} elig
                        </span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-[#61421e]">No players added yet.</p>
                )}
              </div>

              <div className="rounded-lg border border-[#a97f3c]/45 bg-white/50 p-3">
                <div className="mb-2 flex items-center justify-between">
                  <span className="font-mono text-[11px] font-bold text-[#52371b] uppercase">
                    Target Readiness
                  </span>
                  <button
                    type="button"
                    onClick={() => setActiveScreen('targets')}
                    className="font-mono text-[11px] font-semibold text-[#1d5f94] hover:underline"
                  >
                    Manage
                  </button>
                </div>
                {intelligenceReport && intelligenceReport.target_summaries.length > 0 ? (
                  <div className="space-y-1.5">
                    {intelligenceReport.target_summaries.map((t) => (
                      <div
                        key={t.enemy_target_id}
                        className="flex items-center justify-between rounded border border-[#a97f3c]/30 bg-white/60 px-2.5 py-1.5 text-xs text-[#2b1c0e]"
                      >
                        <span className="truncate font-semibold">
                          #{t.map_position} {t.target_name}{' '}
                          <span className="font-mono opacity-70">TH{t.town_hall}</span>
                        </span>
                        <StatusBadge tone={t.is_available ? 'blue' : 'slate'}>
                          {t.is_available ? `${t.eligible_player_count} elig` : 'CLOSED'}
                        </StatusBadge>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-[#61421e]">No enemy targets added yet.</p>
                )}
              </div>
            </div>
          </ParchmentPanel>

          <AgentActivityPanel />
        </div>

        {/* Right Column: Latest Optimizer Snapshot + Create Fresh War */}
        <div className="space-y-6">
          <StonePanel
            title="Latest Optimization Snapshot"
            badge={<Crown className="h-4 w-4 text-amber-300" />}
          >
            {latestSummary ? (
              <div className="space-y-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="text-slate-300">Solver Status</span>
                  <StatusBadge tone={solverStatusTone(latestSummary.solver_status)}>
                    {latestSummary.solver_status}
                  </StatusBadge>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-slate-300">OR-Tools Total Utility</span>
                  <span className="font-mono font-bold text-emerald-300">
                    {latestSummary.total_utility.toFixed(2)}
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-slate-300">Assignments Placed</span>
                  <span className="font-mono text-amber-100">{latestSummary.assignment_count}</span>
                </div>
                <GameButton
                  tone="royal"
                  size="sm"
                  className="mt-2 w-full"
                  onClick={() => setActiveScreen('results')}
                >
                  Inspect Explainable Results
                </GameButton>
              </div>
            ) : (
              <p className="text-xs text-slate-300">
                No optimization runs recorded for this war yet. Populate roster &amp; assessments, then run OR-Tools.
              </p>
            )}
          </StonePanel>

          <GamePanel title="Create Fresh War Workspace">
            <form onSubmit={(e) => void handleCreateWar(e)} className="space-y-3">
              <div>
                <label className="mb-1 block font-mono text-[11px] text-amber-200/85" htmlFor="new-war-name">
                  War Name *
                </label>
                <input
                  id="new-war-name"
                  type="text"
                  required
                  value={warName}
                  onChange={(e) => setWarName(e.target.value)}
                  placeholder="e.g. CWL Round 3 vs Obsidian"
                  className="w-full rounded-lg border-2 border-amber-600/35 bg-black/40 px-3 py-2 text-xs text-amber-50 focus:border-amber-400 focus:outline-none"
                />
              </div>
              <div className="grid grid-cols-2 gap-2.5">
                <div>
                  <label className="mb-1 block font-mono text-[11px] text-amber-200/85" htmlFor="new-clan-name">
                    Allied Clan
                  </label>
                  <input
                    id="new-clan-name"
                    type="text"
                    value={clanName}
                    onChange={(e) => setClanName(e.target.value)}
                    className="w-full rounded-lg border-2 border-amber-600/35 bg-black/40 px-3 py-2 text-xs text-amber-50 focus:border-amber-400 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="mb-1 block font-mono text-[11px] text-amber-200/85" htmlFor="new-opponent-name">
                    Opponent
                  </label>
                  <input
                    id="new-opponent-name"
                    type="text"
                    value={opponentName}
                    onChange={(e) => setOpponentName(e.target.value)}
                    className="w-full rounded-lg border-2 border-amber-600/35 bg-black/40 px-3 py-2 text-xs text-amber-50 focus:border-amber-400 focus:outline-none"
                  />
                </div>
              </div>
              <div>
                <label className="mb-1 block font-mono text-[11px] text-amber-200/85" htmlFor="new-team-size">
                  Team Size (5-50)
                </label>
                <input
                  id="new-team-size"
                  type="number"
                  min={5}
                  max={50}
                  value={teamSize}
                  onChange={(e) => setTeamSize(Number(e.target.value))}
                  className="w-full rounded-lg border-2 border-amber-600/35 bg-black/40 px-3 py-2 font-mono text-xs text-amber-50 focus:border-amber-400 focus:outline-none"
                />
              </div>
              {formError && <p className="text-xs text-rose-400">{formError}</p>}
              <GoldButton
                type="submit"
                size="sm"
                loading={isMutating}
                icon={<Plus className="h-3.5 w-3.5" />}
                className="w-full"
              >
                Create War Context
              </GoldButton>
            </form>
          </GamePanel>
        </div>
      </div>
    </div>
  );
}
