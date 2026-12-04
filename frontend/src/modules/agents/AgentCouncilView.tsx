import { Crown, ShieldCheck } from 'lucide-react';
import { GamePanel } from '../../components/game/GamePanels';
import { MetricTile } from '../../components/ui/MetricTile';
import { AgentActivityPanel } from './AgentActivityPanel';
import { AgentCommandPanel } from './AgentCommandPanel';
import { useAgentRuntimeStates } from './useAgentRuntimeStates';

export function AgentCouncilView() {
  const { agents } = useAgentRuntimeStates();
  const completedCount = agents.filter((a) => a.status === 'COMPLETED').length;
  const workingCount = agents.filter((a) => a.status === 'WORKING').length;
  const unavailableCount = agents.filter((a) => a.status === 'UNAVAILABLE').length;

  return (
    <div className="space-y-6">
      <GamePanel
        title="Grand AI Agent Council"
        subtitle="Nine original War Citadel commanders operating across Module 1 (Optimization), Module 2 (Visual Lab), and Module 3 (Village Progression)."
        badge={
          <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-400/50 bg-amber-500/20 px-2.5 py-0.5 font-mono text-[10px] font-semibold text-amber-200 uppercase">
            <Crown className="h-3 w-3" />
            9 War Commanders
          </span>
        }
      >
        <div className="grid gap-4 sm:grid-cols-4">
          <MetricTile label="Total Agents" value={9} sublabel="Distinct fantasy commanders" accent="amber" />
          <MetricTile
            label="Completed / Ready"
            value={completedCount}
            sublabel="Backend-verified execution"
            accent="green"
          />
          <MetricTile label="Active Working" value={workingCount} sublabel="Running live solver/CV" accent="blue" />
          <MetricTile
            label="Backend Unavailable"
            value={unavailableCount}
            sublabel="Honest Module 3 contract state"
            accent="slate"
            icon={<ShieldCheck className="h-4 w-4 text-slate-400" />}
          />
        </div>
      </GamePanel>

      <AgentCommandPanel
        title="Command Formation — Sovereign Leader & Flanking Wings"
        subtitle="Select any character portrait to open their live status dossier, backend payload summary, and direct module action."
      />

      <AgentActivityPanel />
    </div>
  );
}
