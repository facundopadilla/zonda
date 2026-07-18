import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { FireHistorySheet } from "./FireHistorySheet";
import * as client from "../api/client";
import type { FireHistoryResponse } from "../api/types";

function renderWithClient(ui: React.ReactElement) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>{ui}</QueryClientProvider>,
  );
}

const PAGE_1: FireHistoryResponse = {
  events: [
    {
      occurred_at: "2026-07-18T14:00:00Z",
      kind: "firms_new",
      count: 3,
      fires: [
        { latitude: -24.7, longitude: -65.4, frp: 12.5, confidence: "high" },
        { latitude: -24.71, longitude: -65.41, frp: 8.1, confidence: "nominal" },
        { latitude: -24.72, longitude: -65.42, frp: null, confidence: "low" },
      ],
    },
    {
      occurred_at: "2026-07-18T10:00:00Z",
      kind: "citizen_new",
      report: {
        id: 1,
        category: "incendio",
        severity: "high",
        address: "Av. Belgrano 123",
        latitude: -24.79,
        longitude: -65.41,
      },
    },
  ],
  next_before: "2026-07-17T09:00:00Z",
};

const PAGE_2: FireHistoryResponse = {
  events: [
    {
      occurred_at: "2026-07-17T09:00:00Z",
      kind: "firms_extinguished",
      count: 1,
      fires: [{ latitude: -24.7, longitude: -65.4, frp: null, confidence: "high" }],
    },
    {
      occurred_at: "2026-07-16T08:00:00Z",
      kind: "citizen_resolved",
      report: {
        id: 2,
        category: "humo",
        severity: "low",
        address: null,
        latitude: -24.8,
        longitude: -65.4,
      },
    },
  ],
  next_before: null,
};

