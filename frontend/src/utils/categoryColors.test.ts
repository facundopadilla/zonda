import { describe, expect, it } from "vitest";
import { getCategoryMeta, FALLBACK_CATEGORIES } from "./categoryColors";

describe("getCategoryMeta", () => {
  it("returns metadata from the provided categories list when present", () => {
    const categories = [
      { slug: "incendio", name: "Fuego custom", icon: "🔥", color: "#000000" },
    ];
    expect(getCategoryMeta("incendio", categories)).toEqual(categories[0]);
  });

  it("falls back to the seeded category list when none provided", () => {
    const meta = getCategoryMeta("humo");
    expect(meta.name).toBe("Humo");
    expect(meta.icon).toBe("💨");
  });

  it("falls back to the seeded list when the slug is absent from the provided list", () => {
    const meta = getCategoryMeta("arbol-caido", []);
    expect(meta.name).toBe("Árbol caído");
  });

  it("returns a safe default for unknown slugs so markers never render blank", () => {
    const meta = getCategoryMeta("categoria-inexistente");
    expect(meta.icon).toBe("❗");
    expect(meta.name).toBe("categoria-inexistente");
  });

  it("keeps the fallback list in sync with the contract's category count", () => {
    expect(FALLBACK_CATEGORIES).toHaveLength(14);
  });
});
