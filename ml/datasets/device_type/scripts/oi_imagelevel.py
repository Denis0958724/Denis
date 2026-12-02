"""Open Images image-level candidates (no boxes) for the rare D1 classes.

For classes marked needs_review in oi_class_map.json that have almost no boxed images
(powerbank, router, ups, battery_12v), take human-verified image-level labels, drop images with
people, fetch author/license metadata by streaming the full v6 image list, then download.
Every image must be checked by eye (contact sheets) before it goes into the manifest.

Usage (from project root):
    oi_imagelevel.py meta                 -> data/_meta/openimages/il_selection.csv
    oi_imagelevel.py download --delay 3   -> data/device_type/raw/openimages_il/<class>/<ImageID>.jpg
    oi_imagelevel.py process              -> data/_meta/openimages/il_processed.csv (all rows need review)
"""
import argparse
import csv
import hashlib
import io
import json
import sys
import time
import urllib.request
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
META = ROOT / "data" / "_meta" / "openimages"
RAW = ROOT / "data" / "device_type" / "raw" / "openimages_il"
PROC = ROOT / "data" / "device_type" / "processed" / "openimages_il"
CLASS_MAP = ROOT / "ml" / "datasets" / "device_type" / "oi_class_map.json"
UA = "SvitloPlanerData/0.1 (student hackathon project; dataset research)"
ALL_META = "https://storage.googleapis.com/openimages/v6/oidv6-train-images-with-labels-with-rotation.csv"
VAL_META = "https://storage.googleapis.com/openimages/2018_04/validation/validation-images-with-rotation.csv"
TEST_META = "https://storage.googleapis.com/openimages/2018_04/test/test-images-with-rotation.csv"
S3 = "https://open-images-dataset.s3.amazonaws.com/{subset}/{iid}.jpg"
CLASSES = ["powerbank", "router", "ups", "battery_12v"]
KYIV = timezone(timedelta(hours=2))


def cmd_meta(a) -> int:
    cfg = json.loads(CLASS_MAP.read_text(encoding="utf-8"))
    lab2cls = {lab: c for c in CLASSES for lab in cfg["classes"][c]["labels"]}
    people = set(cfg["exclude_people"])
    labels = defaultdict(set)
    subset = {}
    with (META / "hil_filtered.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            labels[r["ImageID"]].add(r["LabelName"])
            subset[r["ImageID"]] = r["Subset"]
    with (META / "boxes_filtered.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["LabelName"] in people:
                labels[r["ImageID"]].add(r["LabelName"])
    want = {}
    for iid, ls in labels.items():
        if ls & people:
            continue
        cls = {lab2cls[l] for l in ls if l in lab2cls}
        if len(cls) == 1:
            want[iid] = (next(iter(cls)), sorted(l for l in ls if l in lab2cls))
    print(f"image-level candidates without people: {len(want)}", flush=True)
    rows = []
    for url in (VAL_META, TEST_META, ALL_META):
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=120) as resp:
            r = csv.reader(io.TextIOWrapper(resp, encoding="utf-8", newline=""))
            hdr = next(r)
            ix = {h: i for i, h in enumerate(hdr)}
            for row in r:
                iid = row[ix["ImageID"]]
                if iid in want:
                    c, labs = want.pop(iid)
                    rows.append({
                        "class": c, "ImageID": iid, "Subset": row[ix["Subset"]] if "Subset" in ix else subset[iid],
                        "labels": "|".join(labs), "License": row[ix["License"]], "Author": row[ix["Author"]],
                        "AuthorProfileURL": row[ix["AuthorProfileURL"]],
                        "OriginalLandingURL": row[ix["OriginalLandingURL"]], "Rotation": row[ix["Rotation"]],
                    })
        print(f"after {url.rsplit('/', 1)[-1]}: matched {len(rows)}, left {len(want)}", flush=True)
        time.sleep(3)
    out = META / "il_selection.csv"
    with out.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {out} ({len(rows)})")
    return 0


def cmd_download(a) -> int:
    with (META / "il_selection.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for i, r in enumerate(rows):
        if "creativecommons.org/licenses/by/2.0" not in r["License"]:
            continue
        dst = RAW / r["class"] / f"{r['ImageID']}.jpg"
        if dst.exists():
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        sub = r["Subset"] if r["Subset"] in ("train", "validation", "test") else "train"
        try:
            req = urllib.request.Request(S3.format(subset=sub, iid=r["ImageID"]), headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as resp:
                dst.write_bytes(resp.read())
        except Exception as e:  # noqa: BLE001
            print(f"fail {r['ImageID']}: {e}", flush=True)
        time.sleep(a.delay)
    print("done")
    return 0


def cmd_process(a) -> int:
    import imagehash
    from PIL import Image, ImageOps
    now = datetime.now(KYIV).isoformat(timespec="seconds")
    with (META / "il_selection.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    out_rows = []
    for r in rows:
        src = RAW / r["class"] / f"{r['ImageID']}.jpg"
        if not src.exists() or (r["Rotation"] or "0").strip() not in ("0", "0.0"):
            continue
        im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
        if min(im.size) < 160:
            continue
        im.thumbnail((1024, 1024))
        dst = PROC / r["class"] / f"oi_{r['ImageID']}_il.jpg"
        dst.parent.mkdir(parents=True, exist_ok=True)
        im.save(dst, "JPEG", quality=90)
        author = r["AuthorProfileURL"] or r["Author"]
        out_rows.append({
            "file": dst.relative_to(ROOT).as_posix(), "source_url": r["OriginalLandingURL"],
            "license": "CC-BY-2.0", "author": r["Author"], "collected_at": now, "class": r["class"],
            "annotation_file": "", "split": "", "is_synthetic": "0",
            "notes": f"source=openimages-v7-imagelevel;oi_id={r['ImageID']};oi_labels={r['labels']};"
                     f"phash={imagehash.phash(im)};needs_review=1",
            "group": "oi-author:" + hashlib.sha1(author.encode("utf-8")).hexdigest()[:12],
        })
    out = META / "il_processed.csv"
    with out.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(out_rows)
    print(f"wrote {out} ({len(out_rows)})")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("meta")
    d = sub.add_parser("download")
    d.add_argument("--delay", type=float, default=3.0)
    sub.add_parser("process")
    a = ap.parse_args()
    return {"meta": cmd_meta, "download": cmd_download, "process": cmd_process}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
