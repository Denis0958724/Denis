"""Synthetic schedule tables in the styles operators use, with exact ground truth.

`table_sample(rng)` -> (rgb image, truth) where truth = {"queues": {name: [48 states]}, "layout": ...}.
Styles vary: hour columns with half-hour fills, 48 half-hour columns, the day split into two stacked
tables, one or two label columns, horizontal or vertical time headers, dark rules, white gaps, faint
rules, per-queue colours for "no light", optional "maybe" colour or hatching, icons inside cells.

Run `python -m synth.tables --preview 6` from ml/ to write previews to data/synth_preview/.
"""
from __future__ import annotations

import argparse
import colorsys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from synth import fonts as fontlib
from synth.render import font

ROOT = Path(__file__).resolve().parents[2]


def _pick(rng, seq):
    return seq[int(rng.integers(len(seq)))]


def _rgb(h, s, v):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v)
    return int(r * 255), int(g * 255), int(b * 255)


def random_states(rng: np.random.Generator, n_queues: int, maybe_p: float) -> list[list[str]]:
    """Realistic patterns: 1-4 outage blocks of 1-4.5 h per queue, aligned to 30 min."""
    out = []
    for _ in range(n_queues):
        s = ["on"] * 48
        if rng.random() < 0.08:
            out.append(s)
            continue
        for _ in range(int(rng.integers(1, 5))):
            a = int(rng.integers(0, 48))
            ln = int(rng.integers(2, 10))
            for i in range(a, min(48, a + ln)):
                s[i] = "off"
        if rng.random() < maybe_p:
            a = int(rng.integers(0, 46))
            for i in range(a, min(48, a + int(rng.integers(1, 5)))):
                if s[i] == "on":
                    s[i] = "maybe"
        out.append(s)
    return out


