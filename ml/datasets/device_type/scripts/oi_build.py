"""Build the Open Images part of D1 (device_type): select boxes, download images, crop.

Steps (run from project root with ml/.venv/Scripts/python.exe -I):
    oi_build.py select   --per-class 150     -> data/_meta/openimages/selection.csv
    oi_build.py download --delay 3.0          -> data/device_type/raw/openimages/<ImageID>.jpg
    oi_build.py process                       -> data/device_type/processed/openimages/<class>/oi_<ImageID>_<k>.jpg
                                                 + data/_meta/openimages/processed.csv

Inputs come from oi_fetch_labels.py and oi_fetch_boxes.py (data/_meta/openimages/).
Rules (ml/DATA_CONTRACT.md): crop by box with 15 % margin, long side <= 1024, short side >= 160,
no people (human-verified labels and boxes of people, plus the YuNet face detector on the crop),
license and author per image from Open Images metadata.
"""
import argparse
import csv
import hashlib
import json
import sys
import time
import urllib.request
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
META = ROOT / "data" / "_meta" / "openimages"
RAW = ROOT / "data" / "device_type" / "raw" / "openimages"
PROC = ROOT / "data" / "device_type" / "processed" / "openimages"
CLASS_MAP = ROOT / "ml" / "datasets" / "device_type" / "oi_class_map.json"
UA = "SvitloPlanerData/0.1 (student hackathon project; dataset research)"
S3 = "https://open-images-dataset.s3.amazonaws.com/{subset}/{iid}.jpg"
KYIV = timezone(timedelta(hours=2))

MIN_BOX_SIDE = 0.20  # normalized, before margin
MARGIN = 0.15
MAX_PER_AUTHOR = 3   # per class, for diversity
FACE_REJECT = 0.7    # YuNet score; any face at or above it rejects the crop


def load_cfg():
    cfg = json.loads(CLASS_MAP.read_text(encoding="utf-8"))
    lab2cls, lab2name = {}, {}
    for c, v in cfg["classes"].items():
        for lab, name in v["labels"].items():
            lab2cls[lab] = c
            lab2name[lab] = name
    return cfg, lab2cls, lab2name, set(cfg["exclude_people"].keys())


