"""Denis's own photos -> D1 (device_type) source table and D2 (charge_led, charge_display) test rows.

Input:  data/own_photos/<shoot>/<class-prefix>_<model>_<charge>_<nn>.jpg   (one folder per shoot, see NEEDS_DENIS N-06)
        class prefix: powerbank, station, laptop, phone, tablet, router, ups, lamp, battery12v, other
        ml/datasets/device_type/own_charge_labels.json   charge labels made by eye (D2 only, optional per file)
Output: data/device_type/processed/own/<class>/<shoot>__<stem>.jpg   (EXIF removed, long side <= 1024)
        data/_meta/own_photos/processed.csv                         (D1 rows, read by build_manifest.py)
        with --write-d2: ml/datasets/<charge_led|charge_display>/annotations/own_*.json, manifest_own.csv,
        and the same rows at the end of manifest.csv (split=test)

Rules: own photos are never used for training (DATA_CONTRACT: test first). A face (YuNet >= 0.7) rejects the photo.
D2 crops are cut from the processed copy, so the bounding boxes in own_charge_labels.json are in processed pixels.

Usage: ml/.venv/Scripts/python.exe -I ml/datasets/device_type/scripts/own_photos.py [--write-d2]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import imagehash
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "ml" / "datasets" / "_tools"))
from faces import max_face_score  # noqa: E402

SRC = ROOT / "data" / "own_photos"
OUT = ROOT / "data" / "device_type" / "processed" / "own"
META = ROOT / "data" / "_meta" / "own_photos"
LABELS = ROOT / "ml" / "datasets" / "device_type" / "own_charge_labels.json"
COLS = ["file", "source_url", "license", "author", "collected_at", "class", "annotation_file", "split",
        "is_synthetic", "notes", "group"]
PREFIX = {"powerbank": "powerbank", "station": "power_station", "laptop": "laptop", "phone": "smartphone",
          "smartphone": "smartphone", "tablet": "tablet", "router": "router", "ups": "ups",
          "lamp": "rechargeable_lamp", "battery12v": "battery_12v", "other": "other"}
KYIV = timezone(timedelta(hours=2))


def process() -> list[dict]:
    rows, skipped = [], []
    for p in sorted(SRC.glob("*/*.jpg")) + sorted(SRC.glob("*/*.jpeg")) + sorted(SRC.glob("*/*.png")):
        shoot = p.parent.name
        cls = PREFIX.get(p.stem.split("_")[0].lower())
        if cls is None:
            skipped.append((p.name, "unknown class prefix"))
            continue
        im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")  # a new image: no EXIF, no GPS
        im.thumbnail((1024, 1024), Image.LANCZOS)
        if max_face_score(im) >= 0.7:
            skipped.append((p.name, "face"))
            continue
        dst = OUT / cls / f"{shoot}__{p.stem}.jpg"
        dst.parent.mkdir(parents=True, exist_ok=True)
        im.save(dst, "JPEG", quality=92)
        mtime = datetime.fromtimestamp(p.stat().st_mtime, KYIV).isoformat(timespec="seconds")
        rows.append({
            "file": dst.relative_to(ROOT).as_posix(), "source_url": "", "license": "own-denis",
            "author": "Denis (participant)", "collected_at": mtime, "class": cls, "annotation_file": "",
            "split": "", "is_synthetic": "0",
            "notes": f"source=own-photo;shoot={shoot};orig={p.name};phash={imagehash.phash(im)}",
            "group": "own:" + shoot,
        })
    META.mkdir(parents=True, exist_ok=True)
    with (META / "processed.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"D1 own rows: {len(rows)}; skipped: {skipped}")
    return rows


def d2_rows(rows: list[dict]) -> dict[str, list[dict]]:
    """Charge labels by eye -> annotation JSON files and D2 manifest rows (split=test, real only)."""
    labels = json.loads(LABELS.read_text(encoding="utf-8")) if LABELS.exists() else {}
    by_orig = {r["notes"].split("orig=")[1].split(";")[0]: r for r in rows}
    out: dict[str, list[dict]] = {"charge_led": [], "charge_display": []}
    for orig, lab in labels.items():
        if orig.startswith("_"):
            continue
        r = by_orig.get(orig)
        if r is None:
            print(f"label for missing photo {orig}, skipped")
            continue
        ds = lab["dataset"]
        # boxes are marked on the original photo; scale them to the processed copy that source_image points to
        with Image.open(SRC / r["notes"].split("shoot=")[1].split(";")[0] / orig) as o:
            ow = ImageOps.exif_transpose(o).size[0]
        with Image.open(ROOT / r["file"]) as q:
            k = q.size[0] / ow
        ann = {key: v for key, v in lab.items() if key != "dataset"}
        for key in ("strip_bbox", "display_bbox"):
            if key in ann:
                ann[key] = [round(v * k) for v in ann[key]]
        for seg in ann.get("segments", []):
            seg["bbox"] = [round(v * k) for v in seg["bbox"]]
        ann["device_class"] = r["class"]
        ann["source_image"] = r["file"]
        ann["annotator"] = "vision:claude-d7n4"
        stem = Path(r["file"]).stem
        ann_path = ROOT / "ml" / "datasets" / ds / "annotations" / f"own_{stem}.json"
        ann_path.write_text(json.dumps(ann, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if ds == "charge_led":
            cls = f"{lab['n_lit']}of{lab['n_segments']}"
            extra = (f"n_segments={lab['n_segments']};n_lit={lab['n_lit']};layout={lab['layout']};"
                     f"led_color={lab['led_color']}")
        else:
            cls = lab["text"]
            extra = f"text={lab['text']};display_type={lab['display_type']}"
        out[ds].append({
            **{c: r[c] for c in COLS}, "class": cls, "split": "test",
            "annotation_file": ann_path.relative_to(ROOT).as_posix(),
            "notes": f"source=own-photo;device_class={r['class']};{extra};annotator=vision:claude-d7n4",
        })
    return out


def write_d2(out: dict[str, list[dict]]) -> None:
    """Write ml/datasets/<ds>/manifest_own.csv (build_d2_manifests.py merges manifest_*.csv, so a rebuild keeps
    these rows) and replace the own-photo rows at the end of manifest.csv (other rows stay byte for byte)."""
    for ds, new in out.items():
        with (ROOT / "ml" / "datasets" / ds / "manifest_own.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLS, lineterminator="\n")
            w.writeheader()
            w.writerows(new)
        m = ROOT / "ml" / "datasets" / ds / "manifest.csv"
        with m.open(encoding="utf-8", newline="") as f:
            old = list(csv.DictReader(f))
        keep = [r for r in old if not r["notes"].startswith("source=own-photo")]
        with m.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLS, lineterminator="\n")
            w.writeheader()
            w.writerows(keep + new)
        print(f"{ds}: {len(keep)} rows kept, {len(new)} own rows written")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--write-d2", action="store_true", help="also write D2 annotations and manifest rows")
    args = ap.parse_args()
    rows = process()
    out = d2_rows(rows)
    print({k: len(v) for k, v in out.items()})
    if args.write_d2:
        write_d2(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
