import { useCallback, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { getPois } from "../api/client";
import type { PoiKind } from "../api/types";

const LAYER_STORAGE_PREFIX = "zonda:poi-layer-";
const POI_KINDS: PoiKind[] = ["bomberos", "policia", "veterinarias"];

function getInitialToggleOn(kind: PoiKind): boolean {
  const stored = localStorage.getItem(`${LAYER_STORAGE_PREFIX}${kind}`);
  return stored === "true";
}

function getInitialToggles(): Record<PoiKind, boolean> {
  return {
    bomberos: getInitialToggleOn("bomberos"),
    policia: getInitialToggleOn("policia"),
    veterinarias: getInitialToggleOn("veterinarias"),
  };
}

/** Persisted on/off toggle per POI kind, defaulting all three to off. */
export function usePoiLayerToggles() {
  const [toggles, setToggles] =
    useState<Record<PoiKind, boolean>>(getInitialToggles);

  const toggle = useCallback((kind: PoiKind) => {
    setToggles((prev) => {
      const next = { ...prev, [kind]: !prev[kind] };
      localStorage.setItem(
        `${LAYER_STORAGE_PREFIX}${kind}`,
        String(next[kind]),
      );
      return next;
    });
  }, []);

  return { toggles, toggle };
}

export function anyPoiLayerOn(toggles: Record<PoiKind, boolean>): boolean {
  return POI_KINDS.some((kind) => toggles[kind]);
}

export function usePois(enabled: boolean) {
  return useQuery({
    queryKey: ["pois"],
    queryFn: getPois,
    enabled,
    staleTime: 3_600_000,
    retry: 2,
    refetchOnWindowFocus: false,
  });
}
