"""GIZ e-waste photos (Hugging Face, CC BY 4.0) -> crops for D1 (owner: claude-h7w2, T-064).

Dataset: https://huggingface.co/datasets/GIZ/e-waste-dataset-COCO-labels (license cc-by-4.0, curated by
GIZ Data Lab; real phone photos taken at scrapyards in Ghana, October 2025; boxes made in Label Studio).
We use it for:
- `other`: computer monitors and TVs, desktop computer towers, microwaves (box-shaped devices that the
  model can confuse with UPS units and power stations);
- `laptop`: laptops in an unusual context.
Air conditioners, compressors and fridges are not used.

Every box is cut with a 15 % margin (as for Open Images in ml/DATA_CONTRACT.md); crops smaller than
160 px on the short side or smaller than 3 % of the photo are skipped. Group = phone prefix + date
(one photographer and one day), so one session never lands in two splits.

    ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/hf_giz.py [--max-per-class 250]
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import DATA, ROOT, Fetcher, Registry, crop_box, log, save_image  # noqa: E402

REPO = "GIZ/e-waste-dataset-COCO-labels"
BASE = f"https://huggingface.co/datasets/{REPO}/resolve/main/"
LANDING = f"https://huggingface.co/datasets/{REPO}"
ANN = "COCO with Pictures/result.json"
CLASS_MAP = {"Computers": "other", "TV": "other", "Microwave": "other", "Laptops": "laptop"}
LICENSE = "CC-BY-4.0"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
AUTHOR = "GIZ Data Lab"


def session_group(fname: str) -> str:
    m = re.search(r"(IMG|PXL)_(\d{8})", fname)
    return f"giz-{m.group(1).lower()}-{m.group(2)}" if m else "giz-unknown"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-per-class", type=int, default=250)
    ap.add_argument("--min-side", type=int, default=160)
    a = ap.parse_args()

    f = Fetcher(delay=1.5, timeout=120)
    status, coco = f.get_json(BASE + quote(ANN))
    if status != 200 or not coco:
        log(f"annotations not available: {status}")
        return 1
    cats = {c["id"]: c["name"] for c in coco["categories"]}
    images = {im["id"]: im for im in coco["images"]}
    boxes = defaultdict(list)
    for an in coco["annotations"]:
        name = cats.get(an["category_id"])
        if name in CLASS_MAP:
            boxes[an["image_id"]].append((an["id"], CLASS_MAP[name], name, an["bbox"]))
    log(f"categories {dict(Counter(cats[a['category_id']] for a in coco['annotations']))}")
    log(f"images with used boxes: {len(boxes)}")

    reg = Registry()
    per_class = Counter(r["query_class"] for r in reg.ok("giz"))
    for image_id in sorted(boxes):
        im = images[image_id]
        fname = Path(im["file_name"].replace("\\", "/")).name
        todo = [b for b in boxes[image_id] if f"giz:{b[0]}" not in reg and per_class[b[1]] < a.max_per_class]
        if not todo:
            continue
        url = BASE + quote("COCO with Pictures/images/" + fname)
        try:
            resp = f.get_bytes(url)
        except Exception as e:  # network error: skip this image
            log(f"error {fname}: {type(e).__name__}")
            continue
        if resp.status != 200:
            log(f"http {resp.status} {fname}")
            continue
        area_img = float(im["width"] * im["height"])
        for ann_id, cls, name, bbox in todo:
            key = f"giz:{ann_id}"
            row = {"key": key, "source": "giz", "query_class": cls, "ok": False}
            x, y, w, h = bbox
            if w * h < 0.03 * area_img:
                row["reason"] = "box under 3 % of photo"
                reg.put(row)
                continue
            crop, frame = crop_box(resp.body, (x, y, w, h), (im["width"], im["height"]))
            if crop is None:
                row["reason"] = frame
                reg.put(row)
                continue
            out = DATA / "device_type" / "raw" / "giz" / cls / f"giz_{Path(fname).stem[:8]}_{ann_id}.jpg"
            info = save_image(crop, out)
            if info is None or min(info["orig_w"], info["orig_h"]) < a.min_side:
                out.unlink(missing_ok=True)
                row["reason"] = "crop too small"
                reg.put(row)
                continue
            row.update(info)
            row.update({
                "ok": True, "file": out.relative_to(ROOT).as_posix(), "license_code": LICENSE,
                "license_url": LICENSE_URL, "author": AUTHOR, "author_url": "https://huggingface.co/GIZ",
                "landing_url": LANDING, "image_url": url, "title": f"{name} ({fname})",
                "group": session_group(fname), "extra": f"giz_label={name};bbox={x:.0f},{y:.0f},{w:.0f},{h:.0f};frame={frame}",
            })
            reg.put(row)
            per_class[cls] += 1
        reg.save()
        log(f"{fname}: {dict(per_class)}")
    reg.save()
    log(f"done: {dict(per_class)}; requests {f.requests}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
