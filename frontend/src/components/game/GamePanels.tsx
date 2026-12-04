import type { ReactNode } from 'react';

interface PanelProps {
  title?: string;
  subtitle?: string;
  badge?: ReactNode;
  headerRight?: ReactNode;
  children: ReactNode;
  className?: string;
}

export function GamePanel({
  title,
  subtitle,
  badge,
  headerRight,
  children,
  className = '',
}: PanelProps) {
  return (
    <section className={`game-panel-forest rounded-xl p-5 ${className}`}>
      {(title || badge || headerRight) && (
        <header className="mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-amber-500/20 pb-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              {title && (
                <h2 className="font-game-display text-sm font-bold text-amber-100 sm:text-base">
                  {title}
                </h2>
              )}
              {badge}
            </div>
            {subtitle && <p className="mt-0.5 text-xs text-emerald-100/70">{subtitle}</p>}
          </div>
          {headerRight && <div className="flex flex-wrap items-center gap-2">{headerRight}</div>}
        </header>
      )}
      {children}
    </section>
  );
}

export function StonePanel({
  title,
  subtitle,
  badge,
  headerRight,
  children,
  className = '',
}: PanelProps) {
  return (
    <section className={`game-panel-stone rounded-xl p-5 ${className}`}>
      {(title || badge || headerRight) && (
        <header className="mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-slate-500/25 pb-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              {title && (
                <h2 className="font-game-display text-sm font-bold text-slate-100 sm:text-base">
                  {title}
                </h2>
              )}
              {badge}
            </div>
            {subtitle && <p className="mt-0.5 text-xs text-slate-300/75">{subtitle}</p>}
          </div>
          {headerRight && <div className="flex flex-wrap items-center gap-2">{headerRight}</div>}
        </header>
      )}
      {children}
    </section>
  );
}

export function ParchmentPanel({
  title,
  subtitle,
  badge,
  headerRight,
  children,
  className = '',
}: PanelProps) {
  return (
    <section className={`game-panel-parchment rounded-xl p-5 ${className}`}>
      {(title || badge || headerRight) && (
        <header className="mb-3 flex flex-wrap items-center justify-between gap-3 border-b border-[#9e773e]/40 pb-2.5">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              {title && (
                <h2 className="font-game-display text-sm font-extrabold text-[#3c2612] sm:text-base">
                  {title}
                </h2>
              )}
              {badge}
            </div>
            {subtitle && <p className="mt-0.5 text-xs text-[#5d4021]">{subtitle}</p>}
          </div>
          {headerRight && <div className="flex flex-wrap items-center gap-2">{headerRight}</div>}
        </header>
      )}
      {children}
    </section>
  );
}
