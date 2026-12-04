import { Loader2 } from 'lucide-react';
import type { ButtonHTMLAttributes, ReactNode } from 'react';

export type GameButtonTone = 'gold' | 'emerald' | 'crimson' | 'royal' | 'arcane' | 'stone';

interface GameButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  tone?: GameButtonTone;
  size?: 'xs' | 'sm' | 'md' | 'lg';
  loading?: boolean;
  icon?: ReactNode;
  children: ReactNode;
}

const TONE_CLASSES: Record<GameButtonTone, string> = {
  gold: 'border-[#ffd97d]/80 bg-gradient-to-b from-[#f6c453] via-[#dca027] to-[#b1750f] text-[#221504] shadow-[0_4px_0_#764b06,0_8px_16px_rgba(0,0,0,0.4)] hover:brightness-110 active:shadow-[0_1px_0_#764b06] active:translate-y-[3px]',
  emerald:
    'border-[#86efac]/60 bg-gradient-to-b from-[#2e9e54] via-[#1f7d3e] to-[#155a2c] text-emerald-50 shadow-[0_4px_0_#0d3b1c,0_8px_16px_rgba(0,0,0,0.4)] hover:brightness-110 active:shadow-[0_1px_0_#0d3b1c] active:translate-y-[3px]',
  crimson:
    'border-[#fda4af]/60 bg-gradient-to-b from-[#dc3d4b] via-[#b82534] to-[#871722] text-rose-50 shadow-[0_4px_0_#520b12,0_8px_16px_rgba(0,0,0,0.4)] hover:brightness-110 active:shadow-[0_1px_0_#520b12] active:translate-y-[3px]',
  royal:
    'border-[#7dd3fc]/60 bg-gradient-to-b from-[#2c88cc] via-[#1d66a3] to-[#144777] text-sky-50 shadow-[0_4px_0_#0b2c4c,0_8px_16px_rgba(0,0,0,0.4)] hover:brightness-110 active:shadow-[0_1px_0_#0b2c4c] active:translate-y-[3px]',
  arcane:
    'border-[#d8b4fe]/60 bg-gradient-to-b from-[#8b5cf6] via-[#6d3bd9] to-[#4c24a3] text-purple-50 shadow-[0_4px_0_#2e136b,0_8px_16px_rgba(0,0,0,0.4)] hover:brightness-110 active:shadow-[0_1px_0_#2e136b] active:translate-y-[3px]',
  stone:
    'border-[#94a3b8]/45 bg-gradient-to-b from-[#3d4957] via-[#2c3540] to-[#1e252e] text-slate-100 shadow-[0_4px_0_#11161c,0_6px_12px_rgba(0,0,0,0.35)] hover:brightness-115 active:shadow-[0_1px_0_#11161c] active:translate-y-[3px]',
};

const SIZE_CLASSES: Record<NonNullable<GameButtonProps['size']>, string> = {
  xs: 'px-2.5 py-1 text-[11px] rounded-md',
  sm: 'px-3 py-1.5 text-xs rounded-md',
  md: 'px-4 py-2 text-xs rounded-lg',
  lg: 'px-6 py-3 text-sm rounded-xl',
};

export function GameButton({
  tone = 'emerald',
  size = 'md',
  loading = false,
  disabled,
  icon,
  children,
  className = '',
  type = 'button',
  ...rest
}: GameButtonProps) {
  return (
    <button
      type={type}
      disabled={disabled || loading}
      className={`inline-flex items-center justify-center gap-2 border-2 font-semibold tracking-wide transition-all duration-150 select-none focus:ring-2 focus:ring-amber-400/60 focus:outline-none disabled:cursor-not-allowed disabled:opacity-50 disabled:shadow-none ${TONE_CLASSES[tone]} ${SIZE_CLASSES[size]} ${className}`}
      {...rest}
    >
      {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : icon}
      <span>{children}</span>
    </button>
  );
}

export function GoldButton(props: Omit<GameButtonProps, 'tone'>) {
  return <GameButton tone="gold" {...props} />;
}
