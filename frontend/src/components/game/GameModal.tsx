import { X } from 'lucide-react';
import { useEffect, type ReactNode } from 'react';

interface GameModalProps {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  accentClass?: string;
  children: ReactNode;
}

export function GameModal({
  open,
  onClose,
  title,
  subtitle,
  accentClass = 'border-amber-500/50',
  children,
}: GameModalProps) {
  useEffect(() => {
    if (!open) return;
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') onClose();
    }
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={title}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-xs"
    >
      <button
        type="button"
        aria-label="Close modal backdrop"
        onClick={onClose}
        className="fixed inset-0 cursor-default bg-transparent"
      />
      <div
        className={`relative z-10 max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl border-2 bg-gradient-to-b from-[#172b1f] via-[#0e1c14] to-[#0b130f] shadow-[0_20px_60px_rgba(0,0,0,0.75)] ${accentClass}`}
      >
        <div className="game-wood-bar flex items-center justify-between gap-3 border-b-2 px-5 py-3.5">
          <div>
            <h2 className="font-game-display text-base font-bold text-amber-200">{title}</h2>
            {subtitle && <p className="text-xs text-amber-100/75">{subtitle}</p>}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label={`Close ${title}`}
            className="rounded-lg border border-amber-400/40 bg-black/30 p-1.5 text-amber-200 hover:bg-amber-500/20"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="p-5">{children}</div>
      </div>
    </div>
  );
}
