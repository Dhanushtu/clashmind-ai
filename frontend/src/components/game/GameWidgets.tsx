import { AlertTriangle, CheckCircle2, Info, Sparkles } from 'lucide-react';
import type { ReactNode } from 'react';
import { GameButton } from './GameButton';

interface ResourceIndicatorProps {
  label: string;
  value: string | number;
  icon: ReactNode;
  tone?: 'gold' | 'emerald' | 'crimson' | 'royal' | 'arcane';
  subtext?: string;
}

const RES_COLORS: Record<NonNullable<ResourceIndicatorProps['tone']>, string> = {
  gold: 'border-amber-500/45 bg-[#201809]/90 text-amber-200',
  emerald: 'border-emerald-500/45 bg-[#0c2216]/90 text-emerald-200',
  crimson: 'border-rose-500/45 bg-[#260e14]/90 text-rose-200',
  royal: 'border-sky-500/45 bg-[#0c1e2e]/90 text-sky-200',
  arcane: 'border-purple-500/45 bg-[#1b102d]/90 text-purple-200',
};

export function ResourceIndicator({
  label,
  value,
  icon,
  tone = 'gold',
  subtext,
}: ResourceIndicatorProps) {
  return (
    <div
      className={`flex items-center gap-2.5 rounded-xl border-2 px-3 py-2 shadow-[inset_0_1px_0_rgba(255,255,255,0.08)] ${RES_COLORS[tone]}`}
    >
      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-white/15 bg-black/30">
        {icon}
      </div>
      <div className="min-w-0">
        <div className="font-mono text-[10px] tracking-wider uppercase opacity-75">{label}</div>
        <div className="font-mono text-sm font-bold tabular-nums">{value}</div>
        {subtext && <div className="truncate text-[10px] opacity-70">{subtext}</div>}
      </div>
    </div>
  );
}

interface MissionCardProps {
  title: string;
  description: string;
  statusLabel: string;
  progressPct?: number;
  tone?: 'gold' | 'emerald' | 'royal' | 'arcane';
  actionLabel: string;
  onAction: () => void;
  icon?: ReactNode;
}

export function MissionCard({
  title,
  description,
  statusLabel,
  progressPct,
  tone = 'emerald',
  actionLabel,
  onAction,
  icon,
}: MissionCardProps) {
  return (
    <div className="game-panel-stone flex flex-col justify-between gap-3 rounded-xl p-4 transition-transform duration-150 hover:-translate-y-0.5">
      <div className="space-y-2">
        <div className="flex items-start justify-between gap-2">
          <div className="flex items-center gap-2">
            {icon && <span className="text-amber-300">{icon}</span>}
            <h3 className="font-game-display text-sm font-bold text-amber-100">{title}</h3>
          </div>
          <span className="rounded border border-amber-400/35 bg-amber-500/15 px-2 py-0.5 font-mono text-[10px] font-semibold text-amber-200 uppercase">
            {statusLabel}
          </span>
        </div>
        <p className="text-xs leading-relaxed text-slate-300">{description}</p>
        {progressPct !== undefined && (
          <div className="space-y-1 pt-1">
            <div className="h-2 w-full overflow-hidden rounded-full border border-slate-700 bg-black/50">
              <div
                className="h-full rounded-full bg-gradient-to-r from-amber-500 to-emerald-400 transition-all duration-300"
                style={{ width: `${Math.max(0, Math.min(100, progressPct))}%` }}
              />
            </div>
          </div>
        )}
      </div>
      <GameButton tone={tone} size="sm" onClick={onAction} className="w-full">
        {actionLabel}
      </GameButton>
    </div>
  );
}

export function GameTooltip({
  text,
  children,
}: {
  text: string;
  children: ReactNode;
}) {
  return (
    <span className="group relative inline-flex items-center">
      {children}
      <span
        role="tooltip"
        className="pointer-events-none absolute bottom-full left-1/2 z-40 mb-2 hidden w-56 -translate-x-1/2 rounded-lg border border-amber-500/50 bg-[#0b130e] px-2.5 py-1.5 text-[11px] text-amber-100 shadow-xl group-hover:block"
      >
        {text}
      </span>
    </span>
  );
}

export function UpgradeQueueCard({
  name,
  category,
  fromLevel,
  toLevel,
  durationLabel,
  priorityTag,
  resourceNote,
  onRemove,
}: {
  name: string;
  category: string;
  fromLevel: number | null;
  toLevel: number | null;
  durationLabel: string;
  priorityTag: string;
  resourceNote?: string;
  onRemove?: () => void;
}) {
  return (
    <div className="game-panel-stone flex flex-wrap items-center justify-between gap-3 rounded-xl px-4 py-3">
      <div className="space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-game-display text-xs font-bold text-amber-100">{name}</span>
          <span className="rounded border border-emerald-500/40 bg-emerald-500/15 px-1.5 py-0.5 font-mono text-[10px] text-emerald-200 uppercase">
            {category}
          </span>
          <span className="rounded border border-amber-500/40 bg-amber-500/15 px-1.5 py-0.5 font-mono text-[10px] text-amber-200 uppercase">
            {priorityTag}
          </span>
        </div>
        <div className="font-mono text-[11px] text-slate-300">
          {fromLevel !== null && toLevel !== null ? `Lvl ${fromLevel} → Lvl ${toLevel}` : 'Level not specified'} ·{' '}
          Duration: {durationLabel}
          {resourceNote ? ` · ${resourceNote}` : ''}
        </div>
      </div>
      {onRemove && (
        <GameButton tone="crimson" size="xs" onClick={onRemove}>
          Remove
        </GameButton>
      )}
    </div>
  );
}

export function GameNotification({
  tone = 'info',
  title,
  message,
}: {
  tone?: 'info' | 'success' | 'warning' | 'error';
  title: string;
  message: string;
}) {
  const styles = {
    info: 'border-sky-500/45 bg-[#0d1f30]/90 text-sky-100',
    success: 'border-emerald-500/45 bg-[#0f2618]/90 text-emerald-100',
    warning: 'border-amber-500/45 bg-[#291f0a]/90 text-amber-100',
    error: 'border-rose-500/45 bg-[#2a0f15]/90 text-rose-100',
  };
  const icons = {
    info: <Info className="h-4 w-4 text-sky-300" />,
    success: <CheckCircle2 className="h-4 w-4 text-emerald-300" />,
    warning: <AlertTriangle className="h-4 w-4 text-amber-300" />,
    error: <AlertTriangle className="h-4 w-4 text-rose-300" />,
  };

  return (
    <div className={`flex items-start gap-2.5 rounded-xl border-2 px-3.5 py-2.5 text-xs ${styles[tone]}`}>
      <span className="mt-0.5 shrink-0">{icons[tone]}</span>
      <div>
        <div className="flex items-center gap-1 font-semibold">
          <span>{title}</span>
          <Sparkles className="h-3 w-3 opacity-60" />
        </div>
        <p className="mt-0.5 text-[11px] opacity-90">{message}</p>
      </div>
    </div>
  );
}
