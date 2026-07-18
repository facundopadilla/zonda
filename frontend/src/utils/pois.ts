import type { PoiKind } from "../api/types";

export const POI_META: Record<
  PoiKind,
  { label: string; emoji: string; color: string }
> = {
  bomberos: { label: "Bomberos", emoji: "🚒", color: "#DC2626" },
  policia: { label: "Policía", emoji: "👮", color: "#2563EB" },
  veterinarias: { label: "Veterinarias", emoji: "🐾", color: "#0D9488" },
};
