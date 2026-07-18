export function FirmsLegend() {
  return (
    <div
      className="pointer-events-none absolute bottom-[calc(1rem+env(safe-area-inset-bottom))] left-3 z-[800] max-w-[200px] rounded-lg border border-black/[0.06] bg-white/95 px-3 py-2 text-[11px] shadow-panel dark:border-white/10 dark:bg-dusk-surface/95 dark:shadow-panel-dark"
      aria-hidden="true"
    >
      <div className="flex items-center gap-3">
        <span className="flex items-center gap-1">
          <span
            className="h-2 w-2 rounded-full"
            style={{ background: "#FBBF24" }}
          />
          <span className="text-ink-soft dark:text-dusk-ink-soft">Baja</span>
        </span>
        <span className="flex items-center gap-1">
          <span
            className="h-2 w-2 rounded-full"
            style={{ background: "#F97316" }}
          />
          <span className="text-ink-soft dark:text-dusk-ink-soft">Media</span>
        </span>
        <span className="flex items-center gap-1">
          <span
            className="h-2 w-2 rounded-full"
            style={{ background: "#EF4444" }}
          />
          <span className="text-ink-soft dark:text-dusk-ink-soft">Alta</span>
        </span>
      </div>
      <p className="mt-1 text-ink-muted dark:text-dusk-ink-muted">
        Cada punto ≈ detección satelital de 375 m · NASA FIRMS
      </p>
    </div>
  );
}
