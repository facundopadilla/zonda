import { useMemo } from "react";
import { BottomSheet } from "./BottomSheet";
import { useFireHistory } from "../hooks/useFireHistory";
import { getCategoryMeta } from "../utils/categoryColors";
import { timeAgo } from "../utils/timeAgo";
import type { Category, FireHistoryEvent, FireHistoryFire } from "../api/types";

interface FireHistorySheetProps {
  open: boolean;
  onClose: () => void;
  categories: Category[] | undefined;
  onFocusLocation: (lat: number, lon: number) => void;
}

/** Centroid of a firms batch's fire coordinates, used to pan the map on tap. */
function centroid(fires: FireHistoryFire[]): { lat: number; lon: number } {
  const sum = fires.reduce(
    (acc, f) => ({ lat: acc.lat + f.latitude, lon: acc.lon + f.longitude }),
    { lat: 0, lon: 0 },
  );
  return { lat: sum.lat / fires.length, lon: sum.lon / fires.length };
}

/** Returns the day-header label for an event's date: "Hoy", "Ayer", or a
 * localized es-AR date for anything older. */
function dayLabel(isoDate: string, now: Date): string {
  const eventDay = new Date(isoDate);
  const startOfDay = (d: Date) =>
    new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const diffDays = Math.round(
    (startOfDay(now) - startOfDay(eventDay)) / 86_400_000,
  );
  if (diffDays === 0) return "Hoy";
  if (diffDays === 1) return "Ayer";
  return eventDay.toLocaleDateString("es-AR", {
    day: "numeric",
    month: "long",
    year: eventDay.getFullYear() === now.getFullYear() ? undefined : "numeric",
  });
}

/** Groups already-descending events into ordered [dayLabel, events[]] buckets. */
function groupByDay(
  events: FireHistoryEvent[],
  now: Date,
): { label: string; events: FireHistoryEvent[] }[] {
  const groups: { label: string; events: FireHistoryEvent[] }[] = [];
  for (const event of events) {
    const label = dayLabel(event.occurred_at, now);
    const last = groups[groups.length - 1];
    if (last && last.label === label) {
      last.events.push(event);
    } else {
      groups.push({ label, events: [event] });
    }
  }
  return groups;
}

function eventText(
  event: FireHistoryEvent,
  categories: Category[] | undefined,
): string {
  switch (event.kind) {
    case "firms_new": {
      const n = event.count ?? event.fires?.length ?? 0;
      return n === 1 ? "🔴 1 foco nuevo detectado" : `🔴 ${n} focos nuevos detectados`;
    }
    case "firms_extinguished": {
      const n = event.count ?? event.fires?.length ?? 0;
      return n === 1 ? "🟢 1 foco apagado" : `🟢 ${n} focos apagados`;
    }
    case "citizen_new": {
      const meta = getCategoryMeta(event.report?.category ?? "", categories);
      const place = event.report?.address ?? shortCoords(event.report);
      return `👤 Reporte: ${meta.name} — ${place}`;
    }
    case "citizen_resolved": {
      const meta = getCategoryMeta(event.report?.category ?? "", categories);
      return `✅ Reporte resuelto: ${meta.name}`;
    }
  }
}

function shortCoords(report: FireHistoryEvent["report"]): string {
  if (!report) return "ubicación desconocida";
  return `${report.latitude.toFixed(3)}, ${report.longitude.toFixed(3)}`;
}

function eventSourceLine(kind: FireHistoryEvent["kind"]): string | null {
  if (kind === "firms_new") return "NASA FIRMS";
  if (kind === "firms_extinguished") return "NASA FIRMS · sin nuevas detecciones satelitales";
  return null;
}

function eventTarget(
  event: FireHistoryEvent,
): { lat: number; lon: number } | null {
  if (event.kind === "citizen_new" || event.kind === "citizen_resolved") {
    return event.report ? { lat: event.report.latitude, lon: event.report.longitude } : null;
  }
  if (event.fires && event.fires.length > 0) return centroid(event.fires);
  return null;
}

