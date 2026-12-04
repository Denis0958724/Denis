"""Interval lines in the Chernihiv card style (T-088).

Chernihiv publishes 4 x 3 salmon cards: a big queue number on top and up to four
"HH:MM - HH:MM" lines in white bold text with a small lightning icon at the left. The digit
reader that ships reads the labels fine but drops digits on these lines ("00:00-02:30" comes
back as "000-02:30", "20:00-00:00" as "200-0:00"): white bold text on a salmon field with an
icon is simply not in its training data. This generator adds exactly that domain.

`card_line_sample(rng)` -> (rgb image, label) where the label is the interval without spaces,
because the reader charset has no space ("00:00-02:30"). Reproducible with a fixed seed, like
every other generator in synth/.
"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from common import aug
from synth import fonts as fontlib
from synth.render import font, to_np

CHARSET = "0123456789%.:-"
CARD_BG = (253, 198, 155)  # median colour of a real Chernihiv card (RGB)
INK = (255, 255, 255)
ICON = (25, 30, 45)


def _hhmm(slots: int) -> str:
    slots %= 48
    return f"{slots // 2:02d}:{30 * (slots % 2):02d}"


def _interval(rng: np.random.Generator) -> tuple[str, str]:
    start = int(rng.integers(0, 47))
    length = int(rng.integers(1, min(12, 48 - start)))  # 30 min .. 5.5 h windows
    end = start + length
    return _hhmm(start), _hhmm(end)


def _lightning(draw: ImageDraw.ImageDraw, x: int, y: int, h: int) -> None:
    """Small dark lightning bolt, the icon every operator interval line starts with."""
    w = max(4, int(h * 0.5))
    pts = [
        (x + w * 0.55, y), (x + w * 0.05, y + h * 0.55), (x + w * 0.45, y + h * 0.55),
        (x + w * 0.3, y + h), (x + w * 0.95, y + h * 0.4), (x + w * 0.5, y + h * 0.4),
    ]
    draw.polygon([(int(px), int(py)) for px, py in pts], fill=ICON)


def card_line_sample(rng: np.random.Generator) -> tuple[np.ndarray, str]:
    """One interval line crop of a Chernihiv card and its label."""
    a, b = _interval(rng)
    dash = [" - ", "-", " – ", " -", "- "][int(rng.integers(5))]
    text = f"{a}{dash}{b}"
    label = f"{a}-{b}"

    h = int(rng.integers(18, 27))
    weight = int(rng.choice([600, 700, 800]))
    fp = fontlib.list_fonts("regular")[int(rng.integers(len(fontlib.list_fonts("regular"))))]

    probe = Image.new("RGB", (8, 8))
    d = ImageDraw.Draw(probe)
    f = font(fp, h, weight)
    tw = d.textbbox((0, 0), text, font=f)[2]
    icon_w = int(h * 0.9) if rng.random() < 0.85 else 0
    pad_x = int(rng.integers(1, 5))
    pad_y = int(rng.integers(1, max(2, int(h * 0.35))))
    img = Image.new("RGB", (tw + icon_w + 2 * pad_x + 2, h + 2 * pad_y + 2), CARD_BG)
    dd = ImageDraw.Draw(img)
    # real cards are not flat: a soft vertical shade and a little grain
    shade = int(rng.integers(-10, 11))
    for i in range(img.height):
        k = shade * i // max(1, img.height)
        dd.line([(0, i), (img.width, i)], fill=tuple(min(255, max(0, c + k)) for c in CARD_BG))
    if icon_w:
        _lightning(dd, pad_x, pad_y + int(h * 0.15), int(h * 0.9))
    dd.text((pad_x + icon_w + 1, pad_y), text, font=f, fill=INK)
    arr = to_np(img)

    # The real source is a web screenshot (or its phone photo), not a dark indoor shot: keep the
    # card salmon and degrade the way a browser screenshot does - recompression, slight blur and
    # brightness jitter, sometimes moire from photographing the screen.
    arr = aug.jpeg(arr, rng, 55, 92)
    if rng.random() < 0.35:
        arr = aug.gaussian_blur(arr, rng, 1.0)
    if rng.random() < 0.4:
        arr = aug.moire(arr, rng, 0.06)
    arr = aug.color_jitter(arr, rng, b=0.12, c=0.15)
    return arr, label


def letterbox_gray(img: np.ndarray, out_h: int = 64, out_w: int = 192) -> np.ndarray:
    """The same letterbox as synth.display (and the app)."""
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
    import argparse
    from pathlib import Path

    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", type=int, default=48)
    a = ap.parse_args()
    out = Path(__file__).resolve().parents[2] / "data" / "synth_preview"
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(7)
    cols = 6
    rows = (a.preview + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 260, rows * 46), (240, 240, 240))
    labels = []
    for i in range(a.preview):
        img, lab = card_line_sample(rng)
        labels.append(lab)
        tile = Image.fromarray(img)
        tile.thumbnail((250, 40))
        sheet.paste(tile, ((i % cols) * 260 + 2, (i // cols) * 46 + 2))
    sheet.save(out / "chernihiv_cards.png")
    print("preview:", out / "chernihiv_cards.png")
    print("labels:", labels[:10])


if __name__ == "__main__":
    main()
