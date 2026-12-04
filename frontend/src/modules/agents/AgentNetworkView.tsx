import type { AgentRuntimeState } from './agentRoster';
import { AgentCard } from './AgentCard';

interface AgentNetworkViewProps {
  chief: AgentRuntimeState;
  agents: AgentRuntimeState[];
  onSelectAgent: (agent: AgentRuntimeState) => void;
}

export function AgentNetworkView({
  chief,
  agents,
  onSelectAgent,
}: AgentNetworkViewProps) {
  const lieutenants = agents.filter((a) => !a.profile.isChief);
  const leftWing = lieutenants.filter((a) => a.profile.moduleId === 'module_1' || a.profile.moduleId === 'module_3');
  const rightWing = lieutenants.filter((a) => a.profile.moduleId === 'module_2');

  return (
    <div className="space-y-5">
      {/* Chief Reviewer Sovereign Centerpiece */}
      <div className="mx-auto max-w-2xl">
        <AgentCard agent={chief} featured onSelect={onSelectAgent} />
      </div>

      {/* Command Conduit Divider */}
      <div className="flex items-center justify-center gap-2 text-[11px] font-mono text-amber-300/75 uppercase">
        <span className="h-px flex-1 bg-gradient-to-r from-transparent via-amber-500/45 to-amber-400/70" />
        <span>Command Link Across All Three War Modules</span>
        <span className="h-px flex-1 bg-gradient-to-l from-transparent via-amber-500/45 to-amber-400/70" />
      </div>

      {/* Remaining 8 Lieutenants organized cleanly by Wing */}
      <div className="grid gap-5 lg:grid-cols-2">
        <div className="space-y-3">
          <div className="font-game-display text-xs font-bold text-sky-300 uppercase">
            War Allocation &amp; Citadel Command Wing (Modules 1 &amp; 3)
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            {leftWing.map((ag) => (
              <AgentCard key={ag.profile.id} agent={ag} onSelect={onSelectAgent} />
            ))}
          </div>
        </div>

        <div className="space-y-3">
          <div className="font-game-display text-xs font-bold text-purple-300 uppercase">
            Visual Counterfactual Attack Wing (Module 2)
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            {rightWing.map((ag) => (
              <AgentCard key={ag.profile.id} agent={ag} onSelect={onSelectAgent} />
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
