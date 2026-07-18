import { useEffect, useRef, useState } from "react";
import type { Category, FirmsHours, PoiKind } from "../api/types";
import { geocodeSearch } from "../api/client";
import type { GeocodeResult } from "../api/types";
import { FALLBACK_CATEGORIES } from "../utils/categoryColors";
import { POI_META } from "../utils/pois";

interface TopBarProps {
  categories: Category[] | undefined;
  activeCategory: string | null;
  onCategoryChange: (slug: string | null) => void;
  hours: 1 | 24 | null;
  onHoursChange: (hours: 1 | 24 | null) => void;
  onSelectLocation: (lat: number, lon: number, label: string) => void;
  onOpenSettings: () => void;
  onToggleTheme: () => void;
  theme: "light" | "dark";
  firmsEnabled?: boolean;
  firmsLayerOn?: boolean;
  onToggleFirmsLayer?: () => void;
  firmsHours?: FirmsHours;
  onFirmsHoursChange?: (hours: FirmsHours) => void;
  poiToggles: Record<PoiKind, boolean>;
  onTogglePoi: (kind: PoiKind) => void;
  historyOpen: boolean;
  onToggleHistory: () => void;
}

const POI_KIND_ORDER: PoiKind[] = ["bomberos", "policia", "veterinarias"];

