import type { ReactNode } from 'react';

interface MetricTileProps {
  label: string;
  value: string | number;
  sublabel?: string;
  accent?: 'blue' | 'green' | 'amber' | 'red' | 'slate';
  icon?: ReactNode;
}

const ACCENT_BORDER: Record<NonNullable<MetricTileProps['accent']>, string> = {
  blue: 'border-sky-400/45 bg-gradient-to-b from-[#132536] to-[#0c1722]',
  green: 'border-emerald-400/45 bg-gradient-to-b from-[#152d1f] to-[#0c1b12]',
  amber: 'border-amber-400/50 bg-gradient-to-b from-[#2b200c] to-[#191206]',
  red: 'border-rose-400/45 bg-gradient-to-b from-[#2c1218] to-[#1a0b0e]',
  slate: 'border-slate-500/45 bg-gradient-to-b from-[#1e262e] to-[#12171d]',
};

const ACCENT_VALUE: Record<NonNullable<MetricTileProps['accent']>, string> = {
  blue: 'text-sky-200',
  green: 'text-emerald-200',
  amber: 'text-amber-200',
  red: 'text-rose-200',
  slate: 'text-amber-50',
};

export function MetricTile({
  label,
  value,
  sublabel,
  accent = 'slate',
  icon,
}: MetricTileProps) {
  return (
    <div
      className={`rounded-xl border-2 p-4 shadow-[inset_0_1px_0_rgba(255,255,255,0.08),0_6px_14px_rgba(0,0,0,0.35)] ${ACCENT_BORDER[accent]}`}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="font-mono text-[11px] tracking-wider text-slate-400 uppercase">
          {label}
        </span>
        {icon && <span className="text-slate-400">{icon}</span>}
      </div>
      <div className={`mt-2 font-mono text-2xl font-semibold tabular-nums ${ACCENT_VALUE[accent]}`}>
        {value}
      </div>
      {sublabel && <p className="mt-1 text-xs text-slate-400">{sublabel}</p>}
    </div>
  );
}
