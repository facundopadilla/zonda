export type Basemap = "street" | "satellite";

const STORAGE_KEY = "zonda:basemap";

/**
 * Reads the persisted basemap choice. Defaults to "street" — satellite tiles
 * are heavier, and the product principle is "works on the worst phone in the
 * province" (see PRODUCT.md), so users must opt in to the imagery layer.
 */
export function getStoredBasemap(): Basemap {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    return stored === "satellite" ? "satellite" : "street";
  } catch {
    return "street";
  }
}

/** Persists the basemap choice. Silently no-ops if storage is unavailable. */
export function setStoredBasemap(basemap: Basemap): void {
  try {
    localStorage.setItem(STORAGE_KEY, basemap);
  } catch {
    // Private browsing / storage quota — the toggle still works in-session.
  }
}