def _palette(rng: np.random.Generator, n_rows: int):
    style = _pick(rng, ["white_dark", "white_dark", "tinted", "per_queue", "white_grey", "blue_blue"])
    if style == "white_dark":
        on = (255, 255, 255) if rng.random() < 0.6 else tuple(int(v) for v in rng.integers(235, 256, 3))
        off = _rgb(rng.random(), rng.uniform(0.3, 0.9), rng.uniform(0.35, 0.8))
        offs = [off] * n_rows
    elif style == "tinted":
        hue = rng.random()
        on = _rgb(hue, rng.uniform(0.05, 0.25), rng.uniform(0.82, 0.95))
        offs = [_rgb(hue + rng.uniform(-0.05, 0.05), rng.uniform(0.4, 0.8), rng.uniform(0.35, 0.65))] * n_rows
    elif style == "per_queue":
        on = (255, 255, 255)
        base = [_rgb(rng.random(), rng.uniform(0.5, 1.0), rng.uniform(0.6, 1.0)) for _ in range(max(1, n_rows // 2))]
        offs = [base[min(i // 2, len(base) - 1)] for i in range(n_rows)]
    elif style == "white_grey":
        on = (255, 255, 255)
        g = int(rng.integers(170, 225))
        offs = [(g, g + int(rng.integers(0, 10)), g + int(rng.integers(0, 15)))] * n_rows
    else:
        on = (185, 200, 215)
        offs = [(68, 110, 155)] * n_rows
    maybe = _pick(rng, ["grey", "yellow", "hatch"])
    return style, on, offs, maybe


def _hatch(img, x0, y0, x1, y1, bg, color, step):
    """Diagonal hatching clipped to the cell (drawn on a tile, then pasted)."""
    w, h = max(1, int(round(x1 - x0))), max(1, int(round(y1 - y0)))
    tile = Image.new("RGB", (w, h), bg)
    td = ImageDraw.Draw(tile)
    for k in range(-h, w, step):
        td.line([(k, h), (k + h, 0)], fill=color, width=1)
    img.paste(tile, (int(round(x0)), int(round(y0))))


def render_table(rng: np.random.Generator):
    n_rows = int(_pick(rng, [12, 12, 12, 12, 6, 24]))
    layout = _pick(rng, ["hourly", "hourly", "half48", "two_halves"])
    maybe_p = 0.25
    states = random_states(rng, n_rows, maybe_p)
    style, on, offs, maybe_kind = _palette(rng, n_rows)
    rules = _pick(rng, ["dark", "white_gap", "faint", "dark", "hour_only"])
    if style == "blue_blue":
        rules = "white_gap"
    reg = fontlib.list_fonts("regular")
    fp = _pick(rng, reg)

    row_h = int(rng.integers(22, 46))
    n_cols = {"hourly": 24, "half48": 48, "two_halves": 24}[layout]
    col_w = int(rng.integers(26, 56)) if layout != "half48" else int(rng.integers(18, 34))
    label_cols = int(_pick(rng, [1, 2]))
    label_w = int(rng.integers(50, 110))
    header_h = int(rng.integers(row_h, row_h * 3))
    vertical_header = rng.random() < 0.4 and layout != "half48"
    margin = int(rng.integers(20, 60))
    title_h = int(rng.integers(40, 90))
    n_tables = 2 if layout == "two_halves" else 1
    table_w = label_cols * label_w + n_cols * col_w
    table_h = header_h + n_rows * row_h
    gap = int(rng.integers(30, 80))
    W = table_w + 2 * margin
    H = title_h + n_tables * table_h + (n_tables - 1) * gap + 2 * margin + int(rng.integers(0, 80))
    page = (255, 255, 255) if rng.random() < 0.8 else tuple(int(v) for v in rng.integers(235, 256, 3))
    img = Image.new("RGB", (W, H), page)
    d = ImageDraw.Draw(img)
    # training targets drawn with the same geometry: row boundaries, column boundaries, slot state
    m_row, m_col, m_st = (Image.new("L", (W, H), 0) for _ in range(3))
    d_row, d_col, d_st = ImageDraw.Draw(m_row), ImageDraw.Draw(m_col), ImageDraw.Draw(m_st)
    ink = (int(rng.integers(0, 60)),) * 3
    day = f"{int(rng.integers(1, 29)):02d}.{int(rng.integers(1, 13)):02d}.2026"
    d.text((margin, margin // 2), _pick(rng, ["ГПВ на ", "Графік погодинних відключень на ", "Графік на "]) + day,
           font=font(fp, int(title_h * 0.45), 700), fill=ink)
    rule = {"dark": ink, "white_gap": page, "faint": (225, 229, 232), "hour_only": ink}[rules]
    rule_w = {"dark": int(rng.integers(1, 3)), "white_gap": int(rng.integers(2, 5)), "faint": 1, "hour_only": 1}[rules]
    header_bg = _pick(rng, [page, (68, 110, 155), (230, 232, 235), on])
    header_ink = (255, 255, 255) if sum(header_bg) < 400 else ink
    queue_names = ([f"{q}.{s}" for q in range(1, 7) for s in (1, 2)] if n_rows == 12 else
                   [str(q) for q in range(1, 7)] if n_rows == 6 else [f"{q}.1" for q in range(1, n_rows + 1)])

    for t in range(n_tables):
        ty = margin + title_h + t * (table_h + gap)
        tx = margin
        x_cells = tx + label_cols * label_w
        # header
        d.rectangle([tx, ty, tx + table_w, ty + header_h], fill=header_bg)
        hf = font(fp, max(8, int(min(col_w * 0.45, header_h * 0.3))), 600)
        for c in range(n_cols):
            minutes = (t * 720 + c * 30) if layout in ("two_halves", "half48") else c * 60
            hh, mm = divmod(minutes, 60)
            label = f"{hh:02d}:{mm:02d}" if rng.random() < 0.8 else f"{hh:02d}-{(hh + 1) % 24:02d}"
            cx = x_cells + c * col_w
            if vertical_header:
                tmp = Image.new("RGB", (header_h - 6, col_w - 2), header_bg)
                ImageDraw.Draw(tmp).text((2, 2), label, font=hf, fill=header_ink)
                img.paste(tmp.rotate(90, expand=True), (cx + 1, ty + 3))
            else:
                d.text((cx + 2, ty + header_h // 3), label, font=font(fp, max(7, int(col_w * 0.28)), 500), fill=header_ink)
        lf = font(fp, int(row_h * 0.5), 600)
        for r in range(n_rows):
            y0 = ty + header_h + r * row_h
            lab_bg = offs[r] if (style == "per_queue" and rng.random() < 0.9) else _pick(rng, [page, header_bg, on])
            d.rectangle([tx, y0, x_cells, y0 + row_h], fill=lab_bg)
            name = queue_names[r]
            if label_cols == 2 and "." in name:
                q, s = name.split(".")
                if r % 2 == 0:
                    d.text((tx + 8, y0 + row_h * 0.5), q, font=lf, fill=ink)
                d.text((tx + label_w + 8, y0 + 4), s if rng.random() < 0.5 else f"{q}-{s}", font=lf, fill=ink)
            else:
                d.text((tx + 6, y0 + 4), _pick(rng, ["", "Черга ", "Група "]) + name, font=lf, fill=ink)
            for c in range(n_cols):
                cx0 = x_cells + c * col_w
                spc = 2 if layout == "hourly" else 1
                for s_i in range(spc):
                    slot = (t * 24 + c) if layout == "two_halves" else (c * spc + s_i if layout == "hourly" else c)
                    st = states[r][slot]
                    sx0 = cx0 + s_i * col_w / spc
                    sx1 = sx0 + col_w / spc
                    col = on
                    if st == "off":
                        col = offs[r]
                    elif st == "maybe":
                        col = {"grey": (205, 205, 200), "yellow": (255, 240, 170), "hatch": on}[maybe_kind]
                    d.rectangle([sx0, y0, sx1, y0 + row_h], fill=col)
                    d_st.rectangle([sx0, y0, sx1, y0 + row_h], fill={"on": 1, "off": 2, "maybe": 3}[st])
                    if st == "maybe" and maybe_kind == "hatch":
                        _hatch(img, sx0, y0, sx1, y0 + row_h, on, offs[r], 5)
        # rules (hour_only: rows are separated, but the data area has lines only between hours)
        y_top, y_bot = ty + header_h, ty + table_h
        x_end = x_cells + n_cols * col_w
        bw = max(3, rule_w + 2)
        for c in range(n_cols + 1):
            x = x_cells + c * col_w
            if rules != "hour_only" or layout == "hourly" or c % 2 == 0:
                d.line([(x, ty), (x, ty + table_h)], fill=rule, width=rule_w)
                d_st.line([(x, y_top), (x, y_bot)], fill=0, width=rule_w)
            d_col.line([(x, y_top), (x, y_bot)], fill=1, width=bw)
        for k in range(label_cols + 1):
            d.line([(tx + k * label_w, ty), (tx + k * label_w, ty + table_h)], fill=rule, width=rule_w)
        for r in range(n_rows + 1):
            y = ty + header_h + r * row_h
            d.line([(tx, y), (tx + table_w, y)], fill=rule, width=rule_w)
            d_st.line([(x_cells, y), (x_end, y)], fill=0, width=rule_w)
            d_row.line([(x_cells, y), (x_end, y)], fill=1, width=bw)
        d.line([(tx, ty), (tx + table_w, ty)], fill=rule, width=rule_w)
    truth = {"queues": {q: s for q, s in zip(queue_names, states)}, "layout": layout, "style": style, "rules": rules,
             "date": day}
    masks = np.stack([np.asarray(m_row), np.asarray(m_col), np.asarray(m_st)], axis=2)
    return np.asarray(img), truth, masks


def table_sample(rng: np.random.Generator, degrade: str = "random", with_masks: bool = False):
    """Rendered table plus a degradation; geometric changes are applied to the masks as well."""
    import cv2

    from common import aug
    img, truth, masks = render_table(rng)
    kind = degrade if degrade != "random" else _pick(rng, ["clean", "clean", "jpeg", "screenshot_scaled", "photo"])
    if kind == "jpeg":
        img = aug.jpeg(img, rng, 50, 90)
    elif kind == "screenshot_scaled":
        s = rng.uniform(0.5, 0.9)
        size = (int(img.shape[1] * s), int(img.shape[0] * s))
        img = aug.jpeg(cv2.resize(img, size, interpolation=cv2.INTER_AREA), rng, 60, 92)
        masks = cv2.resize(masks, size, interpolation=cv2.INTER_NEAREST)
    elif kind == "photo":
        pad = int(0.05 * max(img.shape[:2]))
        img = cv2.copyMakeBorder(img, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=(25, 25, 25))
        masks = cv2.copyMakeBorder(masks, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=(0, 0, 0))
        img, m = aug.rand_perspective(img, rng, 0.025, (25, 25, 25))
        masks = cv2.warpPerspective(masks, m, (img.shape[1], img.shape[0]), flags=cv2.INTER_NEAREST,
                                    borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
        img = aug.moire(img, rng, 0.06)
        img = aug.color_jitter(img, rng, 0.15, 0.15, 0.15, 0.04)
        img = aug.gaussian_blur(img, rng, 0.8)
        img = aug.jpeg(img, rng, 65, 90)
    truth["degrade"] = kind
    if with_masks:
        return img, truth, masks
    return img, truth


def _preview(n: int, seed: int) -> None:
    import cv2
    rng = np.random.default_rng(seed)
    out = ROOT / "data" / "synth_preview"
    out.mkdir(parents=True, exist_ok=True)
    for i in range(n):
        img, truth = table_sample(rng)
        cv2.imencode(".png", cv2.cvtColor(img, cv2.COLOR_RGB2BGR))[1].tofile(str(out / f"table_{i}.png"))
        print(i, truth["layout"], truth["style"], truth["rules"], truth["degrade"], img.shape)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", type=int, default=6)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    _preview(a.preview, a.seed)
