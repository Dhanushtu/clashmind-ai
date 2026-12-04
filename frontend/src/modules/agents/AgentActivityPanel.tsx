import { ScrollText } from 'lucide-react';
import { useWarRoom } from '../../app/WarRoomContext';
import { ParchmentPanel } from '../../components/game/GamePanels';
import { useVisualLab } from '../attack-lab/VisualLabContext';
import { useModule3 } from '../village-progression/Module3Context';

export function AgentActivityPanel() {
  const { intelligenceReport, latestRun, history, errorMessage } = useWarRoom();
  const { sessions, sessionDetail } = useVisualLab();
  const { profiles, workspace } = useModule3();

  const items: Array<{ time: string; actor: string; message: string; badge: string }> = [];

  if (intelligenceReport) {
    items.push({
      time: new Date(intelligenceReport.generated_at).toLocaleTimeString(),
      actor: 'Intelligence Agent',
      message: `Verified ${intelligenceReport.assessed_active_pairs} of ${intelligenceReport.total_possible_active_pairs} active war pairs across ${intelligenceReport.active_attackers} active attackers.`,
      badge: 'MODULE 1',
    });
  }

  const histRun = history[0] ?? null;
  const recentUtility = latestRun
    ? {
        solver: latestRun.solver_status,
        total: latestRun.total_utility,
        greedy: latestRun.baseline_comparison.greedy_total_utility,
        at: latestRun.created_at,
      }
    : histRun
      ? {
          solver: histRun.solver_status,
          total: histRun.total_utility,
          greedy: histRun.greedy_total_utility,
          at: histRun.created_at,
        }
      : null;

  if (recentUtility) {
    items.push({
      time: new Date(recentUtility.at).toLocaleTimeString(),
      actor: 'War Allocation Agent',
      message: `OR-Tools (${recentUtility.solver}) achieved utility ${recentUtility.total.toFixed(2)} vs Greedy ${recentUtility.greedy.toFixed(2)}.`,
      badge: 'MODULE 1',
    });
  }

  if (sessionDetail) {
    items.push({
      time: new Date(sessionDetail.session.updated_at).toLocaleTimeString(),
      actor: 'Scout Agent',
      message: `Session "${sessionDetail.session.title}" holds ${sessionDetail.detections.length} detections and ${sessionDetail.strategies.length} strategy candidate(s).`,
      badge: 'MODULE 2',
    });
  } else if (sessions.length > 0) {
    items.push({
      time: new Date(sessions[0].updated_at).toLocaleTimeString(),
      actor: 'Memory Agent',
      message: `Indexed ${sessions.length} persisted Visual Attack Lab session(s) for active War.`,
      badge: 'ARCHIVE',
    });
  }

  if (workspace?.latest_plan || workspace?.latest_chief_report || profiles.length > 0) {
    const profileName = workspace?.profile.player_name ?? profiles[0]?.player_name ?? 'Village';
    const memCount = workspace?.memory_patterns.total_records ?? 0;
    const verdict = workspace?.latest_chief_report?.overall_verdict ?? 'PENDING_REVIEW';
    items.push({
      time: workspace?.latest_chief_report
        ? new Date(workspace.latest_chief_report.created_at).toLocaleTimeString()
        : 'Synced',
      actor: 'Economy, Memory & Chief Reviewer',
      message: `${profiles.length} Village Profile(s) active (${profileName}) · ${memCount} Memory record(s) indexed · Chief Verdict: ${verdict}.`,
      badge: 'MODULE 3',
    });
  } else {
    items.push({
      time: 'Ready',
      actor: 'Economy, Memory & Chief Reviewer',
      message:
        'Module 3 SQLite backend connected. Create a Village Profile in Village Progression to launch 7-day planning and Chief cross-module review.',
      badge: 'MODULE 3',
    });
  }

  if (errorMessage) {
    items.push({
      time: 'Alert',
      actor: 'War Room Watch',
      message: errorMessage,
      badge: 'ERROR',
    });
  }

  return (
    <ParchmentPanel
      title="Citadel Activity Chronicle"
      subtitle="Real backend executions, session updates, and honest status notices"
      headerRight={<ScrollText className="h-4 w-4 text-[#6d4b23]" />}
    >
      <div className="space-y-2">
        {items.map((item, idx) => (
          <div
            key={`${item.actor}-${idx}`}
            className="flex flex-wrap items-start justify-between gap-2 rounded-lg border border-[#a97f3c]/35 bg-white/45 px-3 py-2 text-xs text-[#2b1d10]"
          >
            <div>
              <span className="font-bold text-[#4a2b0d]">{item.actor}: </span>
              <span>{item.message}</span>
            </div>
            <div className="flex items-center gap-2 font-mono text-[10px] text-[#6d4b23]">
              <span className="rounded border border-[#8e632d]/40 bg-[#e6cf9e] px-1.5 py-0.5 font-semibold">
                {item.badge}
              </span>
              <span>{item.time}</span>
            </div>
          </div>
        ))}
      </div>
    </ParchmentPanel>
  );
}
