import { Activity, AlertOctagon, CheckCircle2, Clock, CloudOff } from 'lucide-react';
import type { AgentExecutionStatus } from './agentRoster';

const STATUS_STYLES: Record<
  AgentExecutionStatus,
  { bg: string; label: string; dot: string }
> = {
  IDLE: {
    bg: 'border-slate-500/45 bg-slate-800/80 text-slate-200',
    label: 'IDLE',
    dot: 'bg-slate-400',
  },
  WORKING: {
    bg: 'border-amber-400/70 bg-amber-500/20 text-amber-200',
    label: 'WORKING',
    dot: 'bg-amber-400 animate-ping',
  },
  COMPLETED: {
    bg: 'border-emerald-400/60 bg-emerald-500/20 text-emerald-200',
    label: 'COMPLETED',
    dot: 'bg-emerald-400',
  },
  ERROR: {
    bg: 'border-rose-400/70 bg-rose-500/20 text-rose-200',
    label: 'ERROR',
    dot: 'bg-rose-400',
  },
  UNAVAILABLE: {
    bg: 'border-stone-500/50 bg-stone-900/80 text-stone-300',
    label: 'UNAVAILABLE',
    dot: 'bg-stone-500',
  },
};

export function AgentStatusIndicator({
  status,
  compact = false,
}: {
  status: AgentExecutionStatus;
  compact?: boolean;
}) {
  const cfg = STATUS_STYLES[status];
  const Icon =
    status === 'WORKING'
      ? Activity
      : status === 'COMPLETED'
        ? CheckCircle2
        : status === 'ERROR'
          ? AlertOctagon
          : status === 'UNAVAILABLE'
            ? CloudOff
            : Clock;

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 font-mono text-[10px] font-semibold tracking-wider uppercase ${cfg.bg}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${cfg.dot}`} />
      {!compact && <Icon className="h-3 w-3" />}
      <span>{cfg.label}</span>
    </span>
  );
}

export const AgentStatusBadge = AgentStatusIndicator;
