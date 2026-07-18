import type { Poi } from "../api/types";
import { POI_META } from "../utils/pois";

interface PoiCardProps {
  poi: Poi;
}

export function PoiCard({ poi }: PoiCardProps) {
  const meta = POI_META[poi.kind];
  const directionsUrl = `https://www.google.com/maps/dir/?api=1&destination=${poi.latitude},${poi.longitude}`;

  return (
    <div className="px-5 pb-[calc(1.25rem+env(safe-area-inset-bottom))]">
      <div className="flex items-center gap-2.5">
        <div
          className="flex h-11 w-11 items-center justify-center rounded-full text-xl"
          style={{ background: `${meta.color}1A` }}
        >
          {meta.emoji}
        </div>
        <div>
          <h2
            id="poi-card-title"
            className="font-display text-xl font-semibold leading-tight tracking-wide text-ink dark:text-dusk-ink"
          >
            {poi.name}
          </h2>
          <p className="text-[13px] text-ink-muted dark:text-dusk-ink-muted">
            {meta.label}
          </p>
        </div>
      </div>

      <p className="mt-3 text-sm text-ink-soft dark:text-dusk-ink-soft">
        📍 {poi.address ?? "Dirección no disponible"}
      </p>

      <div className="mt-4 flex flex-col gap-2">
        {poi.phone && (
          <a
            href={`tel:${poi.phone}`}
            className="flex w-full items-center justify-center rounded-xl bg-ember py-3.5 font-display text-lg font-semibold tracking-wide text-ink shadow-fab transition-transform active:scale-[0.98]"
          >
            Llamar
          </a>
        )}
        <a
          href={directionsUrl}
          target="_blank"
          rel="noopener"
          className="flex min-h-[44px] w-full items-center justify-center rounded-lg border border-line px-3 py-2.5 text-[13px] font-medium text-ink-soft dark:border-dusk-line dark:text-dusk-ink-soft"
        >
          Cómo llegar
        </a>
      </div>
    </div>
  );
}
