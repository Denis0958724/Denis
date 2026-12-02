"""Make numbered contact sheets (grids of thumbnails) for fast visual review of a dataset.

Usage (from project root):
    ml/.venv/Scripts/python.exe -I ml/datasets/_tools/contact_sheet.py \
        --csv data/_meta/openimages/processed.csv --filter-class powerbank \
        --out data/_review/device_type/powerbank --cols 6 --rows 5 --thumb 200

Writes sheet_000.jpg, sheet_001.jpg ... plus index.csv (sheet,cell,file) so a reviewer can
refer to images as "sheet 3 cell 17". Input CSV must have a `file` column (path from project
root) and optionally `class`.
"""
import argparse
import csv
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[3]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--filter-class", default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cols", type=int, default=6)
    ap.add_argument("--rows", type=int, default=5)
    ap.add_argument("--thumb", type=int, default=200)
    args = ap.parse_args()

    with (ROOT / args.csv).open(encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if not args.filter_class or r.get("class") == args.filter_class]
    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)
    per = args.cols * args.rows
    t = args.thumb
    try:
        font = ImageFont.truetype("arial.ttf", 18)
    except OSError:
        font = ImageFont.load_default()
    index = []
    for s in range(0, len(rows), per):
        chunk = rows[s:s + per]
        sheet = Image.new("RGB", (args.cols * t, args.rows * t), (40, 40, 40))
        d = ImageDraw.Draw(sheet)
        for i, r in enumerate(chunk):
            p = ROOT / r["file"]
            try:
                im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
            except Exception:  # noqa: BLE001
                continue
            im.thumbnail((t - 4, t - 24))
            x, y = (i % args.cols) * t, (i // args.cols) * t
            sheet.paste(im, (x + 2 + (t - 4 - im.width) // 2, y + 22))
            d.rectangle([x, y, x + 34, y + 20], fill=(255, 255, 0))
            d.text((x + 3, y + 1), str(i), fill=(0, 0, 0), font=font)
            index.append({"sheet": s // per, "cell": i, "file": r["file"]})
        sheet.save(out / f"sheet_{s // per:03d}.jpg", "JPEG", quality=85)
    with (out / "index.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["sheet", "cell", "file"])
        w.writeheader()
        w.writerows(index)
    print(f"{len(rows)} images -> {(len(rows) + per - 1) // per} sheets in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
