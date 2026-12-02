"""Contact sheets for visual review of downloaded images (owner: claude-h7w2, T-064).

Each sheet is a grid of numbered thumbnails. The reviewer records decisions by number with review.py.
The index of every sheet is saved next to it as <sheet>.json, so a number maps back to a file.
Sheet names: <source>__<class>__<nn> (double underscores, class names contain single ones).

Usage:
    ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/contact_sheet.py --source giz --class other
    ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/contact_sheet.py --source giz --class other --unreviewed
    ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/contact_sheet.py --files list.txt --name d7n4__router
Output: data/_review/<sheet>.jpg and .json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import DATA, ROOT, Registry  # noqa: E402

OUT = DATA / "_review"


def make_sheets(files: list[str], prefix: str, cols: int, rows: int, tile: int) -> list[Path]:
    from PIL import Image, ImageDraw, ImageFont

    OUT.mkdir(parents=True, exist_ok=True)
    try:
        font = ImageFont.truetype("arial.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
    per = cols * rows
    sheets = []
    for s in range(0, len(files), per):
        chunk = files[s:s + per]
        sheet = Image.new("RGB", (cols * tile, rows * tile), (40, 40, 40))
        d = ImageDraw.Draw(sheet)
        index = {}
        for i, f in enumerate(chunk):
            n = s + i
            try:
                im = Image.open(ROOT / f).convert("RGB")
            except OSError:
                continue
            im.thumbnail((tile - 6, tile - 6))
            x, y = (i % cols) * tile, (i // cols) * tile
            sheet.paste(im, (x + (tile - im.size[0]) // 2, y + (tile - im.size[1]) // 2))
            d.rectangle([x, y, x + 52, y + 26], fill=(255, 255, 0))
            d.text((x + 3, y + 1), str(n), fill=(0, 0, 0), font=font)
            index[n] = f
        p = OUT / f"{prefix}__{s // per:02d}.jpg"
        sheet.save(p, quality=85)
        p.with_suffix(".json").write_text(json.dumps(index, ensure_ascii=False, indent=0), encoding="utf-8")
        sheets.append(p)
    return sheets


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source")
    ap.add_argument("--class", dest="cls")
    ap.add_argument("--files", help="text file with project-relative paths, one per line")
    ap.add_argument("--name", help="sheet prefix for --files, <source>__<class>")
    ap.add_argument("--unreviewed", action="store_true")
    ap.add_argument("--clip-sort", action="store_true", help="order by CLIP probability of the class")
    ap.add_argument("--cols", type=int, default=8)
    ap.add_argument("--rows", type=int, default=6)
    ap.add_argument("--tile", type=int, default=200)
    a = ap.parse_args()
    if a.files:
        files = [x.strip() for x in Path(a.files).read_text(encoding="utf-8").splitlines() if x.strip()]
        prefix = a.name
    else:
        reg = Registry()
        files = sorted(r["file"] for r in reg.ok(a.source, a.cls))
        prefix = f"{a.source}__{a.cls}"
    if a.unreviewed:
        from review import load
        done = load()
        files = [f for f in files if f not in done]
    if a.clip_sort and a.cls:
        # most likely positives first, so the reviewer sees runs of similar decisions
        from clip_score import OUT as CLIP_OUT
        sc = json.loads(CLIP_OUT.read_text(encoding="utf-8")) if CLIP_OUT.exists() else {}
        files.sort(key=lambda f: -sc.get(f, {}).get("p", {}).get(a.cls, 0.0))
    for p in make_sheets(files, prefix, a.cols, a.rows, a.tile):
        print(p.relative_to(ROOT).as_posix())
    print(f"{len(files)} images")
    return 0


if __name__ == "__main__":
    sys.exit(main())
