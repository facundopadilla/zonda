import { useEffect, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import "leaflet.markercluster";
import "leaflet.markercluster/dist/MarkerCluster.css";
import "leaflet.markercluster/dist/MarkerCluster.Default.css";
import "leaflet.heat";
import type { Category, FirmsHotspot, Poi, Report } from "../api/types";
import { getCategoryMeta } from "../utils/categoryColors";
import { FIRMS_CONFIDENCE_COLOR, frpToRadius } from "../utils/firms";
import { POI_META } from "../utils/pois";
import { getStoredBasemap, setStoredBasemap } from "../utils/basemap";
import {
  SALTA_CENTER,
  SALTA_DEFAULT_ZOOM,
  SALTA_MAX_BOUNDS,
  SALTA_PROVINCE_BOUNDS,
  SALTA_USER_ZOOM,
} from "../constants";
import { FirmsLegend } from "./FirmsLegend";

/** Both base layers share the same max zoom the map exposes to users. */
const MAP_MAX_ZOOM = 19;

interface MapViewProps {
  reports: Report[];
  categories?: Category[];
  userLocation: { latitude: number; longitude: number } | null;
  onMarkerClick: (report: Report) => void;
  onLongPress: (lat: number, lon: number) => void;
  flyToTarget?: { lat: number; lon: number } | null;
  hotspots?: FirmsHotspot[];
  onHotspotClick?: (hotspot: FirmsHotspot) => void;
  pois?: Poi[];
  onPoiClick?: (poi: Poi) => void;
}

function buildMarkerIcon(report: Report, categories?: Category[]): L.DivIcon {
  const meta = getCategoryMeta(report.category, categories);
  return L.divIcon({
    className: "",
    html: `<div class="zonda-marker" style="background:${meta.color}">${meta.icon}</div>`,
    iconSize: [34, 34],
    iconAnchor: [17, 17],
  });
}

function buildPoiIcon(poi: Poi): L.DivIcon {
  const meta = POI_META[poi.kind];
  return L.divIcon({
    className: "",
    html: `<div class="zonda-poi" style="--poi-ring:${meta.color}">${meta.emoji}</div>`,
    iconSize: [30, 30],
    iconAnchor: [15, 15],
  });
}

/** Weight fed into the heat layer, derived from Fire Radiative Power (MW). */
function frpToHeatWeight(frp: number | null): number {
  if (frp === null || frp === undefined) return 0.4;
  return Math.max(0.3, Math.min(frp / 100, 1));
}

export function MapView({
  reports,
  categories,
  userLocation,
  onMarkerClick,
  onLongPress,
  flyToTarget,
  hotspots,
  onHotspotClick,
  pois,
  onPoiClick,
}: MapViewProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<L.Map | null>(null);
  const streetLayerRef = useRef<L.TileLayer | null>(null);
  const satelliteLayerRef = useRef<L.TileLayer | null>(null);
  const [basemap, setBasemap] = useState(getStoredBasemap);
  const clusterRef = useRef<L.MarkerClusterGroup | null>(null);
  const userDotRef = useRef<L.Marker | null>(null);
  const markersById = useRef<Map<number, L.Marker>>(new Map());
  // Snapshot of the fields that affect marker rendering, so the sync effect
  // can skip setLatLng/setIcon for reports that haven't actually changed
  // (avoids up to 500 DOM icon replacements + re-cluster on every poll).
  const markerSnapshotById = useRef<Map<number, string>>(new Map());
  const hotspotPaneRef = useRef<L.LayerGroup | null>(null);
  const hotspotRendererRef = useRef<L.Canvas | null>(null);
  const hotspotMarkersById = useRef<Map<string, L.CircleMarker>>(new Map());
  const heatLayerRef = useRef<L.HeatLayer | null>(null);
  const poiPanesByKind = useRef<Partial<Record<Poi["kind"], L.LayerGroup>>>(
    {},
  );
  const poiMarkersById = useRef<Map<string, L.Marker>>(new Map());
  const poiSnapshotById = useRef<Map<string, string>>(new Map());
  const onMarkerClickRef = useRef(onMarkerClick);
  const onLongPressRef = useRef(onLongPress);
  const onHotspotClickRef = useRef(onHotspotClick);
  const onPoiClickRef = useRef(onPoiClick);

  onMarkerClickRef.current = onMarkerClick;
  onLongPressRef.current = onLongPress;
  onHotspotClickRef.current = onHotspotClick;
  onPoiClickRef.current = onPoiClick;

  // Init map once.
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      center: SALTA_CENTER,
      zoom: SALTA_DEFAULT_ZOOM,
      zoomControl: false,
      attributionControl: true,
      maxBounds: SALTA_MAX_BOUNDS,
      maxBoundsViscosity: 0.8,
      minZoom: 6,
    });

    // Both base layers are instantiated up front and toggled via
    // add/removeLayer (see the basemap-sync effect below) — no
    // L.control.layers, it doesn't fit the app's floating-control design.
    streetLayerRef.current = L.tileLayer(
      "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
      {
        maxZoom: MAP_MAX_ZOOM,
        attribution: "&copy; OpenStreetMap",
      },
    );

    // Esri World Imagery: free, no API key. Note the {z}/{y}/{x} order — this
    // is Esri's own tile scheme, not a typo. maxNativeZoom caps at 18 because
    // rural Salta imagery often has no native tiles past z17-18; Leaflet then
    // upscales the last available tile instead of requesting broken/grey
    // ones past that zoom.
    satelliteLayerRef.current = L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
      {
        maxZoom: MAP_MAX_ZOOM,
        maxNativeZoom: 18,
        attribution:
          "Tiles &copy; Esri &mdash; Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community",
      },
    );

    (basemap === "satellite" ? satelliteLayerRef.current : streetLayerRef.current).addTo(map);

    L.control.zoom({ position: "bottomright" }).addTo(map);

    // Dedicated pane for the province boundary outline, below every hotspot/POI pane.
    const boundaryPane = map.createPane("salta-boundary");
    boundaryPane.style.zIndex = "430";

    // NOTE: leaflet.heat (v0.2.0) hardcodes its canvas onto the built-in
    // overlayPane (z-index 400) and ignores any `pane` option passed to it.
    // overlayPane's default z-index (400) already sits below every custom
    // pane used here (430/450/460) and below markerPane (600), so the
    // required stacking order (heat < hotspot dots < POIs < reports) holds
    // without needing to fight the plugin's internals.

    // Dedicated canvas-rendered pane for FIRMS hotspots, kept below the
    // report marker pane (z-index 600) so citizen reports always sit on top.
    const hotspotPane = map.createPane("firms-hotspots");
    hotspotPane.style.zIndex = "450";
    hotspotRendererRef.current = L.canvas({
      pane: "firms-hotspots",
      tolerance: 10,
    });
    hotspotPaneRef.current = L.layerGroup().addTo(map);

    // Dedicated pane for POI markers: above hotspots, below citizen reports.
    const poiPane = map.createPane("pois");
    poiPane.style.zIndex = "460";
    poiPanesByKind.current = {
      bomberos: L.layerGroup().addTo(map),
      policia: L.layerGroup().addTo(map),
      veterinarias: L.layerGroup().addTo(map),
    };

    // Province boundary outline, fetched once; failures are silent since the
    // map is fully usable without it. `disposed` guards against the fetch
    // resolving after this map instance was torn down (fast unmount /
    // StrictMode double-invoke).
    let disposed = false;
    fetch("/salta-boundary.json")
      .then((res) => {
        if (!res.ok) throw new Error(`boundary fetch failed: ${res.status}`);
        return res.json();
      })
      .then((geojson) => {
        if (disposed) return;
        L.geoJSON(geojson, {
          pane: "salta-boundary",
          interactive: false,
          style: {
            color: "#C2570D",
            weight: 2,
            opacity: 0.55,
            fill: false,
            dashArray: "6 4",
          },
        }).addTo(map);
      })
      .catch(() => {
        // Network error, non-OK response, or JSON parse failure: skip silently.
      });

    const cluster = L.markerClusterGroup({
      maxClusterRadius: 50,
      spiderfyOnMaxZoom: true,
      showCoverageOnHover: false,
      iconCreateFunction: (c) =>
        L.divIcon({
          className: "",
          html: `<div class="zonda-cluster">${c.getChildCount()}</div>`,
          iconSize: [40, 40],
        }),
    });
    cluster.addTo(map);
    clusterRef.current = cluster;

    // Long-press to drop a report pin. Leaflet synthesizes contextmenu from
    // touch long-press, so this single handler covers phones and desktop
    // right-click.
    map.on("contextmenu", (e: L.LeafletMouseEvent) => {
      L.DomEvent.preventDefault(e.originalEvent);
      onLongPressRef.current(e.latlng.lat, e.latlng.lng);
    });

    mapRef.current = map;
    (window as unknown as { __zondaMap?: L.Map }).__zondaMap = map;

    return () => {
      disposed = true;
      map.remove();
      mapRef.current = null;
      streetLayerRef.current = null;
      satelliteLayerRef.current = null;
      clusterRef.current = null;
      hotspotPaneRef.current = null;
      hotspotRendererRef.current = null;
      hotspotMarkersById.current.clear();
      heatLayerRef.current = null;
      poiPanesByKind.current = {};
      poiMarkersById.current.clear();
      poiSnapshotById.current.clear();
    };
  }, []);

  // Swap the active base layer on toggle. Skipped on the mount render since
  // the init effect above already adds the correct starting layer — running
  // remove/addLayer here too would be a harmless but pointless extra DOM
  // touch, so this guards on the ref being populated by the OTHER layer.
  //
  // The "basemap-satellite" class (dark-mode filter exemption, see
  // index.css) is toggled imperatively via classList here rather than
  // through React's `className` prop: Leaflet calls addClass() on this same
  // container node during L.map() init to add its own classes
  // (leaflet-container, leaflet-touch, leaflet-fade-anim, ...). React's
  // className prop fully overwrites the `class` attribute on every render,
  // which would silently wipe those Leaflet-owned classes the moment this
  // component re-rendered with a different className string.
  useEffect(() => {
    const map = mapRef.current;
    const streetLayer = streetLayerRef.current;
    const satelliteLayer = satelliteLayerRef.current;
    if (!map || !streetLayer || !satelliteLayer) return;

    const [next, previous] =
      basemap === "satellite"
        ? [satelliteLayer, streetLayer]
        : [streetLayer, satelliteLayer];

    if (!map.hasLayer(next)) map.addLayer(next);
    if (map.hasLayer(previous)) map.removeLayer(previous);

    containerRef.current?.classList.toggle(
      "basemap-satellite",
      basemap === "satellite",
    );
  }, [basemap]);

  // Center on user location / province bounds once known.
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    if (userLocation) {
      map.setView(
        [userLocation.latitude, userLocation.longitude],
        SALTA_USER_ZOOM,
      );
      if (!userDotRef.current) {
        userDotRef.current = L.marker(
          [userLocation.latitude, userLocation.longitude],
          {
            icon: L.divIcon({
              className: "",
              html: `<div class="zonda-user-dot"></div>`,
              iconSize: [16, 16],
              iconAnchor: [8, 8],
            }),
            zIndexOffset: 1000,
            interactive: false,
          },
        ).addTo(map);
      } else {
        userDotRef.current.setLatLng([
          userLocation.latitude,
          userLocation.longitude,
        ]);
      }
    } else {
      map.fitBounds(SALTA_PROVINCE_BOUNDS);
    }
  }, [userLocation]);

  // Fly to a searched location.
  useEffect(() => {
    if (!flyToTarget || !mapRef.current) return;
    mapRef.current.flyTo([flyToTarget.lat, flyToTarget.lon], 16, {
      duration: 0.8,
    });
  }, [flyToTarget]);

  // Credit NASA FIRMS in the attribution control while the hotspot layer is on.
  const hotspotLayerActive = hotspots !== undefined;
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const attribution = map.attributionControl;
    const suffix = "NASA FIRMS";
    if (hotspotLayerActive) {
      attribution.addAttribution(suffix);
    } else {
      attribution.removeAttribution(suffix);
    }
    return () => {
      attribution.removeAttribution(suffix);
    };
  }, [hotspotLayerActive]);

  // Sync markers with report list.
  useEffect(() => {
    const cluster = clusterRef.current;
    if (!cluster) return;

    const nextIds = new Set(reports.map((r) => r.id));

    for (const [id, marker] of markersById.current) {
      if (!nextIds.has(id)) {
        cluster.removeLayer(marker);
        markersById.current.delete(id);
        markerSnapshotById.current.delete(id);
      }
    }

    for (const report of reports) {
      // Only category/lat/lon feed buildMarkerIcon + position; skip DOM work
      // when none of them changed since the last sync.
      const snapshot = `${report.category}|${report.latitude}|${report.longitude}`;
      const existing = markersById.current.get(report.id);
      if (existing) {
        if (markerSnapshotById.current.get(report.id) !== snapshot) {
          existing.setLatLng([report.latitude, report.longitude]);
          existing.setIcon(buildMarkerIcon(report, categories));
          markerSnapshotById.current.set(report.id, snapshot);
        }
        continue;
      }
      const marker = L.marker([report.latitude, report.longitude], {
        icon: buildMarkerIcon(report, categories),
      });
      marker.on("click", () => onMarkerClickRef.current(report));
      cluster.addLayer(marker);
      markersById.current.set(report.id, marker);
      markerSnapshotById.current.set(report.id, snapshot);
    }
  }, [reports, categories]);

  // Sync FIRMS hotspot circle markers, rendered on a dedicated canvas pane
  // below report markers/cluster so they never visually compete with reports.
  useEffect(() => {
    const map = mapRef.current;
    const pane = hotspotPaneRef.current;
    const renderer = hotspotRendererRef.current;
    if (!map || !pane || !renderer) return;

    const list = hotspots ?? [];
    const nextIds = new Set(list.map((h) => h.id));

    for (const [id, marker] of hotspotMarkersById.current) {
      if (!nextIds.has(id)) {
        pane.removeLayer(marker);
        hotspotMarkersById.current.delete(id);
      }
    }

    for (const hotspot of list) {
      const existing = hotspotMarkersById.current.get(hotspot.id);
      if (existing) continue; // hotspots are immutable satellite detections
      const marker = L.circleMarker([hotspot.latitude, hotspot.longitude], {
        renderer,
        pane: "firms-hotspots",
        radius: frpToRadius(hotspot.frp),
        fillColor: FIRMS_CONFIDENCE_COLOR[hotspot.confidence],
        fillOpacity: 0.75,
        color: "#7C2D12",
        weight: 1,
        opacity: 0.6,
      });
      marker.on("click", () => onHotspotClickRef.current?.(hotspot));
      pane.addLayer(marker);
      hotspotMarkersById.current.set(hotspot.id, marker);
    }
  }, [hotspots]);

  // Sync the FIRMS heat layer (reads the same hotspots prop as the circle
  // markers) so contiguous detections read as one visual "zone" instead of
  // isolated dots. Rebuilt via setLatLngs on data change, not recreated.
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    if (hotspots === undefined) {
      if (heatLayerRef.current) {
        map.removeLayer(heatLayerRef.current);
        heatLayerRef.current = null;
      }
      return;
    }

    const points: L.HeatLatLngTuple[] = hotspots.map((h) => [
      h.latitude,
      h.longitude,
      frpToHeatWeight(h.frp),
    ]);

    if (!heatLayerRef.current) {
      heatLayerRef.current = L.heatLayer(points, {
        radius: 22,
        blur: 18,
        minOpacity: 0.35,
        gradient: { 0.2: "#FBBF24", 0.5: "#F97316", 0.8: "#EF4444", 1: "#7F1D1D" },
      }).addTo(map);
    } else {
      heatLayerRef.current.setLatLngs(points);
    }
  }, [hotspots]);

  // Sync POI markers per kind, mirroring the report-marker snapshot-skip
  // pattern (POI data can change — name/phone/address — unlike hotspots).
  useEffect(() => {
    const panes = poiPanesByKind.current;
    const list = pois ?? [];
    const nextIds = new Set(list.map((p) => p.id));

    for (const [id, marker] of poiMarkersById.current) {
      if (!nextIds.has(id)) {
        marker.remove();
        poiMarkersById.current.delete(id);
        poiSnapshotById.current.delete(id);
      }
    }

    for (const poi of list) {
      const pane = panes[poi.kind];
      if (!pane) continue;
      const snapshot = `${poi.kind}|${poi.latitude}|${poi.longitude}`;
      const existing = poiMarkersById.current.get(poi.id);
      if (existing) {
        if (poiSnapshotById.current.get(poi.id) !== snapshot) {
          existing.setLatLng([poi.latitude, poi.longitude]);
          poiSnapshotById.current.set(poi.id, snapshot);
        }
        continue;
      }
      const marker = L.marker([poi.latitude, poi.longitude], {
        icon: buildPoiIcon(poi),
        pane: "pois",
      });
      marker.on("click", () => onPoiClickRef.current?.(poi));
      pane.addLayer(marker);
      poiMarkersById.current.set(poi.id, marker);
      poiSnapshotById.current.set(poi.id, snapshot);
    }
  }, [pois]);

  const hotspotLegendActive = hotspots !== undefined;
  const satelliteActive = basemap === "satellite";

  const toggleBasemap = () => {
    const next = satelliteActive ? "street" : "satellite";
    setStoredBasemap(next);
    setBasemap(next);
  };

  return (
    <div className="relative h-full w-full">
      <div
        ref={containerRef}
        // NOTE: "basemap-satellite" is toggled imperatively via classList in
        // the basemap-sync effect above, never through this className prop —
        // see that effect's comment for why.
        className="h-full w-full"
        role="application"
        aria-label="Mapa de reportes de emergencia en Salta"
      />
      {hotspotLegendActive && <FirmsLegend />}
      <div className="pointer-events-none absolute bottom-[calc(4.5rem+env(safe-area-inset-bottom))] right-3 z-[800]">
        <button
          type="button"
          onClick={toggleBasemap}
          aria-pressed={satelliteActive}
          aria-label={satelliteActive ? "Ver mapa de calles" : "Ver vista satelital"}
          title={satelliteActive ? "Vista mapa" : "Vista satelital"}
          className="pointer-events-auto flex h-11 w-11 items-center justify-center rounded-lg border border-black/[0.06] bg-white/95 text-lg text-ink-soft shadow-panel transition-colors hover:bg-black/5 dark:border-white/10 dark:bg-dusk-surface/95 dark:text-dusk-ink-soft dark:shadow-panel-dark dark:hover:bg-white/10"
        >
          <span aria-hidden>{satelliteActive ? "🗺️" : "🛰️"}</span>
        </button>
      </div>
    </div>
  );
}
