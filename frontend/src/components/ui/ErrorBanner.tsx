import { AlertTriangle, X } from 'lucide-react';

interface ErrorBannerProps {
  message: string | null;
  onDismiss?: () => void;
}

export function ErrorBanner({ message, onDismiss }: ErrorBannerProps) {
  if (!message) return null;

  return (
    <div
      role="alert"
      className="flex items-start justify-between gap-3 rounded-xl border-2 border-rose-500/60 bg-gradient-to-b from-[#3b121b] to-[#230a10] px-4 py-3 text-sm text-rose-100 shadow-[0_6px_18px_rgba(0,0,0,0.4)]"
    >
      <div className="flex items-start gap-2.5">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
        <span>{message}</span>
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss error"
          className="rounded p-1 text-rose-300 hover:bg-rose-500/20"
        >
          <X className="h-4 w-4" />
        </button>
      )}
    </div>
  );
}
