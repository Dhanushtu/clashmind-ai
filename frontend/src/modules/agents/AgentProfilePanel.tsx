import { ArrowRight, CheckCircle2, Clock, AlertTriangle } from 'lucide-react';
import { GameButton } from '../../components/game/GameButton';
import { GameModal } from '../../components/game/GameModal';
import { ParchmentPanel } from '../../components/game/GamePanels';
import type { AgentRuntimeState } from './agentRoster';
import { AgentPortrait } from './AgentPortrait';
import { AgentStatusIndicator } from './AgentStatusIndicator';

interface AgentProfilePanelProps {
  agent: AgentRuntimeState | null;
  onClose: () => void;
  onNavigate: (agent: AgentRuntimeState) => void;
}

export function AgentProfilePanel({ agent, onClose, onNavigate }: AgentProfilePanelProps) {
  if (!agent) return null;
  const { profile, status, statusReason, latestOutput, lastUpdatedAt, errorDetail } = agent;

  return (
    <GameModal
      open={Boolean(agent)}
      onClose={onClose}
      title={`${profile.name} — Character Dossier`}
      subtitle={`${profile.archetypeTitle} · ${profile.moduleLabel}`}
    >
      <div className="space-y-4">
        <div className="flex flex-col items-start gap-4 sm:flex-row sm:items-center">
          <AgentPortrait profile={profile} status={status} size="xl" shape="shield" />
          <div className="space-y-2">
            <AgentStatusIndicator status={status} />
            <p className="text-xs leading-relaxed text-slate-200">{profile.shortDescription}</p>
            {lastUpdatedAt && (
              <div className="flex items-center gap-1.5 font-mono text-[11px] text-amber-200/80">
                <Clock className="h-3.5 w-3.5" />
                Last Activity: {new Date(lastUpdatedAt).toLocaleString()}
              </div>
            )}
          </div>
        </div>

        <ParchmentPanel title="Live Backend Status & Latest Verified Output">
          <div className="space-y-2 text-xs">
            <p className="font-semibold text-[#3d2812]">{statusReason}</p>
            {latestOutput ? (
              <p className="rounded border border-[#a97f3c]/40 bg-white/50 px-3 py-2 font-mono text-[11px] text-[#281b0e]">
                {latestOutput}
              </p>
            ) : (
              <p className="text-[11px] italic text-[#6d4f28]">
                No completed execution payload recorded in current session yet.
              </p>
            )}
            {errorDetail && (
              <div className="flex items-start gap-1.5 rounded border border-rose-700/40 bg-rose-100 px-3 py-2 text-rose-900">
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                <span>{errorDetail}</span>
              </div>
            )}
          </div>
        </ParchmentPanel>

        <div className="rounded-xl border border-amber-500/30 bg-black/30 p-4">
          <h3 className="font-game-display mb-2 text-xs font-bold text-amber-200 uppercase">
            Command Responsibilities
          </h3>
          <ul className="space-y-1.5 text-xs text-slate-200">
            {profile.responsibilities.map((item) => (
              <li key={item} className="flex items-start gap-2">
                <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="flex justify-end gap-2 pt-1">
          <GameButton tone="stone" size="sm" onClick={onClose}>
            Close Dossier
          </GameButton>
          <GameButton
            tone={profile.isChief ? 'gold' : 'emerald'}
            size="sm"
            icon={<ArrowRight className="h-3.5 w-3.5" />}
            onClick={() => {
              onNavigate(agent);
              onClose();
            }}
          >
            {profile.actionLabel}
          </GameButton>
        </div>
      </div>
    </GameModal>
  );
}
