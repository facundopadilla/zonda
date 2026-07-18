export const SALTA_CENTER: [number, number] = [-24.7883, -65.4106];
export const SALTA_DEFAULT_ZOOM = 13;
export const SALTA_USER_ZOOM = 15;

export const SALTA_PROVINCE_BOUNDS: [[number, number], [number, number]] = [
  [-26.5, -68.8],
  [-21.9, -62.0],
];

export const LAT_MIN = -26.9;
export const LAT_MAX = -21.6;
export const LON_MIN = -69.0;
export const LON_MAX = -61.6;

export function isWithinSalta(lat: number, lon: number): boolean {
  return lat >= LAT_MIN && lat <= LAT_MAX && lon >= LON_MIN && lon <= LON_MAX;
}

// Padded panning limit for the map (0.8° beyond the province bbox), so users
// can still see context just outside Salta without panning away entirely.
const MAX_BOUNDS_PADDING_DEG = 0.8;
export const SALTA_MAX_BOUNDS: [[number, number], [number, number]] = [
  [LAT_MIN - MAX_BOUNDS_PADDING_DEG, LON_MIN - MAX_BOUNDS_PADDING_DEG],
  [LAT_MAX + MAX_BOUNDS_PADDING_DEG, LON_MAX + MAX_BOUNDS_PADDING_DEG],
];
