import {
  BookOpen,
  CalendarDays,
  Crown,
  Download,
  Hammer,
  Play,
  ShieldCheck,
  Wrench,
} from 'lucide-react';
import { useState, type KeyboardEvent } from 'react';
import { GameButton, GoldButton } from '../../components/game/GameButton';
import { GamePanel, ParchmentPanel, StonePanel } from '../../components/game/GamePanels';
import { GameNotification } from '../../components/game/GameWidgets';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { downloadTextFile, serializeUpgradePlanToCsv } from '../../utils/exportUtils';
import { AgentPortrait } from '../agents/AgentPortrait';
import { useAgentRuntimeStates } from '../agents/useAgentRuntimeStates';
import { ChiefCommandPanel } from './ChiefCommandPanel';
import { EconomyPlannerPanel } from './EconomyPlannerPanel';
import { MemoryArchivePanel } from './MemoryArchivePanel';
import { useModule3 } from './Module3Context';
import { VillageSetupPanel } from './VillageSetupPanel';

type Module3Tab = 'overview' | 'setup' | 'economy' | 'memory' | 'chief';

export function VillageProgressionView() {
  const {
    profiles,
    activeProfileId,
    setActiveProfileId,
    workspace,
    isLoading,
    isMutating,
    errorMessage,
    runOrchestration,
  } = useModule3();
  const { byId } = useAgentRuntimeStates();
  const [activeTab, setActiveTab] = useState<Module3Tab>('overview');
  const [selectedVisualSessionId, setSelectedVisualSessionId] = useState<number | null>(null);

  const profile = workspace?.profile ?? null;
  const plan = workspace?.latest_plan ?? null;
  const report = workspace?.latest_chief_report ?? null;

  return (
    <div className="space-y-6">
      {/* Module 3 Hero Banner with Real Portraits & Switcher */}
      <GamePanel
        title="Module 3 // Chief Command & Village Progression"
        subtitle="SQLite-persisted Economy Planner, 9-Category Memory Archive, and Cross-Module Chief Reviewer."
        badge={
          profile ? (
            <StatusBadge tone={profile.completeness.is_complete_for_planning ? 'green' : 'amber'}>
              TH{profile.town_hall} · {profile.completeness.completeness_pct}% Ready
            </StatusBadge>
          ) : (
            <StatusBadge tone="blue">CREATE VILLAGE PROFILE</StatusBadge>
          )
        }
        headerRight={
          <div className="flex flex-wrap items-center gap-2">
            {profiles.length > 0 && (
              <select
                aria-label="Active Village Profile"
                value={activeProfileId ?? ''}
                onChange={(e) => setActiveProfileId(e.target.value ? Number(e.target.value) : null)}
                className="rounded-lg border-2 border-amber-500/40 bg-[#121a14] px-3 py-1.5 text-xs text-amber-100"
              >
                {profiles.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.player_name} (TH{p.town_hall})
                  </option>
                ))}
              </select>
            )}
            {profile && (
              <GoldButton
                size="sm"
                loading={isMutating}
                icon={<Play className="h-3.5 w-3.5" />}
                onClick={() => void runOrchestration(selectedVisualSessionId, false)}
              >
                Orchestrate Chief Command
              </GoldButton>
            )}
          </div>
        }
      >
        <div className="grid gap-3 md:grid-cols-3">
          <div className="flex items-center gap-3 rounded-xl border border-amber-500/30 bg-black/35 p-3">
            <AgentPortrait profile={byId.economy.profile} status={byId.economy.status} size="sm" />
            <div className="min-w-0 text-xs">
              <div className="font-game-display font-bold text-amber-100">Economy Agent</div>
              <p className="truncate text-[11px] text-slate-300">{byId.economy.statusReason}</p>
            </div>
          </div>
          <div className="flex items-center gap-3 rounded-xl border border-teal-500/30 bg-black/35 p-3">
            <AgentPortrait profile={byId.memory.profile} status={byId.memory.status} size="sm" />
            <div className="min-w-0 text-xs">
              <div className="font-game-display font-bold text-teal-100">Memory Agent</div>
              <p className="truncate text-[11px] text-slate-300">{byId.memory.statusReason}</p>
            </div>
          </div>
          <div className="flex items-center gap-3 rounded-xl border border-purple-500/30 bg-black/35 p-3">
            <AgentPortrait profile={byId.chief_reviewer.profile} status={byId.chief_reviewer.status} size="sm" />
            <div className="min-w-0 text-xs">
              <div className="font-game-display font-bold text-purple-100">Chief Reviewer</div>
              <p className="truncate text-[11px] text-slate-300">{byId.chief_reviewer.statusReason}</p>
            </div>
          </div>
        </div>

        {/* Sub-navigation tabs with WAI-ARIA keyboard support */}
        <div
          role="tablist"
          aria-label="Village Progression Workspace Sections"
          className="mt-4 flex flex-wrap gap-2 border-t border-amber-500/20 pt-3"
        >
          {(
            [
              { id: 'overview', label: 'Command Overview & 7-Day Plan', icon: <CalendarDays className="h-3.5 w-3.5" /> },
              { id: 'setup', label: 'Village Setup & Inventory', icon: <Wrench className="h-3.5 w-3.5" /> },
              { id: 'economy', label: 'Economy & Builder Queue', icon: <Hammer className="h-3.5 w-3.5" /> },
              { id: 'memory', label: 'Memory Agent (9 Categories)', icon: <BookOpen className="h-3.5 w-3.5" /> },
              { id: 'chief', label: 'Chief Reviewer & Pipeline', icon: <Crown className="h-3.5 w-3.5" /> },
            ] as const
          ).map((tab, idx, allTabs) => {
            const selected = activeTab === tab.id;
            const handleTabKeyDown = (e: KeyboardEvent<HTMLButtonElement>) => {
              let nextIdx = idx;
              if (e.key === 'ArrowRight') nextIdx = (idx + 1) % allTabs.length;
              else if (e.key === 'ArrowLeft') nextIdx = (idx - 1 + allTabs.length) % allTabs.length;
              else if (e.key === 'Home') nextIdx = 0;
              else if (e.key === 'End') nextIdx = allTabs.length - 1;
              else return;
              e.preventDefault();
              const nextTab = allTabs[nextIdx];
              setActiveTab(nextTab.id);
              document.getElementById(`m3-tab-${nextTab.id}`)?.focus();
            };
            return (
              <button
                key={tab.id}
                id={`m3-tab-${tab.id}`}
                role="tab"
                type="button"
                aria-selected={selected}
                aria-controls="m3-active-tabpanel"
                tabIndex={selected ? 0 : -1}
                onKeyDown={handleTabKeyDown}
                onClick={() => setActiveTab(tab.id)}
                className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
                  selected
                    ? 'border-amber-400 bg-amber-500/20 text-amber-100 shadow-inner'
                    : 'border-slate-600/50 bg-black/30 text-slate-300 hover:border-amber-500/40'
                }`}
              >
                {tab.icon}
                {tab.label}
              </button>
            );
          })}
        </div>
      </GamePanel>

      {errorMessage && (
        <GameNotification tone="error" title="Module 3 Backend Alert" message={errorMessage} />
      )}

      {isLoading && !workspace && profiles.length > 0 && (
        <GameNotification tone="info" title="Loading Village Workspace" message="Hydrating persisted SQLite plans, memories, and Chief review..." />
      )}

      {/* If no profile exists yet and user hasn't picked another tab, guide directly into setup */}
      {!profile ? (
        activeTab === 'memory' ? (
          <MemoryArchivePanel
            records={workspace?.memory_records ?? []}
            patterns={
              workspace?.memory_patterns ?? {
                total_records: 0,
                category_counts: {},
                verified_outcome_count: 0,
                ai_proposal_only_count: 0,
                inferred_preferred_armies: [],
                repeated_risk_warnings: [],
                completed_upgrades_count: 0,
                notes: ['Create a Village Profile first or inspect War/Visual Lab synced memories.'],
              }
            }
          />
        ) : (
          <VillageSetupPanel profile={null} />
        )
      ) : (
        <div id="m3-active-tabpanel" role="tabpanel" aria-labelledby={`m3-tab-${activeTab}`}>
          {activeTab === 'overview' && workspace && (
            <div className="space-y-6">
              {/* Chief Verdict Summary Card */}
              <StonePanel
                title={`Village Citadel Overview — ${profile.player_name} (TH${profile.town_hall})`}
                subtitle={`Goal: ${profile.progression_goal} · Builders: ${profile.completeness.available_builders_count}/${profile.builders_total} free · Preferred Army: ${profile.preferred_army ?? 'Not set'}`}
                badge={
                  report ? (
                    <StatusBadge tone={report.overall_verdict === 'CONFLICTS_DETECTED' ? 'red' : report.overall_verdict === 'APPROVED' ? 'green' : 'amber'}>
                      Chief Verdict: {report.overall_verdict}
                    </StatusBadge>
                  ) : (
                    <StatusBadge tone="amber">Run Orchestrate for Chief Verdict</StatusBadge>
                  )
                }
              >
                <div className="grid gap-4 md:grid-cols-3">
                  <div className="rounded-xl border border-amber-500/30 bg-black/35 p-3.5 text-xs">
                    <div className="font-mono text-[10px] text-amber-300 uppercase">Economy Blueprint</div>
                    <p className="mt-1 text-slate-200">
                      {plan ? plan.economy_summary : 'No Economy plan generated yet. Click "Orchestrate Chief Command" above.'}
                    </p>
                  </div>
                  <div className="rounded-xl border border-teal-500/30 bg-black/35 p-3.5 text-xs">
                    <div className="font-mono text-[10px] text-teal-300 uppercase">Memory Archive</div>
                    <p className="mt-1 text-slate-200">
                      {workspace.memory_patterns.total_records} memories indexed · {workspace.memory_patterns.verified_outcome_count} confirmed outcomes · {workspace.memory_patterns.ai_proposal_only_count} AI proposals separated.
                    </p>
                  </div>
                  <div className="rounded-xl border border-purple-500/30 bg-black/35 p-3.5 text-xs">
                    <div className="font-mono text-[10px] text-purple-300 uppercase">Chief Cross-Module Audit</div>
                    <p className="mt-1 text-slate-200">
                      {report ? report.executive_summary : 'Awaiting Chief Reviewer audit across Modules 1, 2, and 3.'}
                    </p>
                  </div>
                </div>
              </StonePanel>

              {/* 7-Day Upgrade Blueprint Timeline */}
              <ParchmentPanel
                title="7-Day Village Progression Blueprint"
                subtitle={
                  plan
                    ? plan.is_provisional
                      ? 'PROVISIONAL: Some upgrade durations, costs, or balances were omitted by user.'
                      : 'Grounded 7-day plan derived from verified timers and non-overlapping builders.'
                    : 'Run Economy Planner or Full Orchestration to materialize Day 1–7 builder and Lab roadmap.'
                }
                badge={<ShieldCheck className="h-4 w-4 text-[#6d4b23]" />}
                headerRight={
                  plan && workspace ? (
                    <div className="flex flex-wrap gap-1.5">
                      <GameButton
                        size="xs"
                        tone="stone"
                        icon={<Download className="h-3 w-3" />}
                        onClick={() =>
                          downloadTextFile(
                            serializeUpgradePlanToCsv(profile, plan, workspace.upgrade_items),
                            `clashmind-upgrade-plan-th${profile.town_hall}.csv`,
                            'text/csv'
                          )
                        }
                      >
                        Export CSV
                      </GameButton>
                      <GameButton
                        size="xs"
                        tone="stone"
                        icon={<Download className="h-3 w-3" />}
                        onClick={() =>
                          downloadTextFile(
                            JSON.stringify({ profile, plan, upgrades: workspace.upgrade_items }, null, 2),
                            `clashmind-upgrade-plan-th${profile.town_hall}.json`,
                            'application/json'
                          )
                        }
                      >
                        Export JSON
                      </GameButton>
                    </div>
                  ) : undefined
                }
              >
                {!plan ? (
                  <p className="text-xs text-[#5d4021]">
                    No 7-day blueprint generated yet for {profile.player_name}. Click &quot;Orchestrate Chief Command&quot; above.
                  </p>
                ) : (
                  <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-4">
                    {plan.seven_day_blueprint.map((day) => (
                      <div
                        key={day.day_number}
                        className="rounded-xl border border-[#a97f3c]/45 bg-white/70 p-3 text-xs text-[#2b1d10]"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-game-display font-bold text-[#3f260f]">
                            Day {day.day_number}
                          </span>
                          <StatusBadge tone={day.is_provisional ? 'amber' : 'green'}>
                            {day.is_provisional ? 'Provisional' : 'Verified'}
                          </StatusBadge>
                        </div>
                        <div className="mt-1 font-semibold text-[#533517]">{day.focus}</div>
                        <ul className="mt-2 space-y-1 text-[11px]">
                          {day.builder_actions.map((act, i) => (
                            <li key={i}>• {act}</li>
                          ))}
                        </ul>
                        <div className="mt-2 border-t border-[#a97f3c]/30 pt-1.5 text-[11px]">
                          <strong>Lab:</strong> {day.lab_action}
                        </div>
                        <div className="mt-0.5 text-[11px] text-[#6d4b23]">
                          {day.resource_expectation}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </ParchmentPanel>
            </div>
          )}

          {activeTab === 'setup' && <VillageSetupPanel profile={profile} />}

          {activeTab === 'economy' && workspace && (
            <EconomyPlannerPanel
              profile={profile}
              upgrades={workspace.upgrade_items}
              plan={workspace.latest_plan}
            />
          )}

          {activeTab === 'memory' && workspace && (
            <MemoryArchivePanel
              records={workspace.memory_records}
              patterns={workspace.memory_patterns}
            />
          )}

          {activeTab === 'chief' && workspace && (
            <ChiefCommandPanel
              report={workspace.latest_chief_report}
              orchestration={workspace.latest_orchestration}
              selectedVisualSessionId={selectedVisualSessionId}
              onSelectVisualSessionId={setSelectedVisualSessionId}
            />
          )}
        </div>
      )}
    </div>
  );
}
