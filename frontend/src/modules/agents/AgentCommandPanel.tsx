import { Users } from 'lucide-react';
import { useState } from 'react';
import { useWarRoom } from '../../app/WarRoomContext';
import { GamePanel } from '../../components/game/GamePanels';
import { StatusBadge } from '../../components/ui/StatusBadge';
import type { AgentId, AgentRuntimeState } from './agentRoster';
import { AgentCard } from './AgentCard';
import { AgentNetworkView } from './AgentNetworkView';
import { AgentPortrait } from './AgentPortrait';
import { AgentProfilePanel } from './AgentProfilePanel';
import { AgentStatusIndicator } from './AgentStatusIndicator';
import { useAgentRuntimeStates } from './useAgentRuntimeStates';

interface AgentCommandPanelProps {
  title?: string;
  subtitle?: string;
  agentIds?: AgentId[];
  layout?: 'council' | 'strip';
}

export function AgentCommandPanel({
  title = 'AI Agent Council',
  subtitle = 'Click any War Commander to inspect verified outputs, responsibilities, and backend availability.',
  agentIds,
  layout = 'council',
}: AgentCommandPanelProps) {
  const { setActiveScreen } = useWarRoom();
  const { agents, chief } = useAgentRuntimeStates();
  const [selectedAgent, setSelectedAgent] = useState<AgentRuntimeState | null>(null);

  const visibleAgents = agentIds
    ? agents.filter((a) => agentIds.includes(a.profile.id))
    : agents;

  return (
    <>
      <GamePanel
        title={title}
        subtitle={subtitle}
        badge={
          <StatusBadge tone="amber">
            <Users className="h-3 w-3" />
            {visibleAgents.length} Agents
          </StatusBadge>
        }
      >
        {layout === 'strip' ? (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {visibleAgents.map((ag) => (
              <button
                key={ag.profile.id}
                type="button"
                onClick={() => setSelectedAgent(ag)}
                className="flex cursor-pointer items-center gap-3 rounded-xl border border-amber-500/30 bg-black/35 p-3 text-left transition hover:border-amber-400/70"
              >
                <AgentPortrait profile={ag.profile} status={ag.status} size="sm" />
                <div className="min-w-0 flex-1">
                  <div className="font-game-display truncate text-xs font-bold text-amber-100">
                    {ag.profile.name}
                  </div>
                  <div className="mt-1">
                    <AgentStatusIndicator status={ag.status} compact />
                  </div>
                </div>
              </button>
            ))}
          </div>
        ) : agentIds ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {visibleAgents.map((ag) => (
              <AgentCard key={ag.profile.id} agent={ag} onSelect={setSelectedAgent} />
            ))}
          </div>
        ) : (
          <AgentNetworkView
            chief={chief}
            agents={visibleAgents}
            onSelectAgent={setSelectedAgent}
          />
        )}
      </GamePanel>

      <AgentProfilePanel
        agent={selectedAgent}
        onClose={() => setSelectedAgent(null)}
        onNavigate={(ag) => setActiveScreen(ag.profile.primaryScreen)}
      />
    </>
  );
}
