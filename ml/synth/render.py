"""Low-level rendering helpers: font loading (works with non-ASCII paths) and seven-segment glyphs."""
from __future__ import annotations

import io
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


@lru_cache(maxsize=64)
def _font_bytes(path: str) -> bytes:
    return Path(path).read_bytes()


@lru_cache(maxsize=512)
def font(path: str | Path, size: int, weight: int | None = None) -> ImageFont.FreeTypeFont:
    """Load a TTF from bytes: FreeType cannot open Cyrillic paths on Windows directly."""
    f = ImageFont.truetype(io.BytesIO(_font_bytes(str(path))), size)
    if weight is not None:
        try:
            axes = f.get_variation_axes()
            vals = []
            for ax in axes:
                name = ax.get("name", b"")
                name = name.decode() if isinstance(name, bytes) else str(name)
                if name.lower().startswith("weight"):
                    vals.append(float(np.clip(weight, ax["minimum"], ax["maximum"])))
                else:
                    vals.append(float(ax.get("default", ax["minimum"])))
            f.set_variation_by_axes(vals)
        except Exception:  # noqa: BLE001  static font, no variation axes
            pass
    return f


# Seven-segment layout. Segment order: a b c d e f g.
SEG_DIGITS = {
    "0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc",
    "5": "afgcd", "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abcdfg",
    "-": "g", " ": "",
}
# Common alternative glyph shapes on real devices.
SEG_VARIANTS = {"7": ["abc", "abcf"], "9": ["abcdfg", "abcfg"], "6": ["afgedc", "fgedc"]}


def _segment_polys(w: float, h: float, t: float, gap: float, bevel: bool) -> dict[str, np.ndarray]:
    """Polygons for the 7 segments of a digit cell w x h (top-left origin), thickness t."""
    hh = h / 2
    g = gap
    def hseg(y, x0, x1):
        if bevel:
            return np.array([[x0 + g, y], [x0 + g + t / 2, y - t / 2], [x1 - g - t / 2, y - t / 2],
                             [x1 - g, y], [x1 - g - t / 2, y + t / 2], [x0 + g + t / 2, y + t / 2]])
        return np.array([[x0 + g, y - t / 2], [x1 - g, y - t / 2], [x1 - g, y + t / 2], [x0 + g, y + t / 2]])
    def vseg(x, y0, y1):
        if bevel:
            return np.array([[x, y0 + g], [x + t / 2, y0 + g + t / 2], [x + t / 2, y1 - g - t / 2],
                             [x, y1 - g], [x - t / 2, y1 - g - t / 2], [x - t / 2, y0 + g + t / 2]])
        return np.array([[x - t / 2, y0 + g], [x + t / 2, y0 + g], [x + t / 2, y1 - g], [x - t / 2, y1 - g]])
    l, r = t / 2, w - t / 2
    top, mid, bot = t / 2, hh, h - t / 2
    return {
        "a": hseg(top, l, r), "g": hseg(mid, l, r), "d": hseg(bot, l, r),
        "f": vseg(l, top, mid), "b": vseg(r, top, mid),
        "e": vseg(l, mid, bot), "c": vseg(r, mid, bot),
    }


def draw_seven_segment(draw: ImageDraw.ImageDraw, x: float, y: float, w: float, h: float, ch: str,
                       on_color, ghost_color, *, thickness: float, gap: float, slant: float,
                       bevel: bool, rng: np.random.Generator) -> None:
    """Draw one seven-segment character. Unlit segments use ghost_color (or None to skip)."""
    segs = SEG_DIGITS.get(ch, "")
    if ch in SEG_VARIANTS:
        segs = SEG_VARIANTS[ch][int(rng.integers(len(SEG_VARIANTS[ch])))]
    polys = _segment_polys(w, h, thickness, gap, bevel)
    for name, poly in polys.items():
        lit = name in segs
        col = on_color if lit else ghost_color
        if col is None:
            continue
        p = poly.copy()
        p[:, 0] += slant * (h - p[:, 1])  # italic shear, bottom fixed
        p[:, 0] += x
        p[:, 1] += y
        draw.polygon([tuple(v) for v in p], fill=col)


def draw_seg_dot(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, color) -> None:
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)


def draw_percent_icon(draw: ImageDraw.ImageDraw, x: float, y: float, h: float, color,
                      thickness: float) -> float:
    """Small '%' as drawn on many segment LCDs: two rings and a slash. Returns its width."""
    w = h * 0.8
    r = h * 0.18
    t = max(1.0, thickness)
    draw.ellipse([x, y, x + 2 * r, y + 2 * r], outline=color, width=int(t))
    draw.ellipse([x + w - 2 * r, y + h - 2 * r, x + w, y + h], outline=color, width=int(t))
    draw.line([x + w * 0.9, y + h * 0.05, x + w * 0.1, y + h * 0.95], fill=color, width=int(t))
    return w


def to_np(img: Image.Image) -> np.ndarray:
    return np.asarray(img.convert("RGB"))
