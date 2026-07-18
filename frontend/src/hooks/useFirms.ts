import { useCallback, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { getFirmsHotspots, getFirmsStatus } from "../api/client";
import type { FirmsHours } from "../api/types";

const LAYER_STORAGE_KEY = "zonda:firms-layer-on";
const REFETCH_MS = 60_000;

export function useFirmsStatus() {
  return useQuery({
    queryKey: ["firms-status"],
    queryFn: getFirmsStatus,
    staleTime: Infinity,
    retry: 1,
  });
}

function getInitialLayerOn(): boolean {
  const stored = localStorage.getItem(LAYER_STORAGE_KEY);
  if (stored === "false") return false;
  return true;
}

/** Persisted on/off toggle for the FIRMS hotspot layer, defaulting to on. */
export function useFirmsLayerToggle() {
  const [layerOn, setLayerOnState] = useState<boolean>(getInitialLayerOn);

  const setLayerOn = useCallback((value: boolean) => {
    setLayerOnState(value);
    localStorage.setItem(LAYER_STORAGE_KEY, String(value));
  }, []);

  return { layerOn, setLayerOn };
}

export function useFirmsHotspots(enabled: boolean, hours: FirmsHours) {
  return useQuery({
    queryKey: ["firms-hotspots", hours],
    queryFn: () => getFirmsHotspots(hours),
    enabled,
    refetchInterval: () => (document.hidden ? false : REFETCH_MS),
    refetchIntervalInBackground: false,
  });
}
