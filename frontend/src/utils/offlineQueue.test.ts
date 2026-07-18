import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { enqueueReport, flushQueue, getQueueLength } from "./offlineQueue";

describe("offlineQueue", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("starts empty", () => {
    expect(getQueueLength()).toBe(0);
  });

  it("enqueues a report without a photo and reports queue length", async () => {
    await enqueueReport({
      category: "incendio",
      latitude: -24.79,
      longitude: -65.41,
      severity: "high",
    });
    expect(getQueueLength()).toBe(1);
  });

  it("flushes queued reports by calling createReport (mocked fetch) and clears on success", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        status: 201,
        json: async () => ({ id: 1 }),
      }),
    );

    await enqueueReport({
      category: "incendio",
      latitude: -24.79,
      longitude: -65.41,
      severity: "high",
    });
    expect(getQueueLength()).toBe(1);

    const result = await flushQueue();
    expect(result.sent).toBe(1);
    expect(result.failed).toBe(0);
    expect(getQueueLength()).toBe(0);
  });

  it("keeps failed items in the queue for retry", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new TypeError("network error")),
    );

    await enqueueReport({
      category: "humo",
      latitude: -24.79,
      longitude: -65.41,
      severity: "medium",
    });

    const result = await flushQueue();
    expect(result.sent).toBe(0);
    expect(result.failed).toBe(1);
    expect(getQueueLength()).toBe(1);
  });

  it("guards against overlapping flush calls", async () => {
    let resolveCount = 0;
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation(
        () =>
          new Promise((resolve) => {
            setTimeout(() => {
              resolveCount += 1;
              resolve({ ok: true, status: 201, json: async () => ({ id: resolveCount }) });
            }, 20);
          }),
      ),
    );

    await enqueueReport({
      category: "incendio",
      latitude: -24.79,
      longitude: -65.41,
      severity: "high",
    });

    const [first, second] = await Promise.all([flushQueue(), flushQueue()]);
    // Only one of the two overlapping calls should have actually processed the queue.
    const totalHandled = first.sent + first.failed + second.sent + second.failed;
    expect(totalHandled).toBeLessThanOrEqual(1);
  });
});
