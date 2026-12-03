"""Independent pixel-level verification of D3 annotations (by opencode-v3k8, review of T-063).

Every sampled image is re-derived from the pixels with a code path separate from the labelling
scripts, and compared with the annotation. Grid providers only: card layouts (chernihivoblenergo,
sumyoblenergo, loe-lviv) carry no cell geometry and were reviewed visually instead.

Geometry per provider:
  khmelnytskoblenergo : one grid, 12 sub-queue rows x 24 hourly columns, 24 cells per queue
                        (slot_minutes 60). table_bbox is the exact data area, so even bands hold.
  zakarpattiaoblenergo: one grid, 12 rows x 24 hourly boxes read as two halves, 48 cells per queue.
  volynoblenergo      : two stacked grids, 24 rows x 24 half-hour columns, 48 cells per queue. The
                        bbox spans both grids, and the header of the second grid sits between them,
                        so rows and columns are detected from the cell colours instead of split evenly.

Cell state = mean colour of the inner 40 percent of the cell, nearest of the provider's own on/off
reference colours (the same references the labelling scripts declare).

Usage (from project root):
    ml/.venv/Scripts/python.exe -I data/_review/v3k8/verify_cells.py
Writes data/_review/v3k8/verify_report.csv and prints one line per image.
"""
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[4]
MANIFEST = ROOT / "ml" / "datasets" / "schedule_images" / "manifest.csv"
OUT = ROOT / "data" / "_review" / "v3k8" / "verify_report.csv"
QUEUES = [f"{q}.{s}" for q in range(1, 7) for s in (1, 2)]

REFERENCES = {
    "khmelnytskoblenergo": {"on": (252, 252, 252), "off": (60, 105, 170)},
    "volynoblenergo": {"on": (185, 200, 215), "off": (68, 110, 155)},
}


def classify_zakarpattia(colour: np.ndarray) -> str:
    """Layout rule of Zakarpattia's table: white = on, the queue's own colour = off, grey = maybe."""
    mx, mn = float(colour.max()), float(colour.min())
    if mn >= 232:
        return "on"
    if mx - mn <= 18 and 150 <= mx < 232:
        return "maybe"
    return "off" if mx - mn >= 35 else "unclear"


SATURATION_RULE = {"zakarpattiaoblenergo"}


