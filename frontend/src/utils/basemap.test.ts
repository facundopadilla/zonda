import { beforeEach, describe, expect, it } from "vitest";
import { getStoredBasemap, setStoredBasemap } from "./basemap";

describe("basemap persistence", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it("defaults to street when nothing is stored", () => {
    expect(getStoredBasemap()).toBe("street");
  });

  it("persists and reads back satellite", () => {
    setStoredBasemap("satellite");
    expect(getStoredBasemap()).toBe("satellite");
  });

  it("persists and reads back street after switching from satellite", () => {
    setStoredBasemap("satellite");
    setStoredBasemap("street");
    expect(getStoredBasemap()).toBe("street");
  });

  it("falls back to street for garbage values written directly to storage", () => {
    localStorage.setItem("zonda:basemap", "not-a-real-basemap");
    expect(getStoredBasemap()).toBe("street");
  });
});
