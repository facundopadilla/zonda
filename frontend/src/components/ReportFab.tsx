interface ReportFabProps {
  onClick: () => void;
}

/**
 * The single most important control in the app: must be reachable with a
 * thumb, unmissable, and legible even to a scared user. The pulse ring is not
 * decorative — it evokes the Zonda wind gusting outward, reinforcing "alert
 * radiating outward" as the mental model for reporting.
 */
export function ReportFab({ onClick }: ReportFabProps) {
  return (
    <div className="pointer-events-none fixed inset-x-0 bottom-0 z-[1000] flex justify-center pb-[calc(1.5rem+env(safe-area-inset-bottom))]">
      <button
        type="button"
        onClick={onClick}
        className="pointer-events-auto relative flex h-16 items-center gap-2.5 rounded-full bg-ember px-7 text-ink shadow-fab transition-transform active:scale-[0.97]"
        aria-label="Reportar una emergencia"
      >
        <span
          className="absolute inset-0 rounded-full bg-ember/70 animate-pulse-ring"
          aria-hidden
        />
        <span className="relative text-2xl leading-none" aria-hidden>
          🔥
        </span>
        <span className="relative font-display text-xl font-semibold tracking-wide">
          Reportar
        </span>
      </button>
    </div>
  );
}
