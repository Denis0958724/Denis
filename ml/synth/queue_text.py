"""Synthetic queue-label cells from operator schedule tables (OCR domain, T-080).

`queue_text_sample(rng)` -> (rgb image, label) where the label contains only the digits and
the separators of the queue name; Ukrainian and English prefixes are distractors, exactly like
`synth.display.line_sample`.

Why this exists: the T-034a baseline fails on card layouts (chernihiv queue_exact 0.008)
because `digits.onnx` was trained on device displays and reads small operator-table text as
2/8, 3/8, 5/0 ("2.2" -> "8.2"). The samples here reproduce the real domain: SMALL text
(8-26 px, like a label cell inside a full table), coloured per-queue label cells, two-column
layouts where the sub-queue digit stands alone, and web-screenshot degradation (moire, jpeg).

Reproducible with a fixed seed, like every other generator in synth/.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from common import aug
from synth import fonts as fontlib
from synth.render import font, to_np

CHARSET = "0123456789%.:-"
ROOT = Path(__file__).resolve().parents[2]

PREFIXES = ["", "", "", "Черга ", "Очер. ", "Черга ", "Queue "]


def _pick(rng, seq):
    return seq[int(rng.integers(len(seq)))]


def _hsl(h: float, s: float, v: float) -> tuple[int, int, int]:
    import colorsys

    r, g, b = colorsys.hls_to_rgb(h % 1.0, v, s)
    return int(r * 255), int(g * 255), int(b * 255)


def _queue_name(rng: np.random.Generator) -> str:
    """Queue label as operators print it: '3.1', a whole '3', or a split '3-1' sub-queue cell."""
    q = int(rng.integers(1, 7))
    s = int(rng.integers(1, 3))
    kind = _pick(rng, ["d.d", "d.d", "d", "d-d", "d.d"])
    if kind == "d.d":
        return f"{q}.{s}"
    if kind == "d":
        return str(q)
    if kind == "d-d":
        return f"{q}-{s}"
    return str(q)


def _label_cell(rng: np.random.Generator) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    """(background, ink) of a queue label cell, matching the table generator's palettes."""
    style = _pick(rng, ["white", "white", "grey", "per_queue", "per_queue", "blue_header", "dark"])
    if style == "white":
        return (255, 255, 255), (int(rng.integers(0, 60)),) * 3
    if style == "grey":
        g = int(rng.integers(170, 226))
        return (g, g, g), (int(rng.integers(0, 60)),) * 3
    if style == "blue_header":
        return (68, 110, 155), (255, 255, 255)
    if style == "dark":
        v = int(rng.integers(10, 45))
        return (v, v, v), (int(rng.integers(190, 256)),) * 3
    hue = rng.random()
    sat = rng.uniform(0.05, 0.85)
    light = rng.uniform(0.15, 0.9)
    bg = _hsl(hue, sat, light)
    ink = (255, 255, 255) if light < 0.45 else (int(rng.integers(0, 50)),) * 3
    return bg, ink


def queue_text_sample(rng: np.random.Generator) -> tuple[np.ndarray, str]:
    r"""One queue-label cell crop and its digit label.

    The label holds the queue name only: prefixes ("Очер. ", "Queue ", "Черга ") are printed in
    the image as distractors, so their dots and spaces never leak into the target. A target like
    ".4.2" would teach the model to emit a leading separator on prefixed cells, and the text
    parser rejects that ("^(\d{1,2})[.\-/](\d)$" in schedparse/text.py).
    """
    name = _queue_name(rng)
    text = _pick(rng, PREFIXES) + name
    label = "".join(c for c in name if c in CHARSET)
    h = int(rng.integers(8, 26))  # small: label cells inside a whole table are 10-20 px tall
    weight = int(rng.choice([500, 600, 700]))
    fp = _pick(rng, fontlib.list_fonts("regular"))
    bg, ink = _label_cell(rng)

    probe = Image.new("RGB", (8, 8))
    draw = ImageDraw.Draw(probe)
    f = font(fp, h, weight)
    tw, th = draw.textbbox((0, 0), text, font=f)[2:]
    pad_x = int(rng.integers(1, max(2, int(h * 0.9))))
    pad_y = int(rng.integers(1, max(2, int(h * 0.5))))
    img = Image.new("RGB", (tw + 2 * pad_x + 2, th + 2 * pad_y + 2), bg)
    d = ImageDraw.Draw(img)
    if rng.random() < 0.12:  # a faint table rule next to the label, as in grid layouts
        d.rectangle([0, 0, img.width - 1, img.height - 1], outline=tuple(min(255, c + 40) for c in bg))
    d.text((pad_x + 1, pad_y + 1), text, font=f, fill=ink)
    arr = to_np(img)

    if rng.random() < 0.35:  # screenshot of a web page: clean-ish, recompressed
        arr = aug.jpeg(arr, rng, 55, 92)
    else:  # phone photo of a screen/table: moire, slight perspective, blur
        arr = aug.photo_pipeline(arr, rng, perspective=0.03, screen=True,
                                 border_value=bg, max_rot=1.5)
        arr = aug.moire(arr, rng, 0.08)
    return arr, label


def letterbox_gray(img: np.ndarray, out_h: int = 64, out_w: int = 192) -> np.ndarray:
    """The same letterbox as synth.display (and the app): fit, pad with the median border value."""
    import cv2

    g = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY) if img.ndim == 3 else img
    h, w = g.shape
    s = min(out_h / h, out_w / w)
    nh, nw = max(1, round(h * s)), max(1, round(w * s))
    r = cv2.resize(g, (nw, nh), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
    border = np.concatenate([r[0], r[-1], r[:, 0], r[:, -1]])
    fill = int(np.median(border))
    top = (out_h - nh) // 2
    left = (out_w - nw) // 2
    return cv2.copyMakeBorder(r, top, out_h - nh - top, left, out_w - nw - left,
                              cv2.BORDER_CONSTANT, value=fill)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", type=int, default=64)
    a = ap.parse_args()
    out = ROOT / "data" / "synth_preview"
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(1)
    cols = 8
    rows = (a.preview + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 200, rows * 80), (240, 240, 240))
    for i in range(a.preview):
        img, lab = queue_text_sample(rng)
        tile = Image.fromarray(img)
        tile.thumbnail((196, 76))
        sheet.paste(tile, ((i % cols) * 200 + 2, (i // cols) * 80 + 2))
    sheet.save(out / "queue_text.png")
    print(f"preview: {out / 'queue_text.png'}")


if __name__ == "__main__":
    main()
