"""Generates the Zonda app icon set.

Draws a rounded-square badge with a deep dusk-to-ember gradient, a stylized
white wind swirl (the Zonda wind) crossed by a small flame mark (the hazard
being reported), using only PIL primitives — no external assets.

Run with: uv run --with pillow python scripts/gen_icons.py
Outputs (relative to this script's parent dir, i.e. frontend/public/icons/):
  icon-192.png, icon-512.png, icon-maskable-512.png, apple-touch-icon.png
"""

from __future__ import annotations

import math
import os

from PIL import Image, ImageDraw, ImageFilter

OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "public", "icons")

# Palette pulled from the app's design tokens.
DUSK = (20, 23, 28)  # #14171C
DUSK_SURFACE = (28, 32, 40)  # #1C2028
EMBER = (249, 115, 22)  # #F97316
EMBER_DIM = (194, 87, 13)  # #C2570D
WHITE = (255, 255, 255)


def lerp(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))  # type: ignore[return-value]


def draw_gradient_square(size: int, radius_ratio: float) -> Image.Image:
    """Diagonal gradient background from dusk (top-left) to ember (bottom-right),
    clipped to a rounded square."""
    base = Image.new("RGB", (size, size), DUSK)
    px = base.load()
    for y in range(size):
        for x in range(size):
            t = (x + y) / (2 * size)
            # Bias the gradient so most of the badge stays dark and the ember
            # glow only dominates the bottom-right corner (fire emerging from dusk).
            t = min(1.0, t ** 1.6 * 1.35)
            if t < 0.6:
                color = lerp(DUSK, DUSK_SURFACE, t / 0.6)
            else:
                color = lerp(DUSK_SURFACE, EMBER_DIM, (t - 0.6) / 0.4)
            px[x, y] = color

    mask = Image.new("L", (size, size), 0)
    mask_draw = ImageDraw.Draw(mask)
    radius = int(size * radius_ratio)
    mask_draw.rounded_rectangle([0, 0, size - 1, size - 1], radius=radius, fill=255)

    result = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    result.paste(base, (0, 0), mask)
    return result


def draw_wind_swirl(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, width: int) -> None:
    """Three concentric open arcs sweeping the same direction — the Zonda gust."""
    for i, (radius_factor, span, start_offset) in enumerate(
        [(1.0, 230, -20), (0.68, 200, 10), (0.38, 160, 40)]
    ):
        radius = r * radius_factor
        start = start_offset
        end = start + span
        bbox = [cx - radius, cy - radius, cx + radius, cy + radius]
        alpha = 255 - i * 35
        draw.arc(bbox, start=start, end=end, fill=(255, 255, 255, alpha), width=width)


def draw_flame(draw: ImageDraw.ImageDraw, cx: float, cy: float, scale: float) -> None:
    """Simple stylized flame using layered teardrop polygons."""
    outer = [
        (cx, cy - 1.05 * scale),
        (cx + 0.55 * scale, cy - 0.25 * scale),
        (cx + 0.5 * scale, cy + 0.45 * scale),
        (cx, cy + 0.95 * scale),
        (cx - 0.5 * scale, cy + 0.45 * scale),
        (cx - 0.55 * scale, cy - 0.25 * scale),
    ]
    draw.polygon(outer, fill=(255, 255, 255, 235))

    inner_scale = scale * 0.55
    inner_cy = cy + 0.18 * scale
    inner = [
        (cx, inner_cy - 0.75 * inner_scale),
        (cx + 0.4 * inner_scale, inner_cy),
        (cx, inner_cy + 0.7 * inner_scale),
        (cx - 0.4 * inner_scale, inner_cy),
    ]
    draw.polygon(inner, fill=(*EMBER, 255))


def build_icon(size: int, radius_ratio: float, maskable: bool = False) -> Image.Image:
    canvas = draw_gradient_square(size, radius_ratio)
    overlay = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    cx, cy = size / 2, size / 2
    # Maskable icons need extra safe-zone padding (content within ~80% circle).
    content_scale = 0.30 if maskable else 0.34
    swirl_radius = size * content_scale

    draw_wind_swirl(draw, cx, cy - size * 0.03, swirl_radius, width=max(2, int(size * 0.045)))
    draw_flame(draw, cx, cy + size * 0.10, scale=size * 0.16)

    overlay = overlay.filter(ImageFilter.GaussianBlur(radius=size * 0.0008))
    canvas.alpha_composite(overlay)
    return canvas


def build_apple_touch_icon(size: int = 180) -> Image.Image:
    # Apple touch icons should NOT have transparency and use a smaller radius
    # since iOS applies its own mask.
    icon = build_icon(size, radius_ratio=0.22)
    flat = Image.new("RGB", (size, size), DUSK)
    flat.paste(icon, (0, 0), icon)
    return flat


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)

    build_icon(192, radius_ratio=0.22).save(os.path.join(OUT_DIR, "icon-192.png"))
    build_icon(512, radius_ratio=0.22).save(os.path.join(OUT_DIR, "icon-512.png"))
    build_icon(512, radius_ratio=0.0, maskable=True).save(
        os.path.join(OUT_DIR, "icon-maskable-512.png")
    )
    build_apple_touch_icon(180).save(os.path.join(OUT_DIR, "apple-touch-icon.png"))

    print(f"Icons written to {OUT_DIR}")


if __name__ == "__main__":
    main()