export function FireHistorySheet({
  open,
  onClose,
  categories,
  onFocusLocation,
}: FireHistorySheetProps) {
  const query = useFireHistory(open);
  const now = useMemo(() => new Date(), [query.dataUpdatedAt]);

  const events = useMemo(
    () => query.data?.pages.flatMap((page) => page.events) ?? [],
    [query.data],
  );
  const groups = useMemo(() => groupByDay(events, now), [events, now]);

  const handleSelect = (event: FireHistoryEvent) => {
    const target = eventTarget(event);
    if (target) onFocusLocation(target.lat, target.lon);
    onClose();
  };

  return (
    <BottomSheet open={open} onClose={onClose} labelledBy="fire-history-sheet-title">
      <h2
        id="fire-history-sheet-title"
        className="font-display text-2xl font-semibold tracking-wide text-ink dark:text-dusk-ink"
      >
        Historial de incendios
      </h2>

      {query.isLoading && (
        <div className="mt-4 space-y-2" aria-hidden>
          {[0, 1, 2].map((i) => (
            <div
              key={i}
              className="h-14 motion-safe:animate-pulse rounded-lg bg-black/[0.04] dark:bg-white/[0.06]"
            />
          ))}
        </div>
      )}

      {query.isError && (
        <p className="mt-3 text-sm text-ink-muted dark:text-dusk-ink-muted">
          No pudimos cargar el historial. Probá de nuevo más tarde.
        </p>
      )}

      {!query.isLoading && !query.isError && events.length === 0 && (
        <p className="mt-3 text-sm text-ink-muted dark:text-dusk-ink-muted">
          Sin novedades por ahora.
        </p>
      )}

      {!query.isLoading && !query.isError && events.length > 0 && (
        <>
          <ol className="mt-3 space-y-4">
            {groups.map((group) => (
              <li key={group.label}>
                <h3 className="mb-2 text-[13px] font-semibold uppercase tracking-wide text-ink-muted dark:text-dusk-ink-muted">
                  {group.label}
                </h3>
                <ol className="space-y-1.5">
                  {group.events.map((event, i) => {
                    const source = eventSourceLine(event.kind);
                    return (
                      <li key={`${event.occurred_at}-${event.kind}-${i}`}>
                        <button
                          type="button"
                          onClick={() => handleSelect(event)}
                          className="flex w-full min-h-[44px] items-start justify-between gap-3 rounded-lg border border-black/[0.06] bg-white/60 px-3 py-2.5 text-left transition-colors hover:bg-black/[0.03] dark:border-white/10 dark:bg-white/[0.03] dark:hover:bg-white/[0.06]"
                        >
                          <span className="min-w-0">
                            <span className="block text-[14px] text-ink dark:text-dusk-ink">
                              {eventText(event, categories)}
                            </span>
                            {source && (
                              <span className="block text-[12px] text-ink-muted dark:text-dusk-ink-muted">
                                {source}
                              </span>
                            )}
                          </span>
                          <time
                            dateTime={event.occurred_at}
                            className="shrink-0 whitespace-nowrap pt-0.5 text-[12px] text-ink-muted dark:text-dusk-ink-muted"
                          >
                            {timeAgo(event.occurred_at, now)}
                          </time>
                        </button>
                      </li>
                    );
                  })}
                </ol>
              </li>
            ))}
          </ol>

          {query.hasNextPage && (
            <button
              type="button"
              onClick={() => query.fetchNextPage()}
              disabled={query.isFetchingNextPage}
              className="mt-4 flex min-h-[44px] w-full items-center justify-center rounded-lg border border-line text-[13px] font-medium text-ink-soft transition-colors disabled:opacity-50 dark:border-dusk-line dark:text-dusk-ink-soft"
            >
              {query.isFetchingNextPage ? "Cargando…" : "Cargar más"}
            </button>
          )}
        </>
      )}
    </BottomSheet>
  );
}