export function TopBar({
  categories,
  activeCategory,
  onCategoryChange,
  hours,
  onHoursChange,
  onSelectLocation,
  onOpenSettings,
  onToggleTheme,
  theme,
  firmsEnabled,
  firmsLayerOn,
  onToggleFirmsLayer,
  firmsHours,
  onFirmsHoursChange,
  poiToggles,
  onTogglePoi,
  historyOpen,
  onToggleHistory,
}: TopBarProps) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<GeocodeResult[]>([]);
  const [searching, setSearching] = useState(false);
  const [showResults, setShowResults] = useState(false);
  const debounceRef = useRef<number | null>(null);
  const list = categories ?? FALLBACK_CATEGORIES;

  useEffect(() => {
    if (debounceRef.current) window.clearTimeout(debounceRef.current);
    if (query.trim().length < 3) {
      setResults([]);
      return;
    }
    debounceRef.current = window.setTimeout(async () => {
      setSearching(true);
      try {
        const res = await geocodeSearch(query.trim());
        setResults(res);
        setShowResults(true);
      } catch {
        setResults([]);
      } finally {
        setSearching(false);
      }
    }, 400);
    return () => {
      if (debounceRef.current) window.clearTimeout(debounceRef.current);
    };
  }, [query]);

  return (
    <div className="pointer-events-none absolute inset-x-0 top-0 z-[900] flex flex-col gap-2 px-3 pt-[calc(0.75rem+env(safe-area-inset-top))]">
      <div className="pointer-events-auto relative">
        <div className="flex items-center gap-2 rounded-xl border border-black/[0.06] bg-white/90 px-3 py-2.5 shadow-panel backdrop-blur-md dark:border-white/10 dark:bg-dusk-surface/90 dark:shadow-panel-dark">
          <svg
            width="18"
            height="18"
            viewBox="0 0 24 24"
            fill="none"
            className="shrink-0 text-ink-muted dark:text-dusk-ink-muted"
            aria-hidden
          >
            <circle cx="11" cy="11" r="7" stroke="currentColor" strokeWidth="2" />
            <path d="m20 20-3.5-3.5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
          </svg>
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onFocus={() => setShowResults(true)}
            onBlur={() => setShowResults(false)}
            type="search"
            inputMode="search"
            placeholder="Buscar dirección o lugar en Salta"
            className="min-w-0 flex-1 bg-transparent text-[15px] text-ink placeholder:text-ink-muted focus:outline-none dark:text-dusk-ink dark:placeholder:text-dusk-ink-muted"
            aria-label="Buscar dirección"
          />
          <button
            type="button"
            onClick={onToggleTheme}
            aria-label={theme === "dark" ? "Activar tema claro" : "Activar tema oscuro"}
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg text-ink-soft transition-colors hover:bg-black/5 dark:text-dusk-ink-soft dark:hover:bg-white/10"
          >
            {theme === "dark" ? (
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden>
                <circle cx="12" cy="12" r="4.5" stroke="currentColor" strokeWidth="2" />
                <path d="M12 2.5v2M12 19.5v2M4.2 4.2l1.4 1.4M18.4 18.4l1.4 1.4M2.5 12h2M19.5 12h2M4.2 19.8l1.4-1.4M18.4 5.6l1.4-1.4" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
              </svg>
            ) : (
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden>
                <path d="M20 14.5a8 8 0 1 1-9.5-10 6.5 6.5 0 0 0 9.5 10Z" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" />
              </svg>
            )}
          </button>
          <button
            type="button"
            onClick={onOpenSettings}
            aria-label="Notificaciones y ajustes"
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg text-ink-soft transition-colors hover:bg-black/5 dark:text-dusk-ink-soft dark:hover:bg-white/10"
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden>
              <path
                d="M12 3.5c-.6 0-1.1.4-1.2 1l-.2 1.4a7 7 0 0 0-1.7.7l-1.2-.8a1.3 1.3 0 0 0-1.6.2l-1 1a1.3 1.3 0 0 0-.2 1.6l.8 1.2a7 7 0 0 0-.7 1.7l-1.4.2c-.6.1-1 .6-1 1.2v1.4c0 .6.4 1.1 1 1.2l1.4.2c.15.6.4 1.2.7 1.7l-.8 1.2a1.3 1.3 0 0 0 .2 1.6l1 1c.4.4 1.1.5 1.6.2l1.2-.8c.5.3 1.1.55 1.7.7l.2 1.4c.1.6.6 1 1.2 1h1.4c.6 0 1.1-.4 1.2-1l.2-1.4c.6-.15 1.2-.4 1.7-.7l1.2.8c.5.3 1.2.2 1.6-.2l1-1c.4-.4.5-1.1.2-1.6l-.8-1.2c.3-.5.55-1.1.7-1.7l1.4-.2c.6-.1 1-.6 1-1.2v-1.4c0-.6-.4-1.1-1-1.2l-1.4-.2a7 7 0 0 0-.7-1.7l.8-1.2c.3-.5.2-1.2-.2-1.6l-1-1a1.3 1.3 0 0 0-1.6-.2l-1.2.8a7 7 0 0 0-1.7-.7l-.2-1.4c-.1-.6-.6-1-1.2-1h-1.4Z"
                stroke="currentColor"
                strokeWidth="1.6"
                strokeLinejoin="round"
              />
              <circle cx="12" cy="12" r="3" stroke="currentColor" strokeWidth="1.6" />
            </svg>
          </button>
        </div>

        {showResults && (query.trim().length >= 3) && (
          <div className="absolute inset-x-0 top-full mt-1.5 max-h-64 overflow-y-auto rounded-xl border border-black/[0.06] bg-white/95 shadow-panel backdrop-blur-md dark:border-white/10 dark:bg-dusk-surface/95 dark:shadow-panel-dark">
            {searching && (
              <div className="px-3 py-3 text-sm text-ink-muted dark:text-dusk-ink-muted">Buscando…</div>
            )}
            {!searching && results.length === 0 && (
              <div className="px-3 py-3 text-sm text-ink-muted dark:text-dusk-ink-muted">Sin resultados</div>
            )}
            {!searching &&
              results.map((r, i) => (
                <button
                  key={i}
                  type="button"
                  onPointerDown={(e) => e.preventDefault()}
                  onClick={() => {
                    onSelectLocation(r.lat, r.lon, r.display_name);
                    setQuery(r.display_name);
                    setShowResults(false);
                  }}
                  className="block min-h-[44px] w-full border-b border-black/5 px-3 py-3 text-left text-sm text-ink last:border-0 hover:bg-black/[0.03] dark:border-white/5 dark:text-dusk-ink dark:hover:bg-white/5"
                >
                  {r.display_name}
                </button>
              ))}
          </div>
        )}
      </div>

      <div className="pointer-events-auto flex items-center gap-2">
        <div className="no-scrollbar flex flex-1 gap-1.5 overflow-x-auto">
          <button
            type="button"
            onClick={() => onCategoryChange(null)}
            className={`min-h-[44px] shrink-0 rounded-lg border px-3 py-2 text-[13px] font-medium shadow-panel transition-colors dark:shadow-panel-dark ${
              activeCategory === null
                ? "border-ember bg-ember text-ink"
                : "border-black/[0.06] bg-white/95 text-ink-soft dark:border-white/10 dark:bg-dusk-surface/95 dark:text-dusk-ink-soft"
            }`}
          >
            Todas
          </button>
          {list.map((cat) => (
            <button
              key={cat.slug}
              type="button"
              onClick={() => onCategoryChange(cat.slug)}
              className={`min-h-[44px] shrink-0 rounded-lg border px-3 py-2 text-[13px] font-medium shadow-panel transition-colors dark:shadow-panel-dark ${
                activeCategory === cat.slug
                  ? "border-ember bg-ember text-ink"
                  : "border-black/[0.06] bg-white/95 text-ink-soft dark:border-white/10 dark:bg-dusk-surface/95 dark:text-dusk-ink-soft"
              }`}
            >
              <span className="mr-1">{cat.icon}</span>
              {cat.name}
            </button>
          ))}
          {firmsEnabled && (
            <button
              type="button"
              onClick={onToggleFirmsLayer}
              aria-pressed={firmsLayerOn}
              className={`min-h-[44px] shrink-0 rounded-lg border px-3 py-2 text-[13px] font-medium shadow-panel transition-colors dark:shadow-panel-dark ${
                firmsLayerOn
                  ? "border-ember bg-ember text-ink"
                  : "border-black/[0.06] bg-white/95 text-ink-soft dark:border-white/10 dark:bg-dusk-surface/95 dark:text-dusk-ink-soft"
              }`}
            >
              <span className="mr-1">🛰️</span>
              Focos NASA
            </button>
          )}
          <button
            type="button"
            onClick={onToggleHistory}
            aria-pressed={historyOpen}
            className={`min-h-[44px] shrink-0 rounded-lg border px-3 py-2 text-[13px] font-medium shadow-panel transition-colors dark:shadow-panel-dark ${
              historyOpen
                ? "border-ember bg-ember text-ink"
                : "border-black/[0.06] bg-white/95 text-ink-soft dark:border-white/10 dark:bg-dusk-surface/95 dark:text-dusk-ink-soft"
            }`}
          >
            <span className="mr-1">🕓</span>
            Historial
          </button>
          {POI_KIND_ORDER.map((kind) => {
            const meta = POI_META[kind];
            const isOn = poiToggles[kind];
            return (
              <button
                key={kind}
                type="button"
                onClick={() => onTogglePoi(kind)}
                aria-pressed={isOn}
                className={`min-h-[44px] shrink-0 rounded-lg border px-3 py-2 text-[13px] font-medium shadow-panel transition-colors dark:shadow-panel-dark ${
                  isOn
                    ? "border-ember bg-ember text-ink"
                    : "border-black/[0.06] bg-white/95 text-ink-soft dark:border-white/10 dark:bg-dusk-surface/95 dark:text-dusk-ink-soft"
                }`}
              >
                <span className="mr-1">{meta.emoji}</span>
                {meta.label}
              </button>
            );
          })}
        </div>
      </div>

      <div className="pointer-events-auto flex justify-center">
        <div className="flex rounded-lg border border-black/[0.06] bg-white/95 p-1 shadow-panel dark:border-white/10 dark:bg-dusk-surface/95 dark:shadow-panel-dark">
          {(
            [
              { value: 1 as const, label: "1 h" },
              { value: 24 as const, label: "24 h" },
              { value: null, label: "Todos" },
            ]
          ).map((opt) => (
            <button
              key={opt.label}
              type="button"
              onClick={() => onHoursChange(opt.value)}
              className={`min-h-[40px] rounded-md px-3 py-2 text-[12.5px] font-medium transition-colors ${
                hours === opt.value
                  ? "bg-ink text-paper dark:bg-dusk-ink dark:text-dusk"
                  : "text-ink-soft dark:text-dusk-ink-soft"
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {firmsEnabled && firmsLayerOn && (
        <div className="pointer-events-auto flex justify-center">
          <div className="flex items-center gap-1.5 rounded-lg border border-black/[0.06] bg-white/95 px-1.5 py-1 shadow-panel dark:border-white/10 dark:bg-dusk-surface/95 dark:shadow-panel-dark">
            <span className="pl-1 text-[11px] text-ink-muted dark:text-dusk-ink-muted">
              🛰️
            </span>
            {([24, 48, 72] as const).map((opt) => (
              <button
                key={opt}
                type="button"
                onClick={() => onFirmsHoursChange?.(opt)}
                className={`min-h-[40px] rounded-md px-2.5 py-2 text-[12.5px] font-medium transition-colors ${
                  firmsHours === opt
                    ? "bg-ink text-paper dark:bg-dusk-ink dark:text-dusk"
                    : "text-ink-soft dark:text-dusk-ink-soft"
                }`}
              >
                {opt} h
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
