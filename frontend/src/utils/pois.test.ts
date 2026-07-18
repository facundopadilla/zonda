import { describe, expect, it } from "vitest";
import { POI_META } from "./pois";

describe("POI_META", () => {
  it("maps bomberos to its label, emoji, and color", () => {
    expect(POI_META.bomberos).toEqual({
      label: "Bomberos",
      emoji: "🚒",
      color: "#DC2626",
    });
  });

  it("maps policia to its label, emoji, and color", () => {
    expect(POI_META.policia).toEqual({
      label: "Policía",
      emoji: "👮",
      color: "#2563EB",
    });
  });

  it("maps veterinarias to its label, emoji, and color", () => {
    expect(POI_META.veterinarias).toEqual({
      label: "Veterinarias",
      emoji: "🐾",
      color: "#0D9488",
    });
  });
});
