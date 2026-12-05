"""Automatic cell labels for line-grid schedule images where "on" cells are white.

Providers (layouts in SOURCES.md):
- khmelnytskoblenergo: 12 sub-queue rows x 24 hourly columns; off = blue fill, maybe = grey fill, on = white.
- zakarpattiaoblenergo: 12 sub-queue rows x 24 hourly boxes (header labels every 30 min); each box is read as two
  half-hour halves; off = the queue's colour, on = white.

Method: edge projections give grid-line positions; data columns = the longest run of equally spaced vertical
lines with the expected count; data rows = bands of typical row height below the header, exactly 12.
Cell state from the mean colour of the cell centre: white -> on, low-saturation grey -> maybe, else off.
Any count mismatch or unclear colour fails the image (nothing is guessed). Overlays for checks go to
data/_review/schedule_images/<provider>/.

Usage: ml/.venv/Scripts/python.exe -I ml/datasets/schedule_images/scripts/annotate_grid.py \
           --provider khmelnytskoblenergo [--overlay]
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _d3common import ANN, RAW  # noqa: E402  (D3_ANN / D3_RAW, T-096)

QUEUES = [f"{q}.{s}" for q in range(1, 7) for s in (1, 2)]
CFG = {
    "khmelnytskoblenergo": {"region": "khmelnytskyi", "cols": 24, "slot": 60,
                            "note": "one grid, sub-queue rows, hourly columns, duration and share columns on the right"},
    "zakarpattiaoblenergo": {"region": "zakarpattia", "cols": 24, "slot": 30, "halves": True,
                             "note": "one wide grid, sub-queue rows 1-1..6-2, half-hour header labels but hourly cell "
                                     "boxes; each box read as two half-hour halves, off = queue colour"},
}


def peaks(profile: np.ndarray, rel: float) -> list[int]:
    thr = profile.max() * rel
    idx = np.nonzero(profile >= thr)[0]
    out, run = [], [idx[0]] if len(idx) else []
    for i in idx[1:]:
        if i - run[-1] <= 2:
            run.append(i)
        else:
            out.append(int(round(np.mean(run))))
            run = [i]
    if run:
        out.append(int(round(np.mean(run))))
    return out


def equal_run(pos: list[int], n_lines: int, tol: float = 0.18):
    """Longest run of consecutive positions with near-equal spacing; return the n_lines-long one."""
    best = None
    for i in range(len(pos) - n_lines + 1):
        seg = pos[i:i + n_lines]
        d = np.diff(seg)
        m = np.median(d)
        if m > 5 and np.all(np.abs(d - m) <= tol * m):
            best = seg  # keep the right-most / last matching run
    return best


def classify(rgb: np.ndarray) -> str | None:
    r, g, b = rgb
    mx, mn = max(r, g, b), min(r, g, b)
    if mn >= 232:
        return "on"
    if mx - mn <= 18 and 150 <= mx < 232:
        return "maybe"
    if mx - mn >= 35:
        return "off"
    return None


def annotate(path: Path, cfg: dict):
    img = np.asarray(Image.open(path).convert("RGB")).astype(np.float32)
    gray = img.mean(axis=2)
    H, W = gray.shape
    dx = np.abs(np.diff(gray, axis=1)) > 30
    vprof = dx.sum(axis=0).astype(np.float32)
    vlines = peaks(vprof, 0.35)
    cols = equal_run(vlines, cfg["cols"] + 1)
    if cols is None:
        return None, f"no run of {cfg['cols'] + 1} equal vertical lines (found {len(vlines)} lines)"
    x0, x1 = cols[0], cols[-1]
    dy = np.abs(np.diff(gray[:, x0:x1], axis=0)) > 30
    hprof = dy.sum(axis=1).astype(np.float32)
    hlines = peaks(hprof, 0.5)
    bands = [(a, b) for a, b in zip(hlines[:-1], hlines[1:]) if b - a > 6]
    if not bands:
        return None, "no horizontal bands"
    hs = np.array([b - a for a, b in bands])
    med = np.median(hs[hs < np.percentile(hs, 75) + 1])
    rows = [(a, b) for a, b in bands if 0.7 * med <= (b - a) <= 1.35 * med]
    if len(rows) > 12:
        rows = rows[-12:]  # header and legend bands are above or not of row height
    if len(rows) != 12:
        return None, f"{len(rows)} data rows (median band {med:.0f}px)"
    cells = {}
    states = []
    for qi, (ya, yb) in enumerate(rows):
        row_states = []
        for ci in range(cfg["cols"]):
            xa, xb = cols[ci], cols[ci + 1]
            parts = [(xa, (xa + xb) / 2), ((xa + xb) / 2, xb)] if cfg.get("halves") else [(xa, xb)]
            for pa, pb in parts:
                mx, my = (pb - pa) * 0.3, (yb - ya) * 0.3
                patch = img[int(ya + my):int(yb - my), int(pa + mx):int(pb - mx)].reshape(-1, 3)
                st = classify(patch.mean(axis=0))
                if st is None:
                    return None, f"unclear colour row {qi} col {ci}: {patch.mean(axis=0).round()}"
                row_states.append(st)
        states.append(row_states)
        cells[QUEUES[qi]] = row_states
    geo = {"cols": cols, "rows": rows, "states": states}
    bbox = [int(x0), int(rows[0][0]), int(x1 - x0), int(rows[-1][1] - rows[0][0])]
    return (cells, bbox, geo), "ok"


def overlay(path: Path, geo, out: Path):
    im = Image.open(path).convert("RGB")
    d = ImageDraw.Draw(im)
    col = {"on": (0, 170, 0), "off": (230, 0, 0), "maybe": (255, 140, 0)}
    for qi, (ya, yb) in enumerate(geo["rows"]):
        st = geo["states"][qi]
        per = len(st) // (len(geo["cols"]) - 1)
        for k, state in enumerate(st):
            ci, part = divmod(k, per)
            xa, xb = geo["cols"][ci], geo["cols"][ci + 1]
            w = (xb - xa) / per
            cx = xa + w * (part + 0.5)
            cy = (ya + yb) / 2
            r = max(3, min(yb - ya, w) / 4)
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col[state])
    out.parent.mkdir(parents=True, exist_ok=True)
    im.thumbnail((1400, 1000))
    im.save(out, "JPEG", quality=85)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", required=True, choices=sorted(CFG))
    ap.add_argument("--overlay", action="store_true")
    a = ap.parse_args()
    cfg = CFG[a.provider]
    raw = RAW / a.provider
    ok = fail = 0
    for img in sorted(list(raw.glob("*.png")) + list(raw.glob("*.jpg"))):
        side = json.loads(img.with_suffix(".json").read_text(encoding="utf-8"))
        res, why = annotate(img, cfg)
        if res is None:
            fail += 1
            print(f"FAIL {img.name}: {why}")
            continue
        cells, bbox, geo = res
        label = {"provider": a.provider, "region": cfg["region"], "date": side["schedule_date"],
                 "slot_minutes": cfg["slot"], "queues": QUEUES, "cells": cells,
                 "table_bbox": bbox, "layout_note": cfg["note"],
                 "label_source": "auto-colour:annotate_grid.py"}
        if side.get("date_basis"):
            label["date_basis"] = side["date_basis"]
        ANN.mkdir(parents=True, exist_ok=True)
        (ANN / f"{img.stem}.json").write_text(json.dumps(label, ensure_ascii=False, indent=1), encoding="utf-8")
        if a.overlay:
            overlay(img, geo, ROOT / "data" / "_review" / "schedule_images" / a.provider / f"{img.stem}.jpg")
        ok += 1
    print(f"{a.provider}: labelled {ok}, failed {fail}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
