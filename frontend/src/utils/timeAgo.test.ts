import { describe, expect, it } from "vitest";
import { timeAgo } from "./timeAgo";

describe("timeAgo", () => {
  const now = new Date("2026-07-17T12:00:00Z");

  it("returns 'recién' for very recent timestamps", () => {
    const ts = new Date(now.getTime() - 2_000).toISOString();
    expect(timeAgo(ts, now)).toBe("recién");
  });

  it("formats seconds", () => {
    const ts = new Date(now.getTime() - 30_000).toISOString();
    expect(timeAgo(ts, now)).toBe("hace 30 seg");
  });

  it("formats minutes", () => {
    const ts = new Date(now.getTime() - 12 * 60_000).toISOString();
    expect(timeAgo(ts, now)).toBe("hace 12 min");
  });

  it("formats hours", () => {
    const ts = new Date(now.getTime() - 3 * 3_600_000).toISOString();
    expect(timeAgo(ts, now)).toBe("hace 3 h");
  });

  it("formats days", () => {
    const ts = new Date(now.getTime() - 2 * 86_400_000).toISOString();
    expect(timeAgo(ts, now)).toBe("hace 2 d");
  });

  it("formats months", () => {
    const ts = new Date(now.getTime() - 65 * 86_400_000).toISOString();
    expect(timeAgo(ts, now)).toBe("hace 2 meses");
  });

  it("formats a single month without plural", () => {
    const ts = new Date(now.getTime() - 35 * 86_400_000).toISOString();
    expect(timeAgo(ts, now)).toBe("hace 1 mes");
  });

  it("formats years", () => {
    const ts = new Date(now.getTime() - 400 * 86_400_000).toISOString();
    expect(timeAgo(ts, now)).toBe("hace 1 año");
  });
});
