import { describe, expect, it } from "vitest";
import {
  FIRMS_CONFIDENCE_COLOR,
  FIRMS_CONFIDENCE_LABEL,
  frpToRadius,
} from "./firms";

describe("FIRMS confidence mapping", () => {
  it("maps each confidence level to its Spanish label", () => {
    expect(FIRMS_CONFIDENCE_LABEL.high).toBe("Confianza alta");
    expect(FIRMS_CONFIDENCE_LABEL.nominal).toBe("Confianza media");
    expect(FIRMS_CONFIDENCE_LABEL.low).toBe("Confianza baja");
  });

  it("maps each confidence level to a distinct color", () => {
    expect(FIRMS_CONFIDENCE_COLOR.high).toBe("#EF4444");
    expect(FIRMS_CONFIDENCE_COLOR.nominal).toBe("#F97316");
    expect(FIRMS_CONFIDENCE_COLOR.low).toBe("#FBBF24");
  });
});

describe("frpToRadius", () => {
  it("returns the default radius when frp is null", () => {
    expect(frpToRadius(null)).toBe(9);
  });

  it("clamps very small frp values to the minimum radius", () => {
    expect(frpToRadius(0)).toBe(8);
    expect(frpToRadius(-3)).toBe(8);
  });

  it("clamps very large frp values to the maximum radius", () => {
    expect(frpToRadius(100000)).toBe(18);
  });

  it("scales moderate frp values between the min and max radius", () => {
    const r = frpToRadius(50);
    expect(r).toBeGreaterThan(8);
    expect(r).toBeLessThan(18);
  });
});