def h(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()


def cmd_select(args) -> int:
    _cfg, lab2cls, lab2name, people = load_cfg()
    overrides = {}
    for kv in filter(None, (args.per_class_map or "").split(",")):
        k, v = kv.split("=")
        overrides[k.strip()] = int(v)
    people_imgs: set[str] = set()
    with (META / "hil_filtered.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["LabelName"] in people:
                people_imgs.add(r["ImageID"])
    boxes = defaultdict(list)
    with (META / "boxes_filtered.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["LabelName"] in people:
                people_imgs.add(r["ImageID"])
            elif r["LabelName"] in lab2cls:
                boxes[r["ImageID"]].append(r)
    meta = {}
    with (META / "images_meta.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            meta[r["ImageID"]] = r

    # candidate = (class, image, best box) ; one crop per class per image
    cands = defaultdict(list)
    for iid, bl in boxes.items():
        if iid in people_imgs or iid not in meta:
            continue
        lic = meta[iid]["License"]
        if "creativecommons.org/licenses/by/2.0" not in lic:
            continue
        if (meta[iid]["Rotation"] or "0").strip() not in ("0", "0.0"):
            continue  # rotated originals are skipped to avoid box/orientation mismatches
        by_cls = defaultdict(list)
        for b in bl:
            if b["IsGroupOf"] == "1" or b["IsDepiction"] == "1":
                continue
            w = float(b["XMax"]) - float(b["XMin"])
            hh = float(b["YMax"]) - float(b["YMin"])
            if w < MIN_BOX_SIDE or hh < MIN_BOX_SIDE:
                continue
            by_cls[lab2cls[b["LabelName"]]].append((w * hh, b))
        for c, lst in by_cls.items():
            lst.sort(key=lambda t: -t[0])
            cands[c].append((iid, lst[0][1]))

    out = META / "selection.csv"
    rows = []
    for c in sorted(cands):
        lst = sorted(cands[c], key=lambda t: h("sel:" + t[0]))
        # balance sub-labels inside a class (for example Book vs Remote control in "other")
        by_lab = defaultdict(list)
        for iid, b in lst:
            by_lab[b["LabelName"]].append((iid, b))
        per_author = defaultdict(int)
        picked = []
        queues = [by_lab[k] for k in sorted(by_lab)]
        pos = [0] * len(queues)
        # the order is fixed by sha1, so a larger quota only appends images: earlier picks never change
        quota = overrides.get(c, args.per_class)
        while len(picked) < quota and any(pos[i] < len(q) for i, q in enumerate(queues)):
            for i, q in enumerate(queues):
                while pos[i] < len(q):
                    iid, b = q[pos[i]]
                    pos[i] += 1
                    a = meta[iid]["AuthorProfileURL"] or meta[iid]["Author"]
                    if per_author[a] >= MAX_PER_AUTHOR:
                        continue
                    per_author[a] += 1
                    picked.append((iid, b))
                    break
                if len(picked) >= quota:
                    break
        for iid, b in picked:
            m = meta[iid]
            rows.append({
                "class": c, "ImageID": iid, "Subset": m["Subset"], "LabelName": b["LabelName"],
                "label_name": lab2name[b["LabelName"]],
                "XMin": b["XMin"], "XMax": b["XMax"], "YMin": b["YMin"], "YMax": b["YMax"],
                "Rotation": m["Rotation"], "License": m["License"], "Author": m["Author"],
                "AuthorProfileURL": m["AuthorProfileURL"], "OriginalLandingURL": m["OriginalLandingURL"],
                "OriginalURL": m["OriginalURL"],
            })
        print(f"{c:18s} candidates={len(cands[c]):6d} picked={len(picked)}")
    with out.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {out} ({len(rows)} rows, {len({r['ImageID'] for r in rows})} images)")
    return 0


def cmd_download(args) -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    seen = set()
    todo = []
    with (META / "selection.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["ImageID"] in seen:
                continue
            seen.add(r["ImageID"])
            if not (RAW / f"{r['ImageID']}.jpg").exists():
                todo.append(r)
    print(f"to download: {len(todo)} (already have {len(seen) - len(todo)})", flush=True)
    fails = 0
    for i, r in enumerate(todo):
        url = S3.format(subset=r["Subset"], iid=r["ImageID"])
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = resp.read()
            tmp = RAW / f"{r['ImageID']}.jpg.part"
            tmp.write_bytes(data)
            tmp.replace(RAW / f"{r['ImageID']}.jpg")
        except Exception as e:  # noqa: BLE001 - log and continue, rerun resumes
            fails += 1
            print(f"fail {r['ImageID']}: {e}", flush=True)
        if (i + 1) % 50 == 0:
            print(f"{i + 1}/{len(todo)} done, fails={fails}", flush=True)
        time.sleep(args.delay)
    print(f"download finished, fails={fails}")
    return 0


def cmd_process(args) -> int:
    import imagehash
    from PIL import Image, ImageOps

    sys.path.insert(0, str(ROOT / "ml" / "datasets" / "_tools"))
    from faces import max_face_score  # noqa: E402

    PROC.mkdir(parents=True, exist_ok=True)
    out_rows, drops = [], defaultdict(int)
    now = datetime.now(KYIV).isoformat(timespec="seconds")
    old_at = {}  # keep collected_at of crops made earlier, so a re-run only adds rows to the manifest
    if (META / "processed.csv").exists():
        with (META / "processed.csv").open(encoding="utf-8") as f:
            old_at = {r["file"]: r["collected_at"] for r in csv.DictReader(f)}
    with (META / "selection.csv").open(encoding="utf-8") as f:
        sel = list(csv.DictReader(f))
    for r in sel:
        src = RAW / f"{r['ImageID']}.jpg"
        if not src.exists():
            drops["not_downloaded"] += 1
            continue
        im = Image.open(src)
        im = ImageOps.exif_transpose(im).convert("RGB")
        W, H = im.size
        x0, x1 = float(r["XMin"]) * W, float(r["XMax"]) * W
        y0, y1 = float(r["YMin"]) * H, float(r["YMax"]) * H
        mw, mh = (x1 - x0) * MARGIN, (y1 - y0) * MARGIN
        box = (max(0, int(x0 - mw)), max(0, int(y0 - mh)), min(W, int(x1 + mw)), min(H, int(y1 + mh)))
        crop = im.crop(box)
        if min(crop.size) < 160:
            drops["too_small"] += 1
            continue
        if max(crop.size) > 1024:
            crop.thumbnail((1024, 1024), Image.LANCZOS)
        face = max_face_score(crop)
        if face >= FACE_REJECT:
            drops["face_detected"] += 1
            continue
        dst_dir = PROC / r["class"]
        dst_dir.mkdir(parents=True, exist_ok=True)
        dst = dst_dir / f"oi_{r['ImageID']}_0.jpg"
        crop.save(dst, "JPEG", quality=90)
        author = r["AuthorProfileURL"] or r["Author"]
        out_rows.append({
            "file": dst.relative_to(ROOT).as_posix(),
            "source_url": r["OriginalLandingURL"] or r["OriginalURL"],
            "license": "CC-BY-2.0",
            "author": r["Author"],
            "collected_at": old_at.get(dst.relative_to(ROOT).as_posix(), now),
            "class": r["class"],
            "annotation_file": "",
            "split": "",
            "is_synthetic": "0",
            "notes": f"source=openimages-v7;oi_id={r['ImageID']};oi_label={r['label_name']};"
                     f"bbox={box[0]},{box[1]},{box[2] - box[0]},{box[3] - box[1]};"
                     f"phash={imagehash.phash(crop)}",
            "group": "oi-author:" + h(author)[:12],
        })
    out = META / "processed.csv"
    with out.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(out_rows)
    per = defaultdict(int)
    for r in out_rows:
        per[r["class"]] += 1
    print("kept per class:", dict(per))
    print("dropped:", dict(drops))
    print(f"wrote {out}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("select")
    s.add_argument("--per-class", type=int, default=150)
    s.add_argument("--per-class-map", default="", help="per-class quota overrides, e.g. smartphone=400,tablet=400")
    d = sub.add_parser("download")
    d.add_argument("--delay", type=float, default=3.0)
    sub.add_parser("process")
    args = ap.parse_args()
    return {"select": cmd_select, "download": cmd_download, "process": cmd_process}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
