import type { AgentRuntimeState } from './agentRoster';
import { AgentPortrait } from './AgentPortrait';
import { AgentStatusIndicator } from './AgentStatusIndicator';

interface AgentCardProps {
  agent: AgentRuntimeState;
  onSelect: (agent: AgentRuntimeState) => void;
  featured?: boolean;
}

export function AgentCard({ agent, onSelect, featured = false }: AgentCardProps) {
  const { profile, status, statusReason, latestOutput } = agent;

  return (
    <button
      type="button"
      onClick={() => onSelect(agent)}
      className={`group relative flex flex-col items-start rounded-2xl border-2 p-4 text-left transition-all duration-150 hover:-translate-y-1 focus:ring-2 focus:ring-amber-400/70 focus:outline-none ${
        featured
          ? 'border-amber-400/80 bg-gradient-to-b from-[#2b1f3a] via-[#1c1629] to-[#11151d] shadow-[0_12px_32px_rgba(245,185,66,0.2)]'
          : 'border-amber-600/35 bg-gradient-to-b from-[#162b1f] to-[#0c1812] shadow-[0_6px_18px_rgba(0,0,0,0.45)] hover:border-amber-400/70'
      }`}
    >
      <div className="flex w-full items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          <AgentPortrait
            profile={profile}
            status={status}
            size={featured ? 'lg' : 'md'}
            shape={featured ? 'shield' : 'circle'}
          />
          <div className="min-w-0">
            <div className="font-mono text-[10px] tracking-wider text-amber-300/85 uppercase">
              {profile.moduleLabel}
            </div>
            <h3 className="font-game-display truncate text-sm font-bold text-amber-50 sm:text-base">
              {profile.name}
            </h3>
            <div className="text-[11px] font-medium text-emerald-200/80">
              {profile.archetypeTitle}
            </div>
          </div>
        </div>
      </div>

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 w-full">
        <AgentStatusIndicator status={status} />
        <span className="font-mono text-[10px] text-amber-300/75 opacity-0 transition group-hover:opacity-100">
          Inspect Dossier →
        </span>
      </div>

      <p className="mt-2.5 line-clamp-2 text-xs leading-relaxed text-slate-300">
        {profile.shortDescription}
      </p>

      <div className="mt-3 w-full rounded-lg border border-white/10 bg-black/35 px-2.5 py-2 text-[11px]">
        <div className="truncate font-mono text-slate-300">{latestOutput ?? statusReason}</div>
      </div>
    </button>
  );
}
