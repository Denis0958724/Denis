"""Automatic cell labels for Volynoblenergo schedule images (layout described in SOURCES.md, section 1).

Layout: two stacked grids (00:00-12:00 and 12:00-24:00), 12 sub-queue rows (1.1 .. 6.2) x 24 half-hour
columns each, cells separated by white gaps. Light grey-blue = on, dark blue = off, no "maybe".

Method: mask of cell colours -> connected components -> keep components with the modal data-cell size ->
cluster centres into rows and columns -> expect exactly 24 rows x 24 columns -> state by mean colour.
Any deviation (count, colour far from both references) marks the image as failed; nothing is guessed.

Writes ml/datasets/schedule_images/annotations/<stem>.json in the ml/DATA_CONTRACT.md D3 format with
"label_source": "auto-colour:annotate_volyn.py", and overlays for visual checks in data/_review/schedule_images/.

Usage: ml/.venv/Scripts/python.exe -I ml/datasets/schedule_images/scripts/annotate_volyn.py [--overlay]
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _d3common import ANN  # noqa: E402  (D3_ANN, T-096)
from _d3common import RAW as _RAW  # noqa: E402

RAW = _RAW / "volynoblenergo"
REV = ROOT / "data" / "_review" / "schedule_images" / "volyn"
ON = np.array([185, 200, 215], dtype=np.float32)
OFF = np.array([68, 110, 155], dtype=np.float32)
QUEUES = [f"{q}.{s}" for q in range(1, 7) for s in (1, 2)]


def cluster_1d(values, tol):
    vals = sorted(values)
    groups = [[vals[0]]]
    for v in vals[1:]:
        if v - groups[-1][-1] <= tol:
            groups[-1].append(v)
        else:
            groups.append([v])
    return [float(np.mean(g)) for g in groups]


def annotate(path: Path):
    img = np.asarray(Image.open(path).convert("RGB")).astype(np.float32)
    d_on = np.linalg.norm(img - ON, axis=2)
    d_off = np.linalg.norm(img - OFF, axis=2)
    mask = ((d_on < 22) | (d_off < 30)).astype(np.uint8)
    n, lab, stats, cent = cv2.connectedComponentsWithStats(mask, connectivity=4)
    boxes = stats[1:]
    big = boxes[(boxes[:, 2] > 15) & (boxes[:, 3] > 15)]
    if len(big) < 100:
        return None, "too few components"
    # modal cell size among the components
    ws, hs = big[:, 2], big[:, 3]
    mw = np.bincount(ws).argmax()
    mh = np.bincount(hs).argmax()
    cells = big[(np.abs(ws - mw) <= 3) & (np.abs(hs - mh) <= 3)]
    # header time cells have the same width but contain white text: they are separate components with
    # a fill ratio well below 1; data cells are solid
    solid = []
    for x, y, w, h, area in cells:
        if area >= 0.97 * w * h:
            solid.append((x, y, w, h))
    if len(solid) < 500:
        return None, f"solid cells {len(solid)}"
    xs = cluster_1d([x + w / 2 for x, y, w, h in solid], tol=mw / 3)
    ys = cluster_1d([y + h / 2 for x, y, w, h in solid], tol=mh / 3)
    # drop clusters with few cells (legend squares, summary table)
    cx_all = np.array([x + w / 2 for x, y, w, h in solid])
    cy_all = np.array([y + h / 2 for x, y, w, h in solid])
    xs = [c for c in xs if np.sum(np.abs(cx_all - c) <= mw / 3) >= 20]
    ys = [c for c in ys if np.sum(np.abs(cy_all - c) <= mh / 3) >= 20]
    # the sub-queue column cells may also be solid squares; keep the 24 right-most columns
    if len(xs) < 24 or len(ys) != 24:
        return None, f"grid {len(xs)} cols x {len(ys)} rows"
    xs = xs[-24:]
    states = np.empty((24, 24), dtype=object)
    for ri, cy in enumerate(ys):
        for ci, cx in enumerate(xs):
            x0, x1 = int(cx - mw * 0.3), int(cx + mw * 0.3)
            y0, y1 = int(cy - mh * 0.3), int(cy + mh * 0.3)
            m = img[y0:y1, x0:x1].reshape(-1, 3).mean(axis=0)
            don, doff = np.linalg.norm(m - ON), np.linalg.norm(m - OFF)
            if min(don, doff) > 25:
                return None, f"unknown colour at row {ri} col {ci}: {m.round()}"
            states[ri, ci] = "on" if don < doff else "off"
    cells_by_q = {}
    for qi, q in enumerate(QUEUES):
        cells_by_q[q] = list(states[qi]) + list(states[12 + qi])  # 48 half-hour slots from 00:00
    x0 = int(xs[0] - mw / 2)
    x1 = int(xs[-1] + mw / 2)
    y0 = int(ys[0] - mh / 2)
    y1 = int(ys[-1] + mh / 2)
    geo = {"xs": xs, "ys": ys, "mw": int(mw), "mh": int(mh), "states": states}
    return (cells_by_q, [x0, y0, x1 - x0, y1 - y0], geo), "ok"


def overlay(path: Path, geo, out: Path):
    im = Image.open(path).convert("RGB")
    d = ImageDraw.Draw(im)
    for ri, cy in enumerate(geo["ys"]):
        for ci, cx in enumerate(geo["xs"]):
            s = geo["states"][ri, ci]
            r = 8
            col = (255, 0, 0) if s == "off" else (0, 170, 0)
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
    im.thumbnail((900, 1200))
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, "JPEG", quality=85)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--overlay", action="store_true")
    a = ap.parse_args()
    ok = fail = 0
    for png in sorted(RAW.glob("*.png")):
        side = json.loads(png.with_suffix(".json").read_text(encoding="utf-8"))
        res, why = annotate(png)
        if res is None:
            fail += 1
            print(f"FAIL {png.name}: {why}")
            continue
        cells, bbox, geo = res
        date = side.get("schedule_date") or side.get("date") or png.stem.split("_")[1]
        if len(date) == 8 and date.isdigit():
            date = f"{date[:4]}-{date[4:6]}-{date[6:]}"
        label = {
            "provider": "volynoblenergo", "region": "volyn", "date": date, "slot_minutes": 30,
            "queues": QUEUES, "cells": cells, "table_bbox": bbox,
            "layout_note": "two stacked grids 00-12 and 12-24, sub-queue rows, 30 min columns",
            "label_source": "auto-colour:annotate_volyn.py",
        }
        ANN.mkdir(parents=True, exist_ok=True)
        (ANN / f"{png.stem}.json").write_text(json.dumps(label, ensure_ascii=False, indent=1), encoding="utf-8")
        if a.overlay:
            overlay(png, geo, REV / f"{png.stem}.jpg")
        ok += 1
    print(f"labelled {ok}, failed {fail}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
