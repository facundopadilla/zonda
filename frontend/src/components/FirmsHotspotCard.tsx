import type { FirmsHotspot } from "../api/types";
import { FIRMS_CONFIDENCE_LABEL } from "../utils/firms";
import { timeAgo } from "../utils/timeAgo";

interface FirmsHotspotCardProps {
  hotspot: FirmsHotspot;
  onReport: (lat: number, lon: number) => void;
}

export function FirmsHotspotCard({ hotspot, onReport }: FirmsHotspotCardProps) {
  return (
    <div className="px-5 pb-[calc(1.25rem+env(safe-area-inset-bottom))]">
      <div className="flex items-center gap-2.5">
        <div className="flex h-11 w-11 items-center justify-center rounded-full bg-ember/10 text-xl">
          🛰️
        </div>
        <div>
          <h2
            id="firms-card-title"
            className="font-display text-xl font-semibold leading-tight tracking-wide text-ink dark:text-dusk-ink"
          >
            Foco térmico detectado por satélite
          </h2>
          <p className="text-[13px] text-ink-muted dark:text-dusk-ink-muted">
            {timeAgo(hotspot.acquired_at)}
          </p>
        </div>
      </div>

      <dl className="mt-3 space-y-1 text-sm text-ink-soft dark:text-dusk-ink-soft">
        <div className="flex justify-between">
          <dt>Satélite</dt>
          <dd className="font-medium text-ink dark:text-dusk-ink">
            {hotspot.satellite}
          </dd>
        </div>
        <div className="flex justify-between">
          <dt>Confianza</dt>
          <dd className="font-medium text-ink dark:text-dusk-ink">
            {FIRMS_CONFIDENCE_LABEL[hotspot.confidence]}
          </dd>
        </div>
        {hotspot.frp !== null && (
          <div className="flex justify-between">
            <dt>Potencia radiativa (FRP)</dt>
            <dd className="font-medium text-ink dark:text-dusk-ink">
              {hotspot.frp.toFixed(1)} MW
            </dd>
          </div>
        )}
        <div className="flex justify-between">
          <dt>Zona estimada</dt>
          <dd className="font-medium text-ink dark:text-dusk-ink">
            ~375 m alrededor del punto
          </dd>
        </div>
      </dl>

      <p className="mt-3 text-xs text-ink-muted dark:text-dusk-ink-muted">
        Fuente: NASA FIRMS
      </p>

      <button
        type="button"
        onClick={() => onReport(hotspot.latitude, hotspot.longitude)}
        className="mt-4 flex w-full items-center justify-center rounded-xl bg-ember py-3.5 font-display text-lg font-semibold tracking-wide text-ink shadow-fab transition-transform active:scale-[0.98]"
      >
        Reportar incendio acá
      </button>
    </div>
  );
}
