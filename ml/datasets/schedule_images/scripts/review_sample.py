"""Visual review of D3 (schedule_images) by opencode-v3k8.

For a deterministic 10 percent sample of ml/datasets/schedule_images/manifest.csv it renders, per image:
  - grid providers (table_bbox is set: khmelnytskoblenergo, zakarpattiaoblenergo, volynoblenergo):
    each of the 12 sub-queue rows cropped from the table at readable width, with the annotated
    48-cell strip right under it (off = red, maybe = amber, on = green), so a reviewer can compare
    cell by cell whether the annotation matches the picture;
  - card providers (no table_bbox: chernihivoblenergo, sumyoblenergo, loe-lviv): the original image
    on the left, the claimed 48-cell strips and outage ranges on the right.

Usage (from project root):
    ml/.venv/Scripts/python.exe -I data/_review/v3k8/make_sample.py
Writes data/_review/v3k8/<provider>/<image-stem>.jpg and data/_review/v3k8/sample.csv
"""
import csv
import hashlib
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[4]
MANIFEST = ROOT / "ml" / "datasets" / "schedule_images" / "manifest.csv"
OUT = ROOT / "data" / "_review" / "v3k8"
QUEUES = [f"{q}.{s}" for q in range(1, 7) for s in (1, 2)]
COL = {"on": (40, 140, 60), "off": (200, 30, 30), "maybe": (240, 160, 20)}
ROW_W = 940


def font(size: int):
    for name in ("arial.ttf", "segoeui.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def hhmm(slot: int) -> str:
    return f"{slot // 2:02d}:{'00' if slot % 2 == 0 else '30'}"


def ranges(cells: list[str]) -> list[tuple[int, int, str]]:
    """Contiguous runs of a non-'on' state as (start_slot, end_slot, state), end half-open."""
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


def strip(d: ImageDraw.ImageDraw, x0: int, y: int, w: int, h: int, row: list[str]) -> None:
    cw = w / 48
    for i, s in enumerate(row):
        d.rectangle([x0 + i * cw, y, x0 + (i + 1) * cw - 1, y + h], fill=COL[s])


def render_grid(img_path: Path, ann: dict, title: str) -> Image.Image:
    """One image: per sub-queue row the table band cropped at readable width, annotation strip below."""
    im = Image.open(img_path).convert("RGB")
    bx, by, bw, bh = ann["table_bbox"]
    row_h = bh / 12
    bands = []
    for i, q in enumerate(QUEUES):
        row = ann["cells"].get(q)
        if row is None:
            continue
        top = int(by + i * row_h)
        crop = im.crop((bx, top, bx + bw, int(by + (i + 1) * row_h)))
        crop = crop.resize((ROW_W, max(24, round(crop.height * ROW_W / crop.width))), Image.LANCZOS)
        bands.append((q, crop, row))
    head = 34
    block = 16 + 22  # strip + gap
    H = head + sum(c.height + block for _, c, _ in bands) + 10
    canvas = Image.new("RGB", (ROW_W + 20, H), (22, 22, 26))
    d = ImageDraw.Draw(canvas)
    f_mid, f_small = font(15), font(12)
    d.text((8, 6), title, fill=(240, 240, 240), font=f_mid)
    d.text((8, 24), "table band per sub-queue row, annotation strip under it; left edge of the table = 00:00",
           fill=(170, 170, 170), font=f_small)
    y = head
    for q, crop, row in bands:
        canvas.paste(crop, (10, y))
        d.text((10, y + crop.height + 3), q, fill=(235, 235, 235), font=f_small)
        strip(d, 10, y + crop.height + 16, ROW_W, 16, row)
        y += crop.height + block
    return canvas


def render_cards(img_path: Path, ann: dict, title: str) -> Image.Image:
    im = Image.open(img_path).convert("RGB")
    im.thumbnail((520, 760))
    panel_w = 560
    W = im.width + panel_w + 30
    line_h, strip_h = 26, 14
    panel_h = 30 + len(QUEUES) * (line_h + strip_h + 6) + 20
    H = max(im.height, panel_h)
    canvas = Image.new("RGB", (W, H), (24, 24, 28))
    canvas.paste(im, (0, 0))
    d = ImageDraw.Draw(canvas)
    f_mid, f_small = font(15), font(12)
    x0 = im.width + 15
    d.text((x0, 4), title, fill=(240, 240, 240), font=f_mid)
    d.text((x0, 24), f"layout: {(ann.get('layout_note') or '')[:90]}", fill=(170, 170, 170), font=f_small)
    y = 46
    for q in QUEUES:
        row = ann["cells"].get(q)
        if row is None:
            d.text((x0, y), f"{q}: MISSING", fill=(255, 80, 80), font=f_mid)
            y += line_h + strip_h + 6
            continue
        rs = ranges(row)
        txt = ", ".join(f"{hhmm(a)}-{hhmm(b)} {k}" for a, b, k in rs) if rs else "light all day"
        d.text((x0, y), f"{q}: {txt[:46]}", fill=(235, 235, 235), font=f_mid)
        y += line_h
        strip(d, x0, y, panel_w, strip_h, row)
        y += strip_h + 6
    return canvas


def main() -> int:
    rows = list(csv.DictReader(MANIFEST.open(encoding="utf-8")))
    missing = [r["file"] for r in rows if not r["annotation_file"].strip()]
    if missing:
        print(f"NOTE {len(missing)} manifest rows without annotation_file:")
        for m in missing:
            print("  ", m)
    annotated = [r for r in rows if r["annotation_file"].strip()]
    deterministic = sorted(annotated, key=lambda r: sha1(r["file"]))
    sample = [r for i, r in enumerate(deterministic) if i % 10 == 0]
    OUT.mkdir(parents=True, exist_ok=True)
    picked = []
    for r in sample:
        ann = json.loads((ROOT / r["annotation_file"]).read_text(encoding="utf-8"))
        cells = ann["cells"]
        stem = Path(r["file"]).stem
        title = f"{stem}  date={ann['date']}  split={r['split']}"
        if ann.get("table_bbox"):
            canvas = render_grid(ROOT / r["file"], ann, title)
        else:
            canvas = render_cards(ROOT / r["file"], ann, title)
        out = OUT / r["class"] / f"{stem}.jpg"
        out.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(out, "JPEG", quality=88)
        picked.append({"provider": r["class"], "file": r["file"], "split": r["split"], "date": ann["date"],
                       "overlay": str(out.relative_to(ROOT)).replace("\\", "/"),
                       "kind": "grid" if ann.get("table_bbox") else "cards"})
    with (OUT / "sample.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(picked[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(picked)
    print(f"sample {len(picked)} of {len(rows)} ({len(missing)} without annotation) -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())