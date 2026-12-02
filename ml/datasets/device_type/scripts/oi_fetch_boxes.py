"""Stream Open Images bounding boxes and image metadata, keep only what D1 needs.

One streamed HTTP request per file, nothing large is stored. Outputs in data/_meta/openimages/:
- boxes_filtered.csv: ImageID,Subset,LabelName,XMin,XMax,YMin,YMax,IsOccluded,IsTruncated,IsGroupOf,IsDepiction,IsInside
  (rows for our class labels and for people labels, used to exclude images with people);
- images_meta.csv: ImageID,Subset,OriginalURL,OriginalLandingURL,License,AuthorProfileURL,Author,Title,Rotation
  (only for images that have at least one of our class boxes).

Usage (from project root):
    ml/.venv/Scripts/python.exe -I ml/datasets/device_type/scripts/oi_fetch_boxes.py
"""
import csv
import io
import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
CLASS_MAP = ROOT / "ml" / "datasets" / "device_type" / "oi_class_map.json"
OUT_DIR = ROOT / "data" / "_meta" / "openimages"
UA = "SvitloPlanerData/0.1 (student hackathon project; dataset research)"
GCS = "https://storage.googleapis.com/openimages/"
BOX_FILES = {
    "validation": "v5/validation-annotations-bbox.csv",
    "test": "v5/test-annotations-bbox.csv",
    "train": "v6/oidv6-train-annotations-bbox.csv",
}
META_FILES = {
    "validation": "2018_04/validation/validation-images-with-rotation.csv",
    "test": "2018_04/test/test-images-with-rotation.csv",
    "train": "2018_04/train/train-images-boxable-with-rotation.csv",
}
BOX_COLS = ["XMin", "XMax", "YMin", "YMax", "IsOccluded", "IsTruncated", "IsGroupOf", "IsDepiction", "IsInside"]
META_COLS = ["OriginalURL", "OriginalLandingURL", "License", "AuthorProfileURL", "Author", "Title", "Rotation"]


def stream_csv(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    resp = urllib.request.urlopen(req, timeout=120)
    text = io.TextIOWrapper(resp, encoding="utf-8", newline="")
    return resp, csv.reader(text)


def main() -> int:
    cfg = json.loads(CLASS_MAP.read_text(encoding="utf-8"))
    class_labels: set[str] = set()
    for c in cfg["classes"].values():
        class_labels.update(c["labels"].keys())
    people = set(cfg["exclude_people"].keys())
    wanted = class_labels | people
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    images_with_class: set[str] = set()
    box_path = OUT_DIR / "boxes_filtered.csv"
    tmp = box_path.with_suffix(".csv.part")
    with tmp.open("w", encoding="utf-8", newline="") as fout:
        w = csv.writer(fout)
        w.writerow(["ImageID", "Subset", "LabelName"] + BOX_COLS)
        for subset, name in BOX_FILES.items():
            t0, n, kept = time.time(), 0, 0
            resp, r = stream_csv(GCS + name)
            with resp:
                header = next(r)
                idx = {h: i for i, h in enumerate(header)}
                for row in r:
                    n += 1
                    lab = row[idx["LabelName"]]
                    if lab in wanted:
                        iid = row[idx["ImageID"]]
                        w.writerow([iid, subset, lab] + [row[idx[c]] for c in BOX_COLS])
                        kept += 1
                        if lab in class_labels:
                            images_with_class.add(iid)
            print(f"boxes {subset}: {n} rows, kept {kept}, {time.time() - t0:.0f}s", flush=True)
            time.sleep(3)
    tmp.replace(box_path)

    meta_path = OUT_DIR / "images_meta.csv"
    tmp = meta_path.with_suffix(".csv.part")
    with tmp.open("w", encoding="utf-8", newline="") as fout:
        w = csv.writer(fout)
        w.writerow(["ImageID", "Subset"] + META_COLS)
        for subset, name in META_FILES.items():
            t0, n, kept = time.time(), 0, 0
            resp, r = stream_csv(GCS + name)
            with resp:
                header = next(r)
                idx = {h: i for i, h in enumerate(header)}
                for row in r:
                    n += 1
                    iid = row[idx["ImageID"]]
                    if iid in images_with_class:
                        w.writerow([iid, subset] + [row[idx[c]] if c in idx else "" for c in META_COLS])
                        kept += 1
            print(f"meta {subset}: {n} rows, kept {kept}, {time.time() - t0:.0f}s", flush=True)
            time.sleep(3)
    tmp.replace(meta_path)
    print(f"images with class boxes: {len(images_with_class)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
