"""Zoomed crops of the exact cells a D3 annotation claims, for pixel-level visual review.

For every sampled image it prints the claimed outage ranges and writes one image per queue that
has an outage: a wide crop of that sub-queue row with the on/off cell boundaries drawn and the
claimed off ranges shaded, at 3x zoom. A reviewer then checks: are the shaded cells really the
coloured (no-power) ones in the picture?

Usage (from project root):
    ml/.venv/Scripts/python.exe -I data/_review/v3k8/zoom_cells.py
Writes data/_review/v3k8/zoom/<provider>/<stem>__<queue>.jpg and prints the claimed ranges.
"""
import csv
import hashlib
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[4]
MANIFEST = ROOT / "ml" / "datasets" / "schedule_images" / "manifest.csv"
OUT = ROOT / "data" / "_review" / "v3k8" / "zoom"
QUEUES = [f"{q}.{s}" for q in range(1, 7) for s in (1, 2)]


def font(size: int):
    for name in ("arial.ttf", "segoeui.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def hhmm(slot: int) -> str:
    return f"{slot // 2:02d}:{'00' if slot % 2 == 0 else '30'}"


def runs(cells: list[str]):
    out, start, kind = [], None, None
    for i, s in enumerate(cells + ["on"]):
        if s != "on" and start is None:
            start, kind = i, s
        elif s == "on" and start is not None:
            out.append((start, i, kind))
            start = None
    return out


def sha1(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def cell_rect(provider: str, ann: dict, queue: str, slot: int):
    """Pixel rectangle of one 30-minute cell, per provider geometry, or None for card layouts."""
    bbox = ann.get("table_bbox")
    if not bbox:
        return None
    bx, by, bw, bh = bbox
    qi = QUEUES.index(queue)
    if provider == "volynoblenergo":
        # bbox spans two stacked grids (00-12 and 12-24), 12 sub-queue rows x 24 half-hour columns each
        rows, cols, stack = 24, 24, True
    else:
        rows, cols, stack = 12, 24, False
    col = slot if not stack else (slot if slot < 24 else slot - 24)
    row = qi if not stack else (qi if slot < 24 else 12 + qi)
    cx0 = bx + bw * (col / cols)
    cx1 = bx + bw * ((col + 1) / cols)
    cy0 = by + bh * (row / rows)
    cy1 = by + bh * ((row + 1) / rows)
    return int(cx0), int(cy0), int(cx1), int(cy1)


def bands_of(provider: str, ann: dict, queue: str) -> list[dict]:
    """Row bands that hold this queue's cells: grid providers give one band per stacked grid."""
    bbox = ann.get("table_bbox")
    if not bbox:
        return []
    bx, by, bw, bh = bbox
    qi = QUEUES.index(queue)
    if provider == "volynoblenergo":
        out = []
        for row in (qi, 12 + qi):
            y0, y1 = by + bh * (row / 24), by + bh * ((row + 1) / 24)
            out.append({"x0": bx, "x1": bx + bw, "y0": y0, "y1": y1, "slots": list(range(24)) if row < 12 else list(range(24, 48))})
        return out
    y0, y1 = by + bh * (qi / 12), by + bh * ((qi + 1) / 12)
    return [{"x0": bx, "x1": bx + bw, "y0": y0, "y1": y1, "slots": list(range(48))}]


def slot_x(provider: str, ann: dict, slot: int) -> tuple[float, float]:
    """Horizontal extent of one half-hour column inside the table."""
    bx, _, bw, _ = ann["table_bbox"]
    cols = 24 if provider == "volynoblenergo" else 24
    col = slot if (provider != "volynoblenergo" or slot < 24) else slot - 24
    return bx + bw * (col / cols), bx + bw * ((col + 1) / cols)


def main() -> int:
    rows = list(csv.DictReader(MANIFEST.open(encoding="utf-8")))
    annotated = sorted((r for r in rows if r["annotation_file"].strip()), key=lambda r: sha1(r["file"]))
    sample = [r for i, r in enumerate(annotated) if i % 10 == 0]
    OUT.mkdir(parents=True, exist_ok=True)
    f = font(16)
    report = []
    for r in sample:
        ann = json.loads((ROOT / r["annotation_file"]).read_text(encoding="utf-8"))
        cells = ann["cells"]
        stem = Path(r["file"]).stem
        for q in QUEUES:
            row = cells.get(q)
            if row is None:
                report.append(f"{stem} {q}: MISSING ROW")
                continue
            rr = runs(row)
            if not rr:
                continue
            txt = ", ".join(f"{hhmm(a)}-{hhmm(b)} {k}" for a, b, k in rr)
            report.append(f"{stem} {q}: {txt}")
            bands = bands_of(r["class"], ann, q)
            if not bands:
                continue  # card layouts have no cell geometry to crop
            im = Image.open(ROOT / r["file"]).convert("RGB")
            bx, by, bw, bh = ann["table_bbox"]
            pad = int(bh / 24)
            for bi, band in enumerate(bands):
                claimed = [a for a, b, _ in rr if band["slots"][0] <= a < band["slots"][-1] + 1]
                if not claimed:
                    continue
                top = max(0, int(band["y0"] - pad))
                bottom = min(im.height, int(band["y1"] + pad))
                crop = im.crop((int(band["x0"]), top, int(band["x1"]), bottom))
                scale = 3
                crop = crop.resize((crop.width * scale, crop.height * scale), Image.LANCZOS)
                canvas = Image.new("RGB", (crop.width + 16, crop.height + 40), (20, 20, 24))
                canvas.paste(crop, (8, 36))
                d = ImageDraw.Draw(canvas)
                hours = f"{hhmm(band['slots'][0])}-{hhmm(band['slots'][-1])}"
                d.text((8, 4), f"{stem} {q} band {hours}: claimed {txt}", fill=(240, 240, 240), font=f)
                y_top = int((band["y0"] - top) * scale)
                y_bot = int((band["y1"] - top) * scale)
                for a, b, kind in rr:
                    if not (band["slots"][0] <= a <= band["slots"][-1]):
                        continue
                    xa, _ = slot_x(r["class"], ann, a)
                    xb, _ = slot_x(r["class"], ann, min(b - 1, band["slots"][-1]))
                    pxa, pxb = int((xa - bx) * scale) + 8, int((xb - bx) * scale) + 8
                    shade = Image.new("RGBA", (max(1, pxb - pxa), max(1, y_bot - y_top)), (255, 0, 0, 55))
                    canvas.paste(shade, (pxa, y_top + 36), shade)
                    d.line([(pxa, y_top + 36), (pxa, y_bot + 36)], fill=(255, 60, 60), width=2)
                    d.line([(pxb, y_top + 36), (pxb, y_bot + 36)], fill=(255, 60, 60), width=2)
                tag = "" if len(bands) == 1 else f"__b{bi}"
                out = OUT / r["class"] / f"{stem}__{q.replace('.', '-')}{tag}.jpg"
            out.parent.mkdir(parents=True, exist_ok=True)
            canvas.save(out, "JPEG", quality=88)
    (OUT / "claimed_ranges.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"wrote {OUT}/claimed_ranges.txt ({len(report)} rows with outages) and zoom crops")
    return 0


if __name__ == "__main__":
    sys.exit(main())