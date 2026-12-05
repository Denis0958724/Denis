"""Synthetic battery displays (power stations, power banks) and text lines for the digit reader.

`display_sample(rng)` returns an RGB crop that looks like a phone photo of a device display
framed by the in-app guide, and the label: the most prominent number on the display plus '%'
when the percent sign is shown. Smaller secondary numbers (watts, hours) are distractors and are
not part of the label.

`line_sample(rng)` returns a single text line (screenshot battery percent, schedule headers like
"08:00 - 12:00" or "1.1") with the label restricted to the digit charset; letters are distractors.

Run `python -m synth.display --preview 64` from ml/ to write a preview sheet to data/synth_preview/.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from common import aug
from synth import fonts as fontlib
from synth.render import draw_percent_icon, draw_seven_segment, font, to_np

CHARSET = "0123456789%.:-"

ROOT = Path(__file__).resolve().parents[2]

LED_COLORS = [(255, 60, 40), (60, 255, 90), (70, 170, 255), (245, 245, 255), (255, 180, 40), (80, 240, 240)]
BODY_COLORS = [(25, 25, 27), (45, 47, 50), (230, 230, 228), (200, 202, 205), (120, 122, 126),
               (235, 120, 30), (40, 60, 90), (90, 30, 30), (60, 70, 55)]


def _rand_value(rng: np.random.Generator) -> int:
    r = rng.random()
    if r < 0.08:
        return 100
    if r < 0.15:
        return int(rng.integers(0, 10))
    return int(rng.integers(0, 100))


def _pick(rng, seq):
    return seq[int(rng.integers(len(seq)))]


def _style(rng: np.random.Generator) -> dict:
    kind = _pick(rng, ["lcd", "lcd", "lcd_backlit", "led", "led", "font_dark", "font_light"])
    if kind == "lcd":
        base = np.array([165, 175, 160]) + rng.integers(-35, 35, 3)
        bg = tuple(int(v) for v in np.clip(base, 60, 235))
        on = tuple(int(v) for v in np.clip(np.array(bg) * rng.uniform(0.05, 0.3), 0, 255))
        ghost_a = rng.uniform(0.0, 0.18)
        emissive = False
    elif kind == "lcd_backlit":
        bg = _pick(rng, [(40, 90, 200), (230, 235, 240), (250, 170, 60), (60, 160, 90), (20, 20, 22)])
        on = (255, 255, 255) if sum(bg) < 400 else (25, 25, 30)
        ghost_a = rng.uniform(0.0, 0.15)
        emissive = sum(bg) < 400
    elif kind == "led":
        bg = tuple(int(v) for v in rng.integers(0, 30, 3))
        on = _pick(rng, LED_COLORS)
        ghost_a = rng.uniform(0.0, 0.12)
        emissive = True
    elif kind == "font_dark":
        bg = tuple(int(v) for v in rng.integers(0, 35, 3))
        on = _pick(rng, LED_COLORS + [(240, 240, 240)] * 3)
        ghost_a = 0.0
        emissive = True
    else:
        bg = tuple(int(v) for v in rng.integers(200, 250, 3))
        on = tuple(int(v) for v in rng.integers(0, 60, 3))
        ghost_a = 0.0
        emissive = False
    ghost = tuple(int(b + (o - b) * ghost_a) for b, o in zip(bg, on)) if ghost_a > 0.02 else None
    return {"kind": kind, "bg": bg, "on": on, "ghost": ghost, "emissive": emissive}


def _draw_number_segments(draw, rng, x, y, h, text, n_cells, st) -> float:
    """Draw right-aligned text into n_cells seven-segment cells. Returns total width."""
    w = h * rng.uniform(0.45, 0.62)
    t = h * rng.uniform(0.09, 0.16)
    gap = t * rng.uniform(0.05, 0.3)
    slant = rng.uniform(0, 0.12) if rng.random() < 0.6 else 0.0
    spacing = w * rng.uniform(0.18, 0.4)
    bevel = rng.random() < 0.7
    cells = text.rjust(n_cells)
    cx = x
    for ch in cells:
        draw_seven_segment(draw, cx, y, w, h, ch, st["on"], st["ghost"], thickness=t, gap=gap,
                           slant=slant, bevel=bevel, rng=rng)
        cx += w + spacing
    return cx - x - spacing


def _draw_text(draw, rng, x, y, h, text, fpath, color, weight=None) -> float:
    f = font(fpath, max(6, int(h)), weight)
    bbox = draw.textbbox((0, 0), text, font=f)
    draw.text((x - bbox[0], y - bbox[1]), text, font=f, fill=color)
    return bbox[2] - bbox[0]


def _text_size(draw, h, text, fpath, weight=None):
    f = font(fpath, max(6, int(h)), weight)
    b = draw.textbbox((0, 0), text, font=f)
    return b[2] - b[0], b[3] - b[1]


def _secondary(rng: np.random.Generator) -> str:
    return _pick(rng, [
        f"{int(rng.integers(0, 2400))}W", f"{int(rng.integers(0, 99))}.{int(rng.integers(0, 10))}H",
        f"{int(rng.integers(0, 60))}H", "IN", "OUT", "AC", "USB", "DC", f"{int(rng.integers(0, 2400))}",
        f"{int(rng.integers(1, 24))}:{int(rng.integers(0, 60)):02d}", f"{int(rng.integers(0, 99))}min",
    ])


def _battery_icon(draw, x, y, w, h, color, level, rng) -> None:
    t = max(1, int(h * 0.12))
    draw.rectangle([x, y, x + w, y + h], outline=color, width=t)
    draw.rectangle([x + w, y + h * 0.3, x + w + t * 2, y + h * 0.7], fill=color)
    n = int(rng.integers(3, 6))
    lit = int(round(level / 100 * n))
    bw = (w - 2 * t - (n + 1) * t) / n
    for i in range(lit):
        bx = x + 2 * t + i * (bw + t)
        draw.rectangle([bx, y + 2 * t, bx + bw, y + h - 2 * t], fill=color)


def render_display(rng: np.random.Generator) -> tuple[np.ndarray, str]:
    """Clean render of a display panel (before the photo pipeline)."""
    st = _style(rng)
    value = _rand_value(rng)
    text = str(value)
    use_segments = st["kind"] in ("lcd", "lcd_backlit", "led") and rng.random() < 0.8
    seg_fonts = fontlib.list_fonts("segment")
    reg_fonts = fontlib.list_fonts("regular") + fontlib.list_fonts("lcd")
    show_pct = rng.random() < 0.75

    W, H = 480, 240
    img = Image.new("RGB", (W, H), st["bg"])
    draw = ImageDraw.Draw(img)
    main_h = H * rng.uniform(0.38, 0.62)
    x0 = W * rng.uniform(0.05, 0.3)
    y0 = (H - main_h) * rng.uniform(0.15, 0.85)

    if use_segments and rng.random() < 0.75:
        n_cells = 3 if (value == 100 or rng.random() < 0.6) else 2
        width = _draw_number_segments(draw, rng, x0, y0, main_h, text, n_cells, st)
    else:
        fp = _pick(rng, seg_fonts if (use_segments and seg_fonts) else reg_fonts)
        if fp.name.startswith("DSEG") and st["ghost"] is not None:
            ghost_text = "8" * max(len(text), 3 if rng.random() < 0.5 else len(text))
            gw, _ = _text_size(draw, main_h, ghost_text, fp)
            tw, _ = _text_size(draw, main_h, text.rjust(len(ghost_text), "!"), fp)
            _draw_text(draw, rng, x0, y0, main_h, ghost_text, fp, st["ghost"])
            # DSEG uses '!' as a blank cell with the same advance width as a digit
            width = _draw_text(draw, rng, x0, y0, main_h, text.rjust(len(ghost_text), "!"), fp, st["on"])
        else:
            width = _draw_text(draw, rng, x0, y0, main_h, text, fp, st["on"], weight=int(rng.integers(300, 800)))

    label = text
    if show_pct:
        px = x0 + width + main_h * rng.uniform(0.05, 0.2)
        ph = main_h * rng.uniform(0.35, 0.8)
        py = y0 + (main_h - ph) * (rng.uniform(0, 1) if rng.random() < 0.5 else 1.0)
        if rng.random() < 0.5:
            draw_percent_icon(draw, px, py, ph, st["on"], thickness=main_h * rng.uniform(0.04, 0.09))
        else:
            _draw_text(draw, rng, px, py, ph, "%", _pick(rng, reg_fonts), st["on"], weight=int(rng.integers(400, 800)))
        label = text + "%"

    # distractors: smaller secondary readings and icons, never larger than 45 % of the main height
    for _ in range(int(rng.integers(0, 4))):
        sh = main_h * rng.uniform(0.15, 0.42)
        sx = rng.uniform(0, W * 0.85)
        sy = _pick(rng, [rng.uniform(0, max(1, y0 - sh)), rng.uniform(min(H - sh, y0 + main_h), H - sh)])
        if rng.random() < 0.3:
            _battery_icon(draw, sx, sy, sh * 2.0, sh, st["on"], value, rng)
        else:
            _draw_text(draw, rng, sx, sy, sh, _secondary(rng), _pick(rng, reg_fonts), st["on"])

    out = img
    if st["emissive"]:
        glow = img.filter(ImageFilter.GaussianBlur(radius=float(rng.uniform(2, 8))))
        a = np.asarray(img, np.float32)
        g = np.asarray(glow, np.float32)
        out = Image.fromarray(np.clip(a + g * rng.uniform(0.2, 0.7), 0, 255).astype(np.uint8))
    return to_np(out), label


STATION_BG = [(28, 40, 105), (40, 62, 150), (22, 30, 70), (18, 18, 22), (30, 34, 40)]
STATION_RING = [(60, 220, 230), (40, 200, 200), (80, 200, 255), (90, 230, 120), (235, 240, 255)]


def _seg_text_width(h: float, n: int) -> float:
    return n * h * 0.53 + (n - 1) * h * 0.53 * 0.29  # mean cell width and spacing of _draw_number_segments


def render_station_display(rng: np.random.Generator, with_bbox: bool = False):
    """Clean render of a power-station panel (T-083), as on Bluetti AC50B or EcoFlow River: the charge percent
    inside a ring gauge, INPUT/OUTPUT watts with ghost zeros on both sides, a small remaining-time line. Only the
    percent is the label; the side numbers are distractors of 40-70 % of its height, which a reader trained on
    single-number displays misreads (real Bluetti crop read as '7' at 0.94)."""
    value = _rand_value(rng)
    text = str(value)
    W, H = 640, 260
    bg = _pick(rng, STATION_BG)
    on = (245, 248, 255) if rng.random() < 0.85 else _pick(rng, LED_COLORS)
    # unlit segments: faint on the main number (stronger ghosts plus the glow turn 7, 1 and 9 into 8 at 64 px),
    # more visible on the side watts, as on the real panels
    mix = lambda a: tuple(int(b + (o - b) * a) for b, o in zip(bg, on, strict=True))  # noqa: E731
    st = {"on": on, "ghost": mix(rng.uniform(0.03, 0.11))}
    ghost = mix(rng.uniform(0.06, 0.2))
    img = Image.new("RGB", (W, H), bg)
    draw = ImageDraw.Draw(img)
    reg_fonts = fontlib.list_fonts("regular")

    # ring gauge around the percent
    cx, cy = W * rng.uniform(0.44, 0.56), H * rng.uniform(0.45, 0.55)
    r = H * rng.uniform(0.33, 0.43)
    ring_w = max(3, int(r * rng.uniform(0.1, 0.2)))
    ring_col = _pick(rng, STATION_RING)
    ring_ghost = tuple(int(b + (o - b) * rng.uniform(0.1, 0.3)) for b, o in zip(bg, ring_col, strict=True))
    full = rng.random() < 0.4
    a0 = -90.0 if full else rng.uniform(120, 150)
    span = 360.0 if full else rng.uniform(260, 300)
    n_seg = _pick(rng, [10, 12, 16, 20, 0])  # 0: continuous arc
    lit_frac = value / 100
    box = [cx - r, cy - r, cx + r, cy + r]
    if n_seg == 0:
        draw.arc(box, a0, a0 + span, fill=ring_ghost, width=ring_w)
        if lit_frac > 0:
            draw.arc(box, a0, a0 + span * lit_frac, fill=ring_col, width=ring_w)
    else:
        step = span / n_seg
        gap = step * rng.uniform(0.12, 0.3)
        n_lit = int(round(lit_frac * n_seg))
        for i in range(n_seg):
            draw.arc(box, a0 + i * step, a0 + (i + 1) * step - gap,
                     fill=ring_col if i < n_lit else ring_ghost, width=ring_w)

    # the percent inside the ring
    main_h = r * rng.uniform(0.7, 0.95)
    n_cells = 3 if (value == 100 or rng.random() < 0.3) else len(text)
    x0 = cx - _seg_text_width(main_h, n_cells) / 2 - main_h * 0.12
    y0 = cy - main_h / 2 - r * rng.uniform(0.0, 0.15)
    width = _draw_number_segments(draw, rng, x0, y0, main_h, text, n_cells, st)
    label = text
    if rng.random() < 0.85:
        ph = main_h * rng.uniform(0.25, 0.45)
        px, py = x0 + width + main_h * rng.uniform(0.03, 0.12), y0 + main_h - ph
        if rng.random() < 0.5:
            draw_percent_icon(draw, px, py, ph, on, thickness=main_h * rng.uniform(0.03, 0.06))
        else:
            _draw_text(draw, rng, px, py, ph, "%", _pick(rng, reg_fonts), on, weight=int(rng.integers(400, 800)))
        label = text + "%"
    if rng.random() < 0.6:  # remaining time under the number, inside the ring
        sh = main_h * rng.uniform(0.18, 0.28)
        s = _pick(rng, [f"C{rng.uniform(1, 99.9):.1f}H", f"{rng.uniform(1, 99.9):.1f}H",
                        f"{int(rng.integers(0, 24))}:{int(rng.integers(0, 60)):02d}"])
        _draw_text(draw, rng, cx - sh * 1.6, y0 + main_h + sh * 0.3, sh, s, _pick(rng, reg_fonts), on)

    # INPUT / OUTPUT watts with ghost zeros at the sides
    side_h = main_h * rng.uniform(0.4, 0.7)
    sides = _pick(rng, ["both", "both", "both", "left", "right"])
    for side in ("left", "right"):
        if sides not in ("both", side):
            continue
        watts = 0 if rng.random() < 0.55 else int(rng.integers(1, 2400))
        wtext = f"{watts:04d}" if rng.random() < 0.6 else str(watts)
        margin = rng.uniform(0.3, 0.8)
        avail = (cx - r - 6) if side == "left" else (W - 6 - cx - r)
        h_side = side_h
        if _seg_text_width(h_side, 4) + h_side * (margin + 0.6) > avail:  # shrink to fit outside the ring
            h_side = avail / (_seg_text_width(1.0, 4) + margin + 0.6)
        if h_side < main_h * 0.3:
            continue  # no room: a number over the ring would make the label ambiguous
        sw = _seg_text_width(h_side, 4)
        sx = cx - r - h_side * margin - sw - h_side * 0.6 if side == "left" else cx + r + h_side * margin
        sy = cy - h_side / 2 + rng.uniform(-0.15, 0.15) * H
        if rng.random() < 0.8:
            _draw_text(draw, rng, sx, sy - h_side * 0.45, h_side * 0.3, "INPUT" if side == "left" else "OUTPUT",
                       _pick(rng, reg_fonts), on, weight=600)
        st_side = {"on": on, "ghost": ghost if rng.random() < 0.7 else None}
        sw_real = _draw_number_segments(draw, rng, sx, sy, h_side, wtext, 4, st_side)
        _draw_text(draw, rng, sx + sw_real + h_side * 0.1, sy, h_side * 0.35, "W", _pick(rng, reg_fonts), on)
        if side == "right" and rng.random() < 0.5:
            _draw_text(draw, rng, sx + sw_real * 0.6, sy + h_side * 1.1, h_side * 0.25, "50Hz",
                       _pick(rng, reg_fonts), on)

    out = img
    if rng.random() < 0.8:  # backlit panels glow
        glow = img.filter(ImageFilter.GaussianBlur(radius=float(rng.uniform(2, 7))))
        a = np.asarray(img, np.float32)
        g = np.asarray(glow, np.float32)
        out = Image.fromarray(np.clip(a + g * rng.uniform(0.15, 0.5), 0, 255).astype(np.uint8))
    if with_bbox:
        pad = main_h * 0.15
        bbox = (max(0, int(x0 - pad)), max(0, int(y0 - pad)),
                min(W, int(x0 + width + main_h * 0.55)), min(H, int(y0 + main_h * 1.2)))
        return to_np(out), label, bbox
    return to_np(out), label


def station_zoom_sample(rng: np.random.Generator) -> tuple[np.ndarray, str]:
    """T-112 domain: a photo cropped around the percent of a station panel (as the app frames it).

    The Bluetti AC50B photo in D2b is read through the display bbox (+10 %): the ring arcs and the ghost
    side watts remain in the crop, and the reader must still return the labelled percent. This domain is
    synthetic: the panel is rendered by render_station_display, cropped around its percent with context,
    then degraded like a photo. Label = the percent text as rendered (with or without %)."""
    import cv2

    img, label, bbox = render_station_display(rng, with_bbox=True)
    h, w = img.shape[:2]
    x0, y0, x1, y1 = bbox
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    bh = (y1 - y0) * rng.uniform(1.3, 2.4)
    bw = bh * rng.uniform(1.2, 2.2)
    cx += rng.uniform(-0.12, 0.12) * bw
    cy += rng.uniform(-0.10, 0.10) * bh
    ax0, ay0 = int(max(0, cx - bw / 2)), int(max(0, cy - bh / 2))
    ax1, ay1 = int(min(w, cx + bw / 2)), int(min(h, cy + bh / 2))
    if ax1 - ax0 < 12 or ay1 - ay0 < 8:
        ax0, ay0, ax1, ay1 = 0, 0, w, h
    crop = img[ay0:ay1, ax0:ax1].copy()
    target_h = int(rng.integers(56, 132))
    s = target_h / crop.shape[0]
    crop = cv2.resize(crop, (max(8, int(crop.shape[1] * s)), target_h), interpolation=cv2.INTER_AREA)
    if rng.random() < 0.5:  # a small tilt, as when the phone is not perfectly parallel
        ang = float(rng.uniform(-7, 7))
        m = cv2.getRotationMatrix2D((crop.shape[1] / 2, crop.shape[0] / 2), ang, 1.0)
        crop = cv2.warpAffine(crop, m, (crop.shape[1], crop.shape[0]), borderMode=cv2.BORDER_REPLICATE)
    a = crop.astype(np.float32) * rng.uniform(0.85, 1.15) + rng.uniform(-12, 12)
    a += rng.normal(0, rng.uniform(1.5, 6), a.shape)
    crop = np.clip(a, 0, 255).astype(np.uint8)
    if rng.random() < 0.7:
        crop = cv2.GaussianBlur(crop, (3, 3), rng.uniform(0.3, 1.2))
    if rng.random() < 0.8:
        q = int(rng.integers(55, 92))
        ok, buf = cv2.imencode(".jpg", cv2.cvtColor(crop, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, q])
        if ok:
            crop = cv2.cvtColor(cv2.imdecode(buf, cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
    return crop, label


def display_sample(rng: np.random.Generator, station_p: float = 0.0) -> tuple[np.ndarray, str]:
    """Display panel placed in a device body, as framed by the user, then 'photographed'.

    station_p: share of power-station panels (render_station_display, T-083). With the default 0.0 no extra random
    number is drawn, so every stored set (digits_v1..v3) replays byte for byte."""
    import cv2
    station = station_p > 0 and rng.random() < station_p
    panel, label = render_station_display(rng) if station else render_display(rng)
    body = _pick(rng, BODY_COLORS)
    fill = rng.uniform(0.6, 0.97)
    aspect = rng.uniform(1.6, 3.6)
    # the photo pipeline runs at roughly 1.5-3x the model resolution: realistic and fast
    target_h = int(rng.integers(96, 200))
    s = target_h * fill / panel.shape[0]
    panel = cv2.resize(panel, (max(4, int(panel.shape[1] * s)), max(4, int(panel.shape[0] * s))),
                       interpolation=cv2.INTER_AREA)
    ph, pw = panel.shape[:2]
    ch = int(ph / fill)
    cw = int(max(pw / fill, ch * aspect))
    canvas = np.empty((ch, cw, 3), np.uint8)
    canvas[:] = np.clip(np.array(body) + rng.normal(0, 4, (ch, cw, 3)), 0, 255).astype(np.uint8)
    oy = int(rng.integers(0, ch - ph + 1))
    ox = int(rng.integers(0, cw - pw + 1))
    canvas[oy:oy + ph, ox:ox + pw] = panel
    # station panels are usually photographed from above at an angle (device on the floor): stronger perspective
    img = aug.photo_pipeline(canvas, rng, perspective=0.1 if station else 0.05, screen=False,
                             border_value=tuple(int(v) for v in body))
    return img, label


WORDS = ["Заряд", "Батарея", "Battery", "remaining", "Черга", "Підчерга", "Queue", "год", "хв", "до",
         "з", "Group", "Група", "ГПВ", "Power", "Level", "Рівень", "заряду", "left", "Charging", "Заряджається"]


def _line_text(rng: np.random.Generator) -> tuple[str, str]:
    """Returns (rendered text, label in CHARSET)."""
    kind = _pick(rng, ["pct", "pct", "pct_sp", "pct_word", "time_range", "time_range", "time", "queue", "queue_word",
                       "date", "hour", "number", "range_words", "duration", "date_title", "hour_range"])
    v = _rand_value(rng)
    if kind == "range_words":  # "з 15:00 по 18:00", "з 08:00 до 12:30"
        a, b = sorted(rng.integers(0, 49, 2))
        s = (f"{_pick(rng, ['з', 'з', 'from', 'Відключення з'])} {a // 2:02d}:{(a % 2) * 30:02d} "
             f"{_pick(rng, ['по', 'до', 'to'])} {b // 2:02d}:{(b % 2) * 30:02d}")
        return s, "".join(c for c in s if c in CHARSET)
    if kind == "duration":  # "4 год. 00 хв." under interval boxes
        s = f"{int(rng.integers(0, 13))} {_pick(rng, ['год.', 'год', 'h'])} {_pick(rng, ['00', '30'])} {_pick(rng, ['хв.', 'хв', 'min'])}"
        return s, "".join(c for c in s if c in CHARSET)
    if kind == "date_title":  # "ГПВ на 17.10.2026", "Графік на 03.12.2026"
        d = f"{int(rng.integers(1, 32)):02d}.{int(rng.integers(1, 13)):02d}.{_pick(rng, ['2025', '2026', '2027'])}"
        s = f"{_pick(rng, ['ГПВ на', 'Графік на', 'на', 'станом на'])} {d}"
        return s, d
    if kind == "hour_range":  # DTEK-style column headers "08-09"
        a = int(rng.integers(0, 24))
        s = f"{a:02d}-{a + 1:02d}"
        return s, s
    if kind == "pct":
        s = f"{v}%"
    elif kind == "pct_sp":
        s = f"{v} %"
    elif kind == "pct_word":
        s = _pick(rng, [f"{_pick(rng, WORDS)} {v}%", f"{v}% {_pick(rng, WORDS)}", f"{v} % {_pick(rng, WORDS)}"])
    elif kind == "time_range":
        a, b = sorted(rng.integers(0, 49, 2))
        sep = _pick(rng, [" - ", "-", " – ", "–"])
        s = f"{a // 2:02d}:{(a % 2) * 30:02d}{sep}{b // 2:02d}:{(b % 2) * 30:02d}"
    elif kind == "time":
        s = f"{int(rng.integers(0, 25)):02d}:{_pick(rng, ['00', '30'])}"
    elif kind == "queue":
        s = f"{int(rng.integers(1, 7))}.{int(rng.integers(1, 3))}"
    elif kind == "queue_word":
        s = f"{_pick(rng, ['Черга', 'Підчерга', 'Група', 'Queue'])} {int(rng.integers(1, 7))}.{int(rng.integers(1, 3))}"
    elif kind == "date":
        s = f"{int(rng.integers(1, 29)):02d}.{int(rng.integers(1, 13)):02d}.{_pick(rng, ['2025', '2026', '2027'])}"
    elif kind == "hour":
        s = f"{int(rng.integers(0, 25)):02d}"
    else:
        s = str(int(rng.integers(0, 10000)))
    s = s.replace("–", "-")
    label = "".join(c for c in s if c in CHARSET)
    return s, label


def line_fonts(text: str) -> list:
    """Fonts allowed for a text line. The 'lcd' fonts (ShareTechMono, VT323) have no Cyrillic: a Cyrillic word
    drawn with them becomes .notdef boxes that look like '0' but are not in the label (T-081). They are used for
    ASCII-only lines; every 'regular' font covers Cyrillic (checked in ml/tests/test_synth_fonts.py)."""
    fonts = fontlib.list_fonts("regular")
    return fonts + fontlib.list_fonts("lcd") if text.isascii() else fonts


def line_sample(rng: np.random.Generator, legacy_fonts: bool = False) -> tuple[np.ndarray, str]:
    """legacy_fonts=True replays the font choice used for digits_v1 and digits_v2 (made before T-081, every font for
    every line): pass it only to regenerate those stored sets byte for byte."""
    s, label = _line_text(rng)
    fp = _pick(rng, fontlib.list_fonts("regular") + fontlib.list_fonts("lcd") if legacy_fonts else line_fonts(s))
    dark_bg = rng.random() < 0.45
    bg = tuple(int(v) for v in (rng.integers(0, 50, 3) if dark_bg else rng.integers(190, 256, 3)))
    fg = tuple(int(v) for v in (rng.integers(190, 256, 3) if dark_bg else rng.integers(0, 80, 3)))
    if rng.random() < 0.15:  # colored table headers in schedule images
        bg = tuple(int(v) for v in rng.integers(40, 230, 3))
        fg = (255, 255, 255) if sum(bg) < 380 else (20, 20, 20)
    h = int(rng.integers(18, 60))
    weight = int(rng.integers(300, 800))
    tmp = Image.new("RGB", (10, 10))
    tw, th = _text_size(ImageDraw.Draw(tmp), h, s, fp, weight)
    pad_x = max(int(rng.integers(2, 20)), int(0.07 * tw))
    pad_y = max(int(rng.integers(2, 14)), int(0.06 * tw * 0.3))
    icon_w = int(h * 0.7) if rng.random() < 0.2 else 0
    img = Image.new("RGB", (tw + 2 * pad_x + icon_w, th + 2 * pad_y + int(h * 0.3)), bg)
    d = ImageDraw.Draw(img)
    if rng.random() < 0.3:  # text inside a rounded coloured box (interval chips, badges)
        box = tuple(int(v) for v in rng.integers(150, 256, 3)) if sum(fg) < 300 else tuple(int(v) for v in rng.integers(0, 90, 3))
        r = int(h * rng.uniform(0.1, 0.4))
        d.rounded_rectangle([int(pad_x * rng.uniform(0, 0.8)), int(pad_y * rng.uniform(0, 0.8)),
                             img.width - int(pad_x * rng.uniform(0, 0.8)) - 1, img.height - int(pad_y * rng.uniform(0, 0.8)) - 1],
                            radius=r, fill=box)
    if icon_w:  # lightning-like glyph before the text, as in some operators' cards
        x0, y0 = pad_x, pad_y + h * 0.1
        pts = [(x0 + icon_w * 0.55, y0), (x0 + icon_w * 0.1, y0 + h * 0.5), (x0 + icon_w * 0.45, y0 + h * 0.5),
               (x0 + icon_w * 0.25, y0 + h), (x0 + icon_w * 0.8, y0 + h * 0.4), (x0 + icon_w * 0.45, y0 + h * 0.4)]
        d.polygon(pts, fill=fg)
    _draw_text(d, rng, pad_x + icon_w, pad_y, h, s, fp, fg, weight=weight)
    arr = to_np(img)
    if rng.random() < 0.4:  # screenshot: mostly clean, sometimes rescaled and recompressed
        if rng.random() < 0.5:
            arr = aug.jpeg(arr, rng, 40, 95)
    else:
        arr = aug.photo_pipeline(arr, rng, perspective=0.025, screen=True, border_value=bg, max_rot=1.5)
    return arr, label


def tonometer_line_sample(rng: np.random.Generator) -> tuple[np.ndarray, str]:
    """T-091 validation/training domain: a tonometer-style line - systolic 100-199 next to a cuff
    arc, then a slash and a smaller diastolic value (a distractor). The label is the whole systolic
    number with its leading '1' (T-083 lost it: 120 -> 20). The arc is a distractor, not in the label."""
    value = int(rng.integers(100, 200))
    dia = int(rng.integers(60, 110))
    s = f"{value}/{dia}"
    label = str(value)
    fp = _pick(rng, fontlib.list_fonts("segment") + fontlib.list_fonts("regular"))
    dark_bg = rng.random() < 0.6
    bg = tuple(int(v) for v in (rng.integers(5, 45, 3) if dark_bg else rng.integers(200, 256, 3)))
    fg = tuple(int(v) for v in (rng.integers(200, 256, 3) if dark_bg else rng.integers(0, 70, 3)))
    h = int(rng.integers(22, 56))
    use_segments = fp in fontlib.list_fonts("segment") or rng.random() < 0.5
    tmp = Image.new("RGB", (10, 10))
    dd = ImageDraw.Draw(tmp)
    if use_segments:
        n_cells = len(s) + int(rng.integers(0, 3))
        cell_w = h * rng.uniform(0.45, 0.6)
        tw = int(n_cells * cell_w * 1.3)
    else:
        tw, _ = _text_size(dd, h, s, fp, weight=int(rng.integers(400, 700)))
        tw = int(tw * 1.4)
    arc_r = int(h * rng.uniform(0.55, 0.9))
    pad_x = arc_r + int(rng.integers(4, 14))
    pad_y = int(rng.integers(4, 12))
    img = Image.new("RGB", (tw + pad_x * 2, max(h + pad_y * 2, arc_r * 2 + pad_y)), bg)
    d = ImageDraw.Draw(img)
    # the cuff gauge: an arc around the value, sometimes doubled
    arc_color = tuple(int(v) for v in np.clip(np.array(fg) * rng.uniform(0.5, 0.9), 0, 255))
    a0 = int(rng.integers(-60, 30))
    a1 = a0 + int(rng.integers(160, 300))
    d.arc([pad_x - arc_r, img.height // 2 - arc_r, pad_x + arc_r, img.height // 2 + arc_r],
          start=a0, end=a1, fill=arc_color, width=max(2, int(h * 0.06)))
    if rng.random() < 0.4:
        d.arc([pad_x - arc_r - 6, img.height // 2 - arc_r - 6, pad_x + arc_r + 6, img.height // 2 + arc_r + 6],
              start=a0, end=a1, fill=tuple(int(v * 0.6) for v in arc_color), width=2)
    cy = img.height // 2 - h // 2
    if use_segments:
        _draw_number_segments(d, rng, pad_x, cy, h, s, len(s) + int(rng.integers(0, 3)), _style(rng))
    else:
        _draw_text(d, rng, pad_x, cy, h, s, fp, fg, weight=int(rng.integers(400, 700)))
    arr = to_np(img)
    if rng.random() < 0.5:
        arr = aug.jpeg(arr, rng, 45, 95)
    else:
        arr = aug.photo_pipeline(arr, rng, perspective=0.03, screen=True, border_value=bg, max_rot=1.5)
    return arr, label


def full_panel_sample(rng: np.random.Generator) -> tuple[np.ndarray, str]:
    """T-091 validation domain (wrong aiming): the whole multi-row station panel squeezed into the
    reader frame - percent, INPUT watts and OUTPUT watts at once. The honest reader answer is no
    confident single reading, so the label is empty; a confident non-empty decode here is a
    dangerous error (it would overwrite the real charge of another device)."""
    st = _style(rng)
    seg_fonts = fontlib.list_fonts("segment")
    W, H = 360, int(240 * rng.uniform(0.8, 1.2))
    img = Image.new("RGB", (W, H), st["bg"])
    d = ImageDraw.Draw(img)
    rows = []
    value = _rand_value(rng)
    rows.append((f"{value}%", H * 0.12, int(H * 0.3)))
    rows.append((f"{int(rng.integers(20, 1800))}", H * 0.5, int(H * 0.2)))
    rows.append((f"{int(rng.integers(10, 900))}", H * 0.72, int(H * 0.2)))
    for text, y, h in rows:
        if rng.random() < 0.8:
            _draw_number_segments(d, rng, W * 0.06, y, h, text, len(text) + 2, st)
        else:
            fpath = _pick(rng, seg_fonts + fontlib.list_fonts("regular"))
            _draw_text(d, rng, W * 0.5, y, h, text, fpath, st["on"])
    _secondary_txt = _pick(rng, ["IN", "OUT", "W"])
    _draw_text(d, rng, W * 0.05, rows[1][1], int(H * 0.14), _secondary_txt, _pick(rng, fontlib.list_fonts("regular")), st["on"])
    arr = to_np(img)
    arr = aug.photo_pipeline(arr, rng, perspective=0.04, screen=True, border_value=st["bg"], max_rot=2.0)
    return arr, ""


def letterbox_gray(img: np.ndarray, out_h: int = 64, out_w: int = 192) -> np.ndarray:
    """Resize keeping aspect ratio into out_h x out_w, pad with the median border value.

    Returns uint8 HxW. The app (app/src/ml) implements exactly the same preprocessing.
    """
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


def _preview(n: int, seed: int) -> None:
    rng = np.random.default_rng(seed)
    out = ROOT / "data" / "synth_preview"
    out.mkdir(parents=True, exist_ok=True)
    tiles, labels = [], []
    for i in range(n):
        img, lab = display_sample(rng) if i % 2 == 0 else line_sample(rng)
        tiles.append(letterbox_gray(img))
        labels.append(lab)
    cols = 4
    rows = (n + cols - 1) // cols
    sheet = Image.new("L", (cols * 200, rows * 86), 255)
    d = ImageDraw.Draw(sheet)
    lab_font = font(fontlib.list_fonts("regular")[0], 14)
    for i, (t, lab) in enumerate(zip(tiles, labels)):
        x, y = (i % cols) * 200, (i // cols) * 86
        sheet.paste(Image.fromarray(t), (x + 4, y + 2))
        d.text((x + 4, y + 67), lab, fill=0, font=lab_font)
    sheet.save(out / "display_lines.png")
    print("wrote", out / "display_lines.png")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", type=int, default=32)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    _preview(a.preview, a.seed)