describe("FireHistorySheet", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.useRealTimers();
  });

  it("renders grouped entries from a mocked two-page response", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    vi.setSystemTime(new Date("2026-07-18T14:32:00Z"));
    vi.spyOn(client, "getFireHistory").mockResolvedValue(PAGE_1);

    renderWithClient(
      <FireHistorySheet
        open
        onClose={vi.fn()}
        categories={undefined}
        onFocusLocation={vi.fn()}
      />,
    );

    expect(await screen.findByText("🔴 3 focos nuevos detectados")).toBeInTheDocument();
    expect(screen.getByText(/Reporte: Incendio — Av\. Belgrano 123/)).toBeInTheDocument();
    expect(screen.getByText("NASA FIRMS")).toBeInTheDocument();
    expect(screen.getByText("Hoy")).toBeInTheDocument();
  });

  it("uses singular copy for a single new focus", async () => {
    vi.spyOn(client, "getFireHistory").mockResolvedValue({
      events: [
        {
          occurred_at: "2026-07-18T14:00:00Z",
          kind: "firms_new",
          count: 1,
          fires: [{ latitude: -24.7, longitude: -65.4, frp: 12.5, confidence: "high" }],
        },
      ],
      next_before: null,
    });

    renderWithClient(
      <FireHistorySheet
        open
        onClose={vi.fn()}
        categories={undefined}
        onFocusLocation={vi.fn()}
      />,
    );

    expect(await screen.findByText("🔴 1 foco nuevo detectado")).toBeInTheDocument();
  });

  it("uses singular copy for a single extinguished focus", async () => {
    vi.spyOn(client, "getFireHistory").mockResolvedValue({
      events: [
        {
          occurred_at: "2026-07-18T14:00:00Z",
          kind: "firms_extinguished",
          count: 1,
          fires: [{ latitude: -24.7, longitude: -65.4, frp: null, confidence: "high" }],
        },
      ],
      next_before: null,
    });

    renderWithClient(
      <FireHistorySheet
        open
        onClose={vi.fn()}
        categories={undefined}
        onFocusLocation={vi.fn()}
      />,
    );

    expect(await screen.findByText("🟢 1 foco apagado")).toBeInTheDocument();
  });

  it("renders the empty state when there are no events", async () => {
    vi.spyOn(client, "getFireHistory").mockResolvedValue({
      events: [],
      next_before: null,
    });

    renderWithClient(
      <FireHistorySheet
        open
        onClose={vi.fn()}
        categories={undefined}
        onFocusLocation={vi.fn()}
      />,
    );

    expect(await screen.findByText("Sin novedades por ahora.")).toBeInTheDocument();
  });

  it("does not fetch while closed", () => {
    const spy = vi.spyOn(client, "getFireHistory").mockResolvedValue(PAGE_1);

    renderWithClient(
      <FireHistorySheet
        open={false}
        onClose={vi.fn()}
        categories={undefined}
        onFocusLocation={vi.fn()}
      />,
    );

    expect(spy).not.toHaveBeenCalled();
  });

  it("shows a Cargar más button when hasNextPage, and calls fetchNextPage on click", async () => {
    const spy = vi
      .spyOn(client, "getFireHistory")
      .mockResolvedValueOnce(PAGE_1)
      .mockResolvedValueOnce(PAGE_2);

    renderWithClient(
      <FireHistorySheet
        open
        onClose={vi.fn()}
        categories={undefined}
        onFocusLocation={vi.fn()}
      />,
    );

    const loadMore = await screen.findByRole("button", { name: "Cargar más" });
    fireEvent.click(loadMore);

    await waitFor(() => expect(spy).toHaveBeenCalledTimes(2));
    expect(spy).toHaveBeenNthCalledWith(2, { before: "2026-07-17T09:00:00Z" });
    expect(await screen.findByText("🟢 1 foco apagado")).toBeInTheDocument();
  });

  it("pans the map and closes the sheet when a firms entry is tapped", async () => {
    vi.spyOn(client, "getFireHistory").mockResolvedValue(PAGE_1);
    const onFocusLocation = vi.fn();
    const onClose = vi.fn();

    renderWithClient(
      <FireHistorySheet
        open
        onClose={onClose}
        categories={undefined}
        onFocusLocation={onFocusLocation}
      />,
    );

    const entry = await screen.findByText("🔴 3 focos nuevos detectados");
    fireEvent.click(entry.closest("button")!);

    expect(onFocusLocation).toHaveBeenCalledTimes(1);
    const [lat, lon] = onFocusLocation.mock.calls[0];
    expect(lat).toBeCloseTo(-24.71, 5);
    expect(lon).toBeCloseTo(-65.41, 5);
    expect(onClose).toHaveBeenCalled();
  });

  it("pans the map to the report coords when a citizen entry is tapped", async () => {
    vi.spyOn(client, "getFireHistory").mockResolvedValue(PAGE_1);
    const onFocusLocation = vi.fn();

    renderWithClient(
      <FireHistorySheet
        open
        onClose={vi.fn()}
        categories={undefined}
        onFocusLocation={onFocusLocation}
      />,
    );

    const entry = await screen.findByText(/Reporte: Incendio — Av\. Belgrano 123/);
    fireEvent.click(entry.closest("button")!);

    expect(onFocusLocation).toHaveBeenCalledWith(-24.79, -65.41);
  });

  it("falls back to short coords when a citizen report has no address", async () => {
    vi.spyOn(client, "getFireHistory").mockResolvedValue({
      events: [
        {
          occurred_at: "2026-07-18T14:00:00Z",
          kind: "citizen_new",
          report: {
            id: 3,
            category: "humo",
            severity: "medium",
            address: null,
            latitude: -24.8,
            longitude: -65.4,
          },
        },
      ],
      next_before: null,
    });

    renderWithClient(
      <FireHistorySheet
        open
        onClose={vi.fn()}
        categories={undefined}
        onFocusLocation={vi.fn()}
      />,
    );

    expect(await screen.findByText(/Reporte: Humo — -24\.800, -65\.400/)).toBeInTheDocument();
  });

  it("renders resolved citizen report copy", async () => {
    vi.spyOn(client, "getFireHistory").mockResolvedValue({
      events: [
        {
          occurred_at: "2026-07-18T14:00:00Z",
          kind: "citizen_resolved",
          report: {
            id: 4,
            category: "incendio-urbano",
            severity: "medium",
            address: "Calle X 45",
            latitude: -24.8,
            longitude: -65.4,
          },
        },
      ],
      next_before: null,
    });

    renderWithClient(
      <FireHistorySheet
        open
        onClose={vi.fn()}
        categories={undefined}
        onFocusLocation={vi.fn()}
      />,
    );

    expect(
      await screen.findByText("✅ Reporte resuelto: Incendio urbano"),
    ).toBeInTheDocument();
  });

  it("renders the error state via the query error flag", async () => {
    vi.spyOn(client, "getFireHistory").mockRejectedValue(new Error("boom"));

    renderWithClient(
      <FireHistorySheet
        open
        onClose={vi.fn()}
        categories={undefined}
        onFocusLocation={vi.fn()}
      />,
    );

    expect(
      await screen.findByText("No pudimos cargar el historial. Probá de nuevo más tarde."),
    ).toBeInTheDocument();
  });

  it("renders a time element with the ISO occurred_at as dateTime", async () => {
    vi.spyOn(client, "getFireHistory").mockResolvedValue(PAGE_1);

    const { container } = renderWithClient(
      <FireHistorySheet
        open
        onClose={vi.fn()}
        categories={undefined}
        onFocusLocation={vi.fn()}
      />,
    );

    await screen.findByText("🔴 3 focos nuevos detectados");
    const time = container.querySelector("time");
    expect(time?.getAttribute("datetime")).toBe("2026-07-18T14:00:00Z");
  });
});
