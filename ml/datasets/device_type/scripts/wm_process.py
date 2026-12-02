"""Process Wikimedia Commons candidates (wm_collect.py) into D1 rows: size check, face check, pHash.

Input:  data/_meta/commons/candidates.csv and data/device_type/raw/commons/<class>/wm_<pageid>.<ext>
Output: data/device_type/processed/commons/<class>/wm_<pageid>.jpg (RGB JPEG q90, long side <= 1024)
        data/_meta/commons/processed.csv (manifest columns of ml/DATA_CONTRACT.md)

A Commons category is not a verified label, so every row gets needs_review=1: build_manifest.py keeps it
only after a keep/relabel decision in ml/datasets/device_type/review.csv (contact-sheet review).
Images with a face (YuNet score >= 0.7) are dropped. group = author (one photographer's series stays together).

Usage: ml/.venv/Scripts/python.exe -I ml/datasets/device_type/scripts/wm_process.py
"""
import csv
import hashlib
import sys
from collections import Counter
from pathlib import Path

import imagehash
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "ml" / "datasets" / "_tools"))
from faces import max_face_score  # noqa: E402

META = ROOT / "data" / "_meta" / "commons"
PROC = ROOT / "data" / "device_type" / "processed" / "commons"
COLS = ["file", "source_url", "license", "author", "collected_at", "class", "annotation_file", "split",
        "is_synthetic", "notes", "group"]
FACE_REJECT = 0.7


def main() -> int:
    with (META / "candidates.csv").open(encoding="utf-8") as f:
        cands = list(csv.DictReader(f))
    out, drops = [], Counter()
    for r in cands:
        src = ROOT / r["file"]
        if not src.exists():
            drops["missing"] += 1
            continue
        try:
            im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
        except Exception:  # noqa: BLE001
            drops["unreadable"] += 1
            continue
        if min(im.size) < 160:
            drops["too_small"] += 1
            continue
        im.thumbnail((1024, 1024), Image.LANCZOS)
        face = max_face_score(im)
        if face >= FACE_REJECT:
            drops["face_detected"] += 1
            continue
        dst = PROC / r["class"] / (Path(r["file"]).stem + ".jpg")
        dst.parent.mkdir(parents=True, exist_ok=True)
        im.save(dst, "JPEG", quality=90)
        author = r["author"] or "unknown"
        out.append({
            "file": dst.relative_to(ROOT).as_posix(), "source_url": r["source_url"], "license": r["license"],
            "author": author, "collected_at": r["collected_at"], "class": r["class"], "annotation_file": "",
            "split": "", "is_synthetic": "0",
            "notes": f"source=wikimedia-commons;category={r['category_found_in'].replace(';', ',')};"
                     f"phash={imagehash.phash(im)};needs_review=1",
            "group": "wm-author:" + hashlib.sha1(author.encode("utf-8")).hexdigest()[:12],
        })
    with (META / "processed.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    print("kept per class:", dict(Counter(r["class"] for r in out)))
    print("dropped:", dict(drops))
    return 0


if __name__ == "__main__":
    sys.exit(main())