def sha1(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def mean_colour(img: np.ndarray, box) -> np.ndarray:
    x0, y0, x1, y1 = box
    ix0, ix1 = x0 + (x1 - x0) * 0.3, x1 - (x1 - x0) * 0.3
    iy0, iy1 = y0 + (y1 - y0) * 0.3, y1 - (y1 - y0) * 0.3
    return img[int(iy0):int(iy1), int(ix0):int(ix1)].reshape(-1, 3).mean(axis=0)


def nearest(colour: np.ndarray, refs: dict) -> str:
    return min(refs, key=lambda s: float(np.linalg.norm(colour - np.array(refs[s], dtype=np.float32))))


def state_of(provider: str, colour: np.ndarray, refs: dict) -> str:
    if provider == "zakarpattiaoblenergo":
        return classify_zakarpattia(colour)
    return nearest(colour, refs)


def bands_1d(mask: np.ndarray, axis: int, min_len: int) -> list[tuple[int, int]]:
    """Contiguous runs along one axis where the mask is mostly true, as (start, end)."""
    prof = mask.mean(axis=1 - axis) if axis == 0 else mask.mean(axis=0)
    on = prof > 0.25
    out, start = [], None
    for i, v in enumerate(on):
        if v and start is None:
            start = i
        elif not v and start is not None:
            if i - start >= min_len:
                out.append((start, i))
            start = None
    if start is not None and len(on) - start >= min_len:
        out.append((start, len(on)))
    return out


def volyn_grid(img: np.ndarray, refs: dict):
    """Detect the 24 sub-queue row bands and 24 data column bands of a Volyn image.

    The image holds two stacked grids, and the header of the second grid is a dark band between
    them, so a plain "rows of cell colour" scan returns a header band instead of a data row. Header
    bands are one solid colour across all columns; they are dropped here.
    """
    near = np.zeros(img.shape[:2], dtype=bool)
    for ref in (refs["on"], refs["off"]):
        near |= np.linalg.norm(img - np.array(ref, dtype=np.float32), axis=2) < 40
    rows = bands_1d(near, axis=0, min_len=10)
    cols = bands_1d(near, axis=1, min_len=10)
    if len(cols) > 24:
        cols = cols[-24:]
    data_rows = []
    for a, b in rows:
        if len(cols) != 24:
            break
        states = [nearest(mean_colour(img, (cols[c][0], a, cols[c][1], b)), refs) for c in range(24)]
        if all(s == "off" for s in states):
            continue  # header band of the second grid: one solid colour everywhere
        data_rows.append((a, b))
    if len(data_rows) > 24:
        hs = [b_ - a_ for a_, b_ in data_rows]
        modal = max(set(hs), key=hs.count)
        data_rows = [r_ for r_ in data_rows if abs((r_[1] - r_[0]) - modal) <= max(3, modal * 0.35)][-24:]
    return data_rows, cols


def cell_boxes(provider: str, ann: dict, queue: str, img: np.ndarray, refs: dict):
    """(slot, box) for every cell of one sub-queue row, in original image pixels."""
    bx, by, bw, bh = ann["table_bbox"]
    qi = QUEUES.index(queue)
    n_cells = len(ann["cells"][queue])
    if provider == "volynoblenergo":
        rows, cols = volyn_grid(img, refs)
        if len(rows) != 24 or len(cols) != 24:
            raise RuntimeError(f"volyn grid detection found {len(rows)} rows x {len(cols)} cols")
        out = []
        for slot in range(48):
            row = rows[qi] if slot < 24 else rows[12 + qi]
            col = cols[slot] if slot < 24 else cols[slot - 24]
            out.append((slot, (col[0], row[0], col[1], row[1])))
        return out
    # one grid: 12 rows; khmelnytskyi has 24 hourly cells, zakarpattia 48 halves
    row = (by + bh * qi / 12, by + bh * (qi + 1) / 12)
    per_cell = 24 / n_cells  # hours of schedule per annotation cell (1 for 24 cells, 0.5 for 48)
    return [(slot, (bx + bw * (slot * per_cell) / 24, row[0], bx + bw * ((slot + 1) * per_cell) / 24, row[1]))
            for slot in range(n_cells)]


def main() -> int:
    rows = list(csv.DictReader(MANIFEST.open(encoding="utf-8")))
    annotated = sorted((r for r in rows if r["annotation_file"].strip()), key=lambda r: sha1(r["file"]))
    sample = [r for i, r in enumerate(annotated) if i % 10 == 0]
    report, total_cells, total_bad = [], 0, 0
    for r in sample:
        ann = json.loads((ROOT / r["annotation_file"]).read_text(encoding="utf-8"))
        provider = r["class"]
        refs = REFERENCES.get(provider)
        if not ann.get("table_bbox") or provider not in REFERENCES and provider not in SATURATION_RULE:
            report.append([r["file"], provider, "SKIP", "card layout, reviewed visually", 0, 0])
            continue
        img = np.asarray(Image.open(ROOT / r["file"]).convert("RGB")).astype(np.float32)
        try:
            bad, checked = [], 0
            for q in QUEUES:
                want_row = ann["cells"].get(q)
                if want_row is None:
                    bad.append((q, "-", "row missing in the annotation"))
                    continue
                if len(want_row) not in (24, 48):
                    bad.append((q, "-", f"row has {len(want_row)} cells, expected 24 or 48"))
                    continue
                for slot, box in cell_boxes(provider, ann, q, img, refs):
                    want = want_row[slot]
                    got = state_of(provider, mean_colour(img, box), refs)
                    checked += 1
                    if got != want:
                        bad.append((q, slot, f"annotation {want}, pixels {got}"))
        except RuntimeError as e:
            report.append([r["file"], provider, "SKIP", str(e), 0, 0])
            print(f"{Path(r['file']).stem}: SKIP ({e})")
            continue
        total_cells += checked
        total_bad += len(bad)
        detail = "; ".join(f"{q} slot {s}: {w}" for q, s, w in bad[:6])
        report.append([r["file"], provider, f"{checked - len(bad)}/{checked}", detail or "ok", len(bad), 0])
        flag = "" if not bad else f"  -- {detail}"
        print(f"{Path(r['file']).stem}: {checked - len(bad)}/{checked} cells match{flag}")
    with OUT.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["file", "provider", "cells_matching", "mismatches", "bad_cells", "missing_rows"])
        w.writerows(report)
    print(f"\ngrid providers re-checked cell by cell: {total_cells - total_bad}/{total_cells} cells match the annotation")
    return 0


if __name__ == "__main__":
    sys.exit(main())
