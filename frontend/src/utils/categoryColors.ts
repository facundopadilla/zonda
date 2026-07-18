import type { Category } from "../api/types";

/**
 * Fallback category metadata mirrored from the backend seed. Used only until
 * /api/categories resolves, and as a safety net for unknown slugs so markers
 * never render blank.
 */
export const FALLBACK_CATEGORIES: Category[] = [
  { slug: "incendio", name: "Incendio", icon: "🔥", color: "#EF4444" },
  { slug: "incendio-forestal", name: "Incendio forestal", icon: "🌲", color: "#DC2626" },
  { slug: "incendio-urbano", name: "Incendio urbano", icon: "🏠", color: "#F97316" },
  { slug: "humo", name: "Humo", icon: "💨", color: "#6B7280" },
  { slug: "poste-caido", name: "Poste caído", icon: "⚡", color: "#EAB308" },
  { slug: "arbol-caido", name: "Árbol caído", icon: "🌳", color: "#16A34A" },
  { slug: "cable-tension", name: "Cable con tensión", icon: "🔌", color: "#F59E0B" },
  { slug: "corte-calle", name: "Corte de calle", icon: "🚧", color: "#FB923C" },
  { slug: "corte-ruta", name: "Corte de ruta", icon: "🛣️", color: "#A16207" },
  { slug: "accidente", name: "Accidente", icon: "🚗", color: "#3B82F6" },
  { slug: "corte-energia", name: "Corte de energía", icon: "🔦", color: "#8B5CF6" },
  { slug: "animal-suelto", name: "Animal suelto", icon: "🐄", color: "#10B981" },
  { slug: "animal-herido", name: "Animal herido", icon: "🐾", color: "#EC4899" },
  { slug: "otro", name: "Otro", icon: "❗", color: "#64748B" },
];

const bySlug = new Map(FALLBACK_CATEGORIES.map((c) => [c.slug, c]));

export function getCategoryMeta(
  slug: string,
  categories?: Category[],
): Category {
  const found = categories?.find((c) => c.slug === slug);
  if (found) return found;
  return (
    bySlug.get(slug) ?? {
      slug,
      name: slug,
      icon: "❗",
      color: "#64748B",
    }
  );
}

export const SEVERITY_LABEL: Record<string, string> = {
  low: "Bajo",
  medium: "Medio",
  high: "Alto",
  critical: "Crítico",
};

export const SEVERITY_COLOR: Record<string, string> = {
  low: "#65A30D",
  medium: "#EAB308",
  high: "#F97316",
  critical: "#DC2626",
};

export const STATUS_LABEL: Record<string, string> = {
  pending: "Pendiente",
  verified: "Verificado",
  resolved: "Resuelto",
  dismissed: "Descartado",
};
