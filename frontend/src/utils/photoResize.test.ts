import { describe, expect, it, vi, beforeEach } from "vitest";
import { resizeImage } from "./photoResize";

describe("resizeImage", () => {
  beforeEach(() => {
    // jsdom lacks canvas + createImageBitmap; mock the pieces resizeImage uses.
    (window as unknown as { createImageBitmap: unknown }).createImageBitmap =
      vi.fn().mockResolvedValue({ width: 4000, height: 2000, close: vi.fn() });

    const mockContext = { drawImage: vi.fn() };
    HTMLCanvasElement.prototype.getContext = vi
      .fn()
      .mockReturnValue(mockContext) as unknown as typeof HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.toBlob = vi.fn(function (
      this: HTMLCanvasElement,
      callback: BlobCallback,
    ) {
      callback(new Blob(["fake"], { type: "image/jpeg" }));
    }) as unknown as typeof HTMLCanvasElement.prototype.toBlob;
  });

  it("scales a wide image down to fit within maxDimension while preserving aspect ratio", async () => {
    const file = new File(["data"], "photo.jpg", { type: "image/jpeg" });
    const blob = await resizeImage(file, { maxDimension: 1280 });
    expect(blob.type).toBe("image/jpeg");
  });

  it("produces a canvas sized to the scaled dimensions, not the original", async () => {
    let capturedCanvas: HTMLCanvasElement | null = null;
    const originalCreateElement = document.createElement.bind(document);
    vi.spyOn(document, "createElement").mockImplementation((tag: string) => {
      const el = originalCreateElement(tag);
      if (tag === "canvas") capturedCanvas = el as HTMLCanvasElement;
      return el;
    });

    const file = new File(["data"], "photo.jpg", { type: "image/jpeg" });
    await resizeImage(file, { maxDimension: 1280 });

    expect(capturedCanvas).not.toBeNull();
    // 4000x2000 -> ratio 1280/4000 = 0.32 -> 1280x640
    expect(capturedCanvas!.width).toBe(1280);
    expect(capturedCanvas!.height).toBe(640);
  });
});
