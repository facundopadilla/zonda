import { useEffect, useRef, useState } from "react";
import { MapView } from "../components/MapView";
import { TopBar } from "../components/TopBar";
import { ReportFab } from "../components/ReportFab";
import { ReportSheet } from "../components/ReportSheet";
import { SettingsSheet } from "../components/SettingsSheet";
import { FireHistorySheet } from "../components/FireHistorySheet";
import { BottomSheet } from "../components/BottomSheet";
import { ReportCard } from "../components/ReportCard";
import { FirmsHotspotCard } from "../components/FirmsHotspotCard";
import { PoiCard } from "../components/PoiCard";
import { useReports, useCategories } from "../hooks/useReports";
import {
  useFirmsHotspots,
  useFirmsLayerToggle,
  useFirmsStatus,
} from "../hooks/useFirms";
import { anyPoiLayerOn, usePoiLayerToggles, usePois } from "../hooks/usePois";
import { useGeolocation } from "../hooks/useGeolocation";
import { useTheme } from "../hooks/useTheme";
import { useOfflineQueue } from "../hooks/useOfflineQueue";
import { useToast } from "../hooks/useToast";
import type { FirmsHotspot, FirmsHours, Poi, Report } from "../api/types";

export function HomePage() {
  const { theme, toggleTheme } = useTheme();
  const { showToast } = useToast();
  const geo = useGeolocation();

  const [activeCategory, setActiveCategory] = useState<string | null>(null);
  const [hours, setHours] = useState<1 | 24 | null>(24);
  const [reportOpen, setReportOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [selectedReport, setSelectedReport] = useState<Report | null>(null);
  const [selectedHotspot, setSelectedHotspot] = useState<FirmsHotspot | null>(
    null,
  );
  const [selectedPoi, setSelectedPoi] = useState<Poi | null>(null);
  const [presetLocation, setPresetLocation] = useState<{
    lat: number;
    lon: number;
    category?: string;
  } | null>(null);
  const [flyToTarget, setFlyToTarget] = useState<{ lat: number; lon: number } | null>(null);
  const [firmsHours, setFirmsHours] = useState<FirmsHours>(24);

  const { data: categories } = useCategories();
  const { data: reports = [] } = useReports({
    category: activeCategory ?? undefined,
    hours: hours ?? undefined,
  });

  const { data: firmsStatus } = useFirmsStatus();
  const { layerOn: firmsLayerOn, setLayerOn: setFirmsLayerOn } =
    useFirmsLayerToggle();
  const firmsEnabled = firmsStatus?.enabled ?? false;
  const { data: firmsData } = useFirmsHotspots(
    firmsEnabled && firmsLayerOn,
    firmsHours,
  );

  const { toggles: poiToggles, toggle: togglePoi } = usePoiLayerToggles();
  const poiLayerActive = anyPoiLayerOn(poiToggles);
  const poisQuery = usePois(poiLayerActive);

  const wasPoiErrorRef = useRef(false);
  useEffect(() => {
    if (poisQuery.isError && !wasPoiErrorRef.current) {
      showToast("No pudimos cargar los puntos de interés.", "error");
    }
    wasPoiErrorRef.current = poisQuery.isError;
  }, [poisQuery.isError, showToast]);

  useOfflineQueue((sent) => {
    showToast(`${sent} reporte${sent > 1 ? "s" : ""} enviado${sent > 1 ? "s" : ""} automáticamente.`, "success");
  });

  const userLocation =
    geo.status === "granted" && geo.latitude !== null && geo.longitude !== null
      ? { latitude: geo.latitude, longitude: geo.longitude }
      : null;

  return (
    <div className="relative h-[100dvh] w-full overflow-hidden">
      <MapView
        reports={reports}
        categories={categories}
        userLocation={userLocation}
        onMarkerClick={setSelectedReport}
        onLongPress={(lat, lon) => {
          setPresetLocation({ lat, lon });
          setReportOpen(true);
        }}
        flyToTarget={flyToTarget}
        hotspots={
          firmsEnabled && firmsLayerOn ? firmsData?.hotspots ?? [] : undefined
        }
        onHotspotClick={setSelectedHotspot}
        pois={
          poiLayerActive
            ? (poisQuery.data?.pois ?? []).filter((p) => poiToggles[p.kind])
            : undefined
        }
        onPoiClick={setSelectedPoi}
      />

      <TopBar
        categories={categories}
        activeCategory={activeCategory}
        onCategoryChange={setActiveCategory}
        hours={hours}
        onHoursChange={setHours}
        onSelectLocation={(lat, lon) => setFlyToTarget({ lat, lon })}
        onOpenSettings={() => setSettingsOpen(true)}
        onToggleTheme={toggleTheme}
        theme={theme}
        firmsEnabled={firmsEnabled}
        firmsLayerOn={firmsLayerOn}
        onToggleFirmsLayer={() => setFirmsLayerOn(!firmsLayerOn)}
        firmsHours={firmsHours}
        onFirmsHoursChange={setFirmsHours}
        poiToggles={poiToggles}
        onTogglePoi={togglePoi}
        historyOpen={historyOpen}
        onToggleHistory={() => setHistoryOpen((v) => !v)}
      />

      <ReportFab onClick={() => setReportOpen(true)} />

      <ReportSheet
        open={reportOpen}
        onClose={() => setReportOpen(false)}
        categories={categories}
        presetLocation={presetLocation}
        onConsumePreset={() => setPresetLocation(null)}
      />

      <SettingsSheet
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        categories={categories}
      />

      <FireHistorySheet
        open={historyOpen}
        onClose={() => setHistoryOpen(false)}
        categories={categories}
        onFocusLocation={(lat, lon) => setFlyToTarget({ lat, lon })}
      />

      <BottomSheet
        open={selectedReport !== null}
        onClose={() => setSelectedReport(null)}
        labelledBy="report-card-title"
      >
        {selectedReport && (
          <ReportCard
            report={selectedReport}
            categories={categories}
            onClose={() => setSelectedReport(null)}
          />
        )}
      </BottomSheet>

      <BottomSheet
        open={selectedHotspot !== null}
        onClose={() => setSelectedHotspot(null)}
        labelledBy="firms-card-title"
      >
        {selectedHotspot && (
          <FirmsHotspotCard
            hotspot={selectedHotspot}
            onReport={(lat, lon) => {
              setSelectedHotspot(null);
              setPresetLocation({ lat, lon, category: "incendio-forestal" });
              setReportOpen(true);
            }}
          />
        )}
      </BottomSheet>

      <BottomSheet
        open={selectedPoi !== null}
        onClose={() => setSelectedPoi(null)}
        labelledBy="poi-card-title"
      >
        {selectedPoi && <PoiCard poi={selectedPoi} />}
      </BottomSheet>
    </div>
  );
}
