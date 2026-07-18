import type { FirmsConfidence } from "../api/types";

export const FIRMS_CONFIDENCE_LABEL: Record<FirmsConfidence, string> = {
  low: "Confianza baja",
  nominal: "Confianza media",
  high: "Confianza alta",
};

export const FIRMS_CONFIDENCE_COLOR: Record<FirmsConfidence, string> = {
  low: "#FBBF24",
  nominal: "#F97316",
  high: "#EF4444",
};

const MIN_RADIUS = 8;
const MAX_RADIUS = 18;
const DEFAULT_RADIUS = 9;
// FRP values above this are considered "very intense" and clamp to MAX_RADIUS.
const FRP_SCALE_MAX = 200;

/**
 * Scales Fire Radiative Power (MW) to a marker radius in pixels, clamped to
 * [MIN_RADIUS, MAX_RADIUS]. Null FRP (not reported by the sensor) falls back
 * to DEFAULT_RADIUS.
 */
export function frpToRadius(frp: number | null): number {
  if (frp === null) return DEFAULT_RADIUS;
  const clamped = Math.max(0, Math.min(frp, FRP_SCALE_MAX));
  const ratio = clamped / FRP_SCALE_MAX;
  return MIN_RADIUS + ratio * (MAX_RADIUS - MIN_RADIUS);
}
