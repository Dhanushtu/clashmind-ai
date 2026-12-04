import type { ReactNode } from 'react';

type BadgeTone = 'blue' | 'green' | 'amber' | 'red' | 'slate';

interface StatusBadgeProps {
  tone?: BadgeTone;
  children: ReactNode;
  className?: string;
}

const TONE_CLASSES: Record<BadgeTone, string> = {
  blue: 'border-sky-500/40 bg-sky-500/10 text-sky-300',
  green: 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300',
  amber: 'border-amber-500/40 bg-amber-500/10 text-amber-300',
  red: 'border-rose-500/40 bg-rose-500/10 text-rose-300',
  slate: 'border-slate-600/60 bg-slate-800/70 text-slate-300',
};

export function StatusBadge({ tone = 'slate', children, className = '' }: StatusBadgeProps) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded border px-2 py-0.5 font-mono text-[11px] font-medium tracking-wide uppercase ${TONE_CLASSES[tone]} ${className}`}
    >
      {children}
    </span>
  );
}

export function solverStatusTone(status: string): BadgeTone {
  switch (status) {
    case 'OPTIMAL':
      return 'green';
    case 'FEASIBLE':
      return 'blue';
    case 'NO_ELIGIBLE_ASSIGNMENTS':
    case 'UNKNOWN':
      return 'amber';
    case 'INFEASIBLE':
    case 'MODEL_INVALID':
    case 'ERROR':
      return 'red';
    default:
      return 'slate';
  }
}
