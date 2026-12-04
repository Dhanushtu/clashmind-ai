import { Crown } from 'lucide-react';
import { useState } from 'react';
import type { AgentExecutionStatus, AgentStaticProfile } from './agentRoster';

interface AgentPortraitProps {
  profile: AgentStaticProfile;
  status?: AgentExecutionStatus;
  size?: 'sm' | 'md' | 'lg' | 'xl';
  shape?: 'circle' | 'shield';
  className?: string;
}

const SIZE_CLASSES: Record<NonNullable<AgentPortraitProps['size']>, string> = {
  sm: 'h-12 w-12',
  md: 'h-16 w-16',
  lg: 'h-24 w-24',
  xl: 'h-32 w-32',
};

export function AgentPortrait({
  profile,
  status = 'IDLE',
  size = 'md',
  shape = 'circle',
  className = '',
}: AgentPortraitProps) {
  const [imgFailed, setImgFailed] = useState(false);

  const initials = profile.name
    .split(' ')
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  return (
    <div
      className={`relative inline-flex shrink-0 items-center justify-center ${SIZE_CLASSES[size]} ${
        status === 'WORKING' ? 'agent-working-glow' : ''
      } ${className}`}
    >
      <div
        className={`h-full w-full overflow-hidden border-2 bg-[#0c1612] shadow-lg ${profile.frameClass} ${
          shape === 'circle' ? 'rounded-full' : 'rounded-2xl'
        }`}
      >
        {!imgFailed ? (
          <img
            src={profile.portraitPath}
            alt={`${profile.name} — ${profile.archetypeTitle}`}
            onError={() => setImgFailed(true)}
            className="h-full w-full object-cover"
          />
        ) : (
          <div
            className="font-game-display flex h-full w-full items-center justify-center text-sm font-bold text-amber-100"
            style={{ backgroundColor: `${profile.primaryColorHex}22` }}
          >
            {initials}
          </div>
        )}
      </div>

      {profile.isChief && (
        <span
          aria-hidden="true"
          className="absolute -top-2 left-1/2 -translate-x-1/2 rounded-full border border-amber-300 bg-[#3a260a] p-1 text-amber-300 shadow"
        >
          <Crown className="h-3.5 w-3.5" />
        </span>
      )}
    </div>
  );
}

export const CharacterPortrait = AgentPortrait;
