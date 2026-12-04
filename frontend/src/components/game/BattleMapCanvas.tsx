import type { MouseEvent, ReactNode } from 'react';

interface BattleMapCanvasProps {
  viewportAriaLabel: string;
  imageUrl?: string | null;
  imageAlt?: string;
  emptyMessage?: string;
  zoom?: number;
  pan?: { x: number; y: number };
  aspectClassName?: string;
  cursorClassName?: string;
  onMouseDown?: (e: MouseEvent<HTMLDivElement>) => void;
  onMouseMove?: (e: MouseEvent<HTMLDivElement>) => void;
  onMouseUp?: (e: MouseEvent<HTMLDivElement>) => void;
  onMouseLeave?: (e: MouseEvent<HTMLDivElement>) => void;
  onClick?: (e: MouseEvent<HTMLDivElement>) => void;
  children?: ReactNode;
  footer?: ReactNode;
}

/**
 * Framed fantasy war-table canvas preserving strict normalized 0..1 overlay coordinates
 * over an enemy village screenshot or clean tactical grid.
 */
export function BattleMapCanvas({
  viewportAriaLabel,
  imageUrl,
  imageAlt = 'Enemy Base Tactical Map',
  emptyMessage = 'Normalized Tactical Grid (Upload a base screenshot on Visual War Room to overlay coordinates)',
  zoom = 1,
  pan = { x: 0, y: 0 },
  aspectClassName = 'aspect-[16/10]',
  cursorClassName = 'cursor-default',
  onMouseDown,
  onMouseMove,
  onMouseUp,
  onMouseLeave,
  onClick,
  children,
  footer,
}: BattleMapCanvasProps) {
  return (
    <div className="relative rounded-xl border-2 border-[#78532a] bg-gradient-to-b from-[#3d2914] via-[#2b1c0e] to-[#201409] p-1.5 shadow-2xl">
      {/* Decorative brass corners */}
      <span className="pointer-events-none absolute top-1 left-1 h-2 w-2 rounded-full bg-amber-300/75 shadow" />
      <span className="pointer-events-none absolute top-1 right-1 h-2 w-2 rounded-full bg-amber-300/75 shadow" />
      <span className="pointer-events-none absolute bottom-1 left-1 h-2 w-2 rounded-full bg-amber-300/75 shadow" />
      <span className="pointer-events-none absolute bottom-1 right-1 h-2 w-2 rounded-full bg-amber-300/75 shadow" />

      <div
        role={onClick ? 'button' : 'region'}
        aria-label={viewportAriaLabel}
        tabIndex={onClick ? 0 : undefined}
        onKeyDown={
          onClick
            ? (e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                }
              }
            : undefined
        }
        onMouseDown={onMouseDown}
        onMouseMove={onMouseMove}
        onMouseUp={onMouseUp}
        onMouseLeave={onMouseLeave}
        onClick={onClick}
        className={`tactical-grid-bg relative ${aspectClassName} w-full overflow-hidden rounded-lg border border-amber-500/35 bg-[#080d0a] ${cursorClassName}`}
      >
        <div
          style={
            zoom !== 1 || pan.x !== 0 || pan.y !== 0
              ? {
                  transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
                  transformOrigin: 'center center',
                }
              : undefined
          }
          className="relative h-full w-full transition-transform duration-75"
        >
          {imageUrl ? (
            <img
              src={imageUrl}
              alt={imageAlt}
              className="pointer-events-none h-full w-full object-fill select-none"
            />
          ) : (
            <div className="flex h-full items-center justify-center px-4 text-center text-xs text-slate-400">
              {emptyMessage}
            </div>
          )}
          {children}
        </div>
      </div>

      {footer && <div className="mt-2 px-1 pb-0.5">{footer}</div>}
    </div>
  );
}
