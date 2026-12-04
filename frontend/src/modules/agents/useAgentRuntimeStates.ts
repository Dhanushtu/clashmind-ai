import { useMemo } from 'react';
import { useWarRoom } from '../../app/WarRoomContext';
import { useVisualLab } from '../attack-lab/VisualLabContext';
import { useModule3 } from '../village-progression/Module3Context';
import {
  AGENT_ROSTER,
  type AgentId,
  type AgentRuntimeState,
  type AgentStaticProfile,
} from './agentRoster';

export function useAgentRuntimeStates(): {
  agents: AgentRuntimeState[];
  byId: Record<AgentId, AgentRuntimeState>;
  chief: AgentRuntimeState;
} {
  const {
    health,
    activeWar,
    intelligenceReport,
    latestRun,
    history,
    moduleStatuses,
    isLoading,
    isOptimizing,
    errorMessage,
  } = useWarRoom();

  const { sessions, sessionDetail, isLabBusy, labError } = useVisualLab();
  const {
    profiles: m3Profiles,
    workspace: m3Workspace,
    isMutating: m3Mutating,
    errorMessage: m3Error,
  } = useModule3();

  return useMemo(() => {
    const dbOnline = Boolean(health?.database_connected);
    const mod3Implemented = Array.isArray(moduleStatuses)
      ? Boolean(moduleStatuses.find((m) => m.module_id === 'module_3')?.implemented)
      : false;
    const latestHistoryRun = Array.isArray(history) && history.length > 0 ? history[0] : null;
    const latestRunSummary = latestRun
      ? {
          id: latestRun.run_id,
          solver_status: latestRun.solver_status,
          total_utility: latestRun.total_utility,
          greedy_utility: latestRun.baseline_comparison.greedy_total_utility,
          created_at: latestRun.created_at,
        }
      : latestHistoryRun
        ? {
            id: latestHistoryRun.id,
            solver_status: latestHistoryRun.solver_status,
            total_utility: latestHistoryRun.total_utility,
            greedy_utility: latestHistoryRun.greedy_total_utility,
            created_at: latestHistoryRun.created_at,
          }
        : null;

    function computeState(profile: AgentStaticProfile): AgentRuntimeState {
      switch (profile.id) {
        case 'intelligence': {
          if (isLoading && !intelligenceReport) {
            return {
              profile,
              status: 'WORKING',
              statusReason: 'Auditing roster, targets & compatibility scores...',
              latestOutput: null,
              lastUpdatedAt: null,
              errorDetail: null,
            };
          }
          if (!dbOnline && !intelligenceReport) {
            return {
              profile,
              status: errorMessage ? 'ERROR' : 'UNAVAILABLE',
              statusReason: errorMessage
                ? 'Backend connection error interrupted War Intelligence sync.'
                : 'Backend War Room offline or unreachable.',
              latestOutput: null,
              lastUpdatedAt: null,
              errorDetail: errorMessage,
            };
          }
          if (intelligenceReport) {
            return {
              profile,
              status: 'COMPLETED',
              statusReason: `Deterministic report verified (${intelligenceReport.assessed_active_pairs}/${intelligenceReport.total_possible_active_pairs} pairs).`,
              latestOutput: `${intelligenceReport.active_attackers} active attackers · ${intelligenceReport.available_targets} open targets · ${intelligenceReport.missing_assessments.length} missing pairs`,
              lastUpdatedAt: intelligenceReport.generated_at ?? activeWar?.updated_at ?? null,
              errorDetail: null,
            };
          }
          return {
            profile,
            status: 'IDLE',
            statusReason: 'Ready to inspect active War telemetry.',
            latestOutput: null,
            lastUpdatedAt: null,
            errorDetail: null,
          };
        }

        case 'war_allocation': {
          if (isOptimizing) {
            return {
              profile,
              status: 'WORKING',
              statusReason: 'Solving binary IP optimization in OR-Tools CP-SAT...',
              latestOutput: null,
              lastUpdatedAt: null,
              errorDetail: null,
            };
          }
          if (!dbOnline && !latestRunSummary) {
            return {
              profile,
              status: 'UNAVAILABLE',
              statusReason: 'Optimizer endpoint unreachable while backend is offline.',
              latestOutput: null,
              lastUpdatedAt: null,
              errorDetail: errorMessage,
            };
          }
          if (latestRunSummary) {
            return {
              profile,
              status: 'COMPLETED',
              statusReason: `Latest OR-Tools solve finished (${latestRunSummary.solver_status}).`,
              latestOutput: `Run #${latestRunSummary.id}: Total utility ${latestRunSummary.total_utility.toFixed(2)} vs Greedy ${latestRunSummary.greedy_utility.toFixed(2)}`,
              lastUpdatedAt: latestRunSummary.created_at,
              errorDetail: null,
            };
          }
          return {
            profile,
            status: 'IDLE',
            statusReason: 'No optimization run executed yet for active war.',
            latestOutput: null,
            lastUpdatedAt: null,
            errorDetail: null,
          };
        }

        case 'scout': {
          if (isLabBusy && sessionDetail?.active_media) {
            return {
              profile,
              status: 'WORKING',
              statusReason: 'Processing visual media or detection telemetry...',
              latestOutput: null,
              lastUpdatedAt: null,
              errorDetail: labError,
            };
          }
          if (labError && !sessionDetail) {
            return {
              profile,
              status: 'ERROR',
              statusReason: 'Visual Lab sync reported an error.',
              latestOutput: null,
              lastUpdatedAt: null,
              errorDetail: labError,
            };
          }
          if (sessionDetail && sessionDetail.detections.length > 0) {
            const confirmed = sessionDetail.detections.filter(
              (d) => d.verification_status === 'confirmed'
            ).length;
            return {
              profile,
              status: 'COMPLETED',
              statusReason: `${confirmed}/${sessionDetail.detections.length} detections verified (${sessionDetail.capabilities.detector_mode}).`,
              latestOutput: `Active session "${sessionDetail.session.title}": ${sessionDetail.threat_map ? `${sessionDetail.threat_map.confirmed_building_count} threat anchors mapped` : 'Threat map pending'}`,
              lastUpdatedAt: sessionDetail.session.updated_at,
              errorDetail: null,
            };
          }
          if (!dbOnline) {
            return {
              profile,
              status: 'UNAVAILABLE',
              statusReason: 'Visual Lab API offline.',
              latestOutput: null,
              lastUpdatedAt: null,
              errorDetail: errorMessage,
            };
          }
          return {
            profile,
            status: 'IDLE',
            statusReason:
              sessions.length > 0
                ? `${sessions.length} visual session(s) available; enter Scout Screen to map buildings.`
                : 'Open Visual War Room to create a session and upload screenshot/video.',
            latestOutput: null,
            lastUpdatedAt: null,
            errorDetail: null,
          };
        }

        case 'battle_tactician': {
          if (sessionDetail && sessionDetail.strategies.length > 0) {
            const first = sessionDetail.strategies[0];
            return {
              profile,
              status: 'COMPLETED',
              statusReason: `${sessionDetail.strategies.length} competing plan(s) compiled (${first.generation_mode}).`,
              latestOutput: `${first.name} (${first.archetype}, entry ${first.entry_point.compass})`,
              lastUpdatedAt: first.created_at,
              errorDetail: null,
            };
          }
          if (!dbOnline) {
            return {
              profile,
              status: 'UNAVAILABLE',
              statusReason: 'Visual Lab backend unavailable.',
              latestOutput: null,
              lastUpdatedAt: null,
              errorDetail: null,
            };
          }
          return {
            profile,
            status: 'IDLE',
            statusReason: sessionDetail
              ? 'Configure Army & generate competing attack plans.'
              : 'Enter Visual Attack Lab to initialize a strategy session.',
            latestOutput: null,
            lastUpdatedAt: null,
            errorDetail: null,
          };
        }

        case 'red_team': {
          if (sessionDetail && sessionDetail.red_team_findings.length > 0) {
            const critCount = sessionDetail.red_team_findings.filter(
              (f) => f.severity === 'critical' || f.severity === 'high'
            ).length;
            return {
              profile,
              status: 'COMPLETED',
              statusReason: `${sessionDetail.red_team_findings.length} challenge finding(s) logged (${critCount} high/critical).`,
              latestOutput: sessionDetail.red_team_findings[0].risk_explanation,
              lastUpdatedAt: sessionDetail.red_team_findings[0].created_at,
              errorDetail: null,
            };
          }
          if (!dbOnline) {
            return {
              profile,
              status: 'UNAVAILABLE',
              statusReason: 'Visual Lab backend unavailable.',
              latestOutput: null,
              lastUpdatedAt: null,
              errorDetail: null,
            };
          }
          return {
            profile,
            status: 'IDLE',
            statusReason: 'Awaiting Tactical plan in Screen 6 to begin adversarial stress test.',
            latestOutput: null,
            lastUpdatedAt: null,
            errorDetail: null,
          };
        }

        case 'critic': {
          if (sessionDetail && sessionDetail.critic_reviews.length > 0) {
            const rev = sessionDetail.critic_reviews[0];
            return {
              profile,
              status: 'COMPLETED',
              statusReason: `Critic verdict: ${rev.review_status.toUpperCase()} (${rev.contradictions.length} contradictions).`,
              latestOutput: rev.critique_summary,
              lastUpdatedAt: rev.created_at,
              errorDetail: null,
            };
          }
          if (!dbOnline) {
            return {
              profile,
              status: 'UNAVAILABLE',
              statusReason: 'Visual Lab backend unavailable.',
              latestOutput: null,
              lastUpdatedAt: null,
              errorDetail: null,
            };
          }
          return {
            profile,
            status: 'IDLE',
            statusReason: 'Ready to audit Scout + Tactician + Red Team consistency.',
            latestOutput: null,
            lastUpdatedAt: null,
            errorDetail: null,
          };
        }

        case 'economy': {
          if (!mod3Implemented) {
            return {
              profile,
              status: 'UNAVAILABLE',
              statusReason:
                'Module 3 progression backend API is UNAVAILABLE in this environment.',
              latestOutput: null,
              lastUpdatedAt: null,
              errorDetail: null,
            };
          }
          if (m3Mutating) {
            return {
              profile,
              status: 'WORKING',
              statusReason: 'Computing non-overlapping builder, Lab, and 7-day blueprint...',
              latestOutput: m3Workspace?.latest_plan?.economy_summary ?? null,
              lastUpdatedAt: m3Workspace?.latest_plan?.created_at ?? null,
              errorDetail: m3Error,
            };
          }
          if (m3Workspace?.latest_plan) {
            return {
              profile,
              status: 'COMPLETED',
              statusReason: m3Workspace.latest_plan.is_provisional
                ? 'Provisional 7-day Village Progression plan generated (missing timers/costs flagged).'
                : 'Verified 7-day Village Progression blueprint active.',
              latestOutput: m3Workspace.latest_plan.economy_summary,
              lastUpdatedAt: m3Workspace.latest_plan.created_at,
              errorDetail: m3Error,
            };
          }
          return {
            profile,
            status: 'IDLE',
            statusReason:
              m3Profiles.length > 0
                ? `${m3Profiles.length} Village Profile(s) saved; run Economy Planner to generate 7-day blueprint.`
                : 'Module 3 Economy Agent online; create a Village Profile to start scheduling.',
            latestOutput: null,
            lastUpdatedAt: m3Profiles[0]?.updated_at ?? null,
            errorDetail: m3Error,
          };
        }

        case 'memory': {
          if (!mod3Implemented) {
            return {
              profile,
              status: 'UNAVAILABLE',
              statusReason: `Module 3 semantic memory API unavailable; ${history.length} War run(s) & ${sessions.length} Visual session(s) persisted.`,
              latestOutput: null,
              lastUpdatedAt: history[0]?.created_at ?? null,
              errorDetail: null,
            };
          }
          const patterns = m3Workspace?.memory_patterns;
          if (patterns && patterns.total_records > 0) {
            return {
              profile,
              status: 'COMPLETED',
              statusReason: `Indexed ${patterns.total_records} structured memories (${patterns.verified_outcome_count} confirmed outcomes vs ${patterns.ai_proposal_only_count} AI proposals).`,
              latestOutput:
                patterns.inferred_preferred_armies.length > 0
                  ? `Preferred armies: ${patterns.inferred_preferred_armies.join(', ')}`
                  : `${patterns.total_records} records persisted across 9 Memory categories.`,
              lastUpdatedAt: m3Workspace?.memory_records[0]?.updated_at ?? null,
              errorDetail: m3Error,
            };
          }
          return {
            profile,
            status: 'IDLE',
            statusReason:
              'Module 3 Memory Agent online; sync Modules 1, 2 & 3 or record War outcomes across 9 categories.',
            latestOutput:
              history.length > 0 || sessions.length > 0
                ? `${history.length} optimization run(s) & ${sessions.length} visual scan(s) ready to sync.`
                : null,
            lastUpdatedAt: history[0]?.created_at ?? null,
            errorDetail: m3Error,
          };
        }

        case 'chief_reviewer': {
          if (!dbOnline) {
            return {
              profile,
              status: errorMessage ? 'ERROR' : 'UNAVAILABLE',
              statusReason: 'War Room backend is currently offline.',
              latestOutput: null,
              lastUpdatedAt: null,
              errorDetail: errorMessage,
            };
          }
          if (isOptimizing || isLabBusy || isLoading || m3Mutating) {
            return {
              profile,
              status: 'WORKING',
              statusReason: 'Coordinating active backend agent execution across Modules 1–3...',
              latestOutput: null,
              lastUpdatedAt: null,
              errorDetail: null,
            };
          }
          const latestVal = sessionDetail?.validation_reports[0] ?? null;
          const latestChief = m3Workspace?.latest_chief_report ?? null;
          if (latestChief || latestVal || latestHistoryRun || intelligenceReport) {
            const parts: string[] = [];
            if (intelligenceReport) {
              parts.push(
                `Intel ${intelligenceReport.assessed_active_pairs}/${intelligenceReport.total_possible_active_pairs} pairs`
              );
            }
            if (latestHistoryRun) {
              parts.push(`Optimizer ${latestHistoryRun.solver_status}`);
            }
            if (latestVal) {
              parts.push(`Blueprint Validator ${latestVal.status}`);
            }
            if (latestChief) {
              parts.push(`Chief ${latestChief.overall_verdict}`);
            }
            return {
              profile,
              status: 'COMPLETED',
              statusReason: latestChief
                ? latestChief.executive_summary
                : mod3Implemented
                  ? 'Supervising Module 1, Module 2 & Module 3 backend agents.'
                  : 'Supervising Module 1 & Module 2 outputs.',
              latestOutput: parts.join(' · '),
              lastUpdatedAt:
                latestChief?.created_at ??
                latestVal?.created_at ??
                latestHistoryRun?.created_at ??
                null,
              errorDetail: m3Error,
            };
          }
          return {
            profile,
            status: 'IDLE',
            statusReason: 'Council ready in War Citadel.',
            latestOutput: null,
            lastUpdatedAt: null,
            errorDetail: m3Error,
          };
        }
      }
    }

    const agents = AGENT_ROSTER.map(computeState);
    const byId = Object.fromEntries(agents.map((a) => [a.profile.id, a])) as Record<
      AgentId,
      AgentRuntimeState
    >;
    return {
      agents,
      byId,
      chief: byId.chief_reviewer,
    };
  }, [
    activeWar?.updated_at,
    errorMessage,
    health?.database_connected,
    history,
    intelligenceReport,
    isLabBusy,
    isLoading,
    isOptimizing,
    labError,
    latestRun,
    m3Error,
    m3Mutating,
    m3Profiles,
    m3Workspace,
    moduleStatuses,
    sessionDetail,
    sessions.length,
  ]);
}
