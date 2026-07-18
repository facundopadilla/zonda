import { useParams, useNavigate } from "react-router-dom";
import { useEffect } from "react";
import { MapView } from "../components/MapView";
import { ReportCard } from "../components/ReportCard";
import { useReport } from "../hooks/useReports";
import { useCategories } from "../hooks/useReports";

export function ReportDeepLinkPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const reportId = id ? Number(id) : undefined;
  const { data: report, isLoading, isError } = useReport(reportId);
  const { data: categories } = useCategories();

  useEffect(() => {
    if (report) {
      document.title = `Zonda — ${report.category}`;
    }
  }, [report]);

  if (isLoading) {
    return (
      <div className="flex h-[100dvh] items-center justify-center bg-paper text-ink-muted dark:bg-dusk dark:text-dusk-ink-muted">
        Cargando reporte…
      </div>
    );
  }

  if (isError || !report) {
    return (
      <div className="flex h-[100dvh] flex-col items-center justify-center gap-3 bg-paper px-6 text-center dark:bg-dusk">
        <p className="text-ink dark:text-dusk-ink">No encontramos este reporte.</p>
        <button
          type="button"
          onClick={() => navigate("/")}
          className="rounded-lg bg-ember px-4 py-2 text-sm font-medium text-ink"
        >
          Volver al mapa
        </button>
      </div>
    );
  }

  return (
    <div className="relative h-[100dvh] w-full overflow-hidden">
      <MapView
        reports={[report]}
        categories={categories}
        userLocation={null}
        onMarkerClick={() => {}}
        onLongPress={() => {}}
        flyToTarget={{ lat: report.latitude, lon: report.longitude }}
      />

      <div className="pointer-events-none absolute inset-x-0 top-0 z-[900] flex justify-start p-3 pt-[calc(0.75rem+env(safe-area-inset-top))]">
        <button
          type="button"
          onClick={() => navigate("/")}
          className="pointer-events-auto flex items-center gap-1.5 rounded-lg border border-black/[0.06] bg-white/90 px-3 py-2 text-sm font-medium text-ink shadow-panel backdrop-blur-md dark:border-white/10 dark:bg-dusk-surface/90 dark:text-dusk-ink dark:shadow-panel-dark"
        >
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden>
            <path d="M14 6l-6 6 6 6" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          Ver mapa completo
        </button>
      </div>

      <div className="absolute inset-x-0 bottom-0 z-[1000] safe-bottom">
        <div className="mx-auto w-full max-w-lg rounded-t-2xl bg-surface shadow-panel dark:bg-dusk-surface dark:shadow-panel-dark">
          <ReportCard report={report} categories={categories} variant="page" />
        </div>
      </div>
    </div>
  );
}
