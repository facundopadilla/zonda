import { afterEach, describe, expect, it, vi } from "vitest";
import {
  confirmReport,
  createReport,
  getReports,
  geocodeSearch,
  getFirmsStatus,
  getFirmsHotspots,
  getFireHistory,
} from "./client";

function mockFetchOnce(body: unknown, ok = true, status = 200) {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({
      ok,
      status,
      statusText: "OK",
      json: async () => body,
      blob: async () => new Blob(),
    }),
  );
}

describe("api client URL building", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("builds /api/reports with only the provided query params", async () => {
    mockFetchOnce([]);
    await getReports({ category: "incendio", hours: 24 });
    const [url] = (fetch as unknown as ReturnType<typeof vi.fn>).mock.calls[0];
    expect(url).toBe("/api/reports?category=incendio&hours=24");
  });

  it("omits query string entirely when no filters are given", async () => {
    mockFetchOnce([]);
    await getReports({});
    const [url] = (fetch as unknown as ReturnType<typeof vi.fn>).mock.calls[0];
    expect(url).toBe("/api/reports");
  });

  it("encodes the geocode search query", async () => {
    mockFetchOnce([]);
    await geocodeSearch("Av. Belgrano 123, Salta");
    const [url] = (fetch as unknown as ReturnType<typeof vi.fn>).mock.calls[0];
    expect(url).toBe(
      "/api/geocode/search?q=Av.%20Belgrano%20123%2C%20Salta",
    );
  });

  it("posts a multipart form for report creation with defaulted severity", async () => {
    mockFetchOnce({ id: 1 }, true, 201);
    await createReport({
      category: "humo",
      latitude: -24.79,
      longitude: -65.41,
    });
    const [url, init] = (fetch as unknown as ReturnType<typeof vi.fn>).mock
      .calls[0];
    expect(url).toBe("/api/reports");
    expect(init.method).toBe("POST");
    const form = init.body as FormData;
    expect(form.get("category")).toBe("humo");
    expect(form.get("severity")).toBe("medium");
  });

  it("posts to the confirm endpoint for the given id", async () => {
    mockFetchOnce({ confirmations: 3 });
    await confirmReport(42);
    const [url, init] = (fetch as unknown as ReturnType<typeof vi.fn>).mock
      .calls[0];
    expect(url).toBe("/api/reports/42/confirm");
    expect(init.method).toBe("POST");
  });

  it("fetches firms status from the status endpoint", async () => {
    mockFetchOnce({ enabled: true });
    await getFirmsStatus();
    const [url] = (fetch as unknown as ReturnType<typeof vi.fn>).mock.calls[0];
    expect(url).toBe("/api/firms/status");
  });

  it("builds the firms hotspots URL with the given hours", async () => {
    mockFetchOnce({ updated_at: "2026-07-18T00:00:00Z", hotspots: [] });
    await getFirmsHotspots(48);
    const [url] = (fetch as unknown as ReturnType<typeof vi.fn>).mock.calls[0];
    expect(url).toBe("/api/firms/hotspots?hours=48");
  });

  it("omits the fire-history query string when no params are given", async () => {
    mockFetchOnce({ events: [], next_before: null });
    await getFireHistory();
    const [url] = (fetch as unknown as ReturnType<typeof vi.fn>).mock.calls[0];
    expect(url).toBe("/api/fire-history");
  });

  it("builds the fire-history URL with before and limit", async () => {
    mockFetchOnce({ events: [], next_before: null });
    await getFireHistory({ before: "2026-07-17T09:00:00Z", limit: 20 });
    const [url] = (fetch as unknown as ReturnType<typeof vi.fn>).mock.calls[0];
    expect(url).toBe(
      "/api/fire-history?before=2026-07-17T09%3A00%3A00Z&limit=20",
    );
  });
});
