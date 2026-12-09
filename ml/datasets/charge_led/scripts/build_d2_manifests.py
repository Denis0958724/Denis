"""Build manifests for D2a (charge_led) and D2b (charge_display) from per-image annotation JSONs.

Real photos only (Wikimedia Commons, licenses checked per file by wm_collect.py). Real data for D2 is scarce,
so every real image goes to `test`, except images flagged in REVIEW_TO_VAL (suspected studio retouching),
which go to `val`. Synthetic data is produced by ml-vision in ml/synth/ and has its own manifests.

Also merges other workers' manifests in the same folder (manifest_*.csv, same columns) into manifest.csv.

Usage: ml/.venv/Scripts/python.exe -I ml/datasets/charge_led/scripts/build_d2_manifests.py
"""
import csv
import hashlib
import json
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
COMMONS_META = ROOT / "data" / "_meta" / "commons" / "candidates.csv"
COLS = ["file", "source_url", "license", "author", "collected_at", "class", "annotation_file", "split",
        "is_synthetic", "notes", "group"]
# product shots where the glow or the digits may have been edited in (annotator's note): not used as test
REVIEW_TO_VAL = {"wm_16497052", "wm_82442289"}
KYIV = timezone(timedelta(hours=2))


def load_commons() -> dict:
    meta = {}
    if COMMONS_META.exists():
        with COMMONS_META.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                meta[Path(r["file"]).stem] = r
    return meta


def build(ds: str, meta: dict) -> None:
    base = ROOT / "ml" / "datasets" / ds
    rows = []
    for ann in sorted((base / "annotations").glob("wm_*.json")):
        a = json.loads(ann.read_text(encoding="utf-8"))
        stem = ann.stem
        m = meta.get(stem)
        if m is None:
            print(f"{ds}: no Commons metadata for {stem}, skipped")
            continue
        author = m["author"] or "unknown"
        group = "wm-author:" + hashlib.sha1(author.encode("utf-8")).hexdigest()[:12]
        if ds == "charge_led":
            cls = f"{a['n_lit']}of{a['n_segments']}"
            extra = f"n_segments={a['n_segments']};n_lit={a['n_lit']};layout={a.get('layout')};led_color={a.get('led_color')}"
        else:
            cls = a["text"]
            extra = f"text={a['text']};display_type={a.get('display_type')}"
        rows.append({
            "file": a["source_image"], "source_url": m["source_url"], "license": m["license"], "author": author,
            "collected_at": m["collected_at"], "class": cls,
            "annotation_file": ann.relative_to(ROOT).as_posix(),
            "split": "val" if stem in REVIEW_TO_VAL else "test", "is_synthetic": "0",
            "notes": f"source=wikimedia-commons;device_class={a.get('device_class')};{extra};annotator={a.get('annotator')}"
                     + (";suspected_retouch=1" if stem in REVIEW_TO_VAL else ""),
            "group": group,
        })
    for other in sorted(base.glob("manifest_*.csv")):
        with other.open(encoding="utf-8") as f:
            rows += [{c: r.get(c, "") for c in COLS} for r in csv.DictReader(f)]
    out = base / "manifest.csv"
    with out.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{ds}: {len(rows)} rows -> {out.relative_to(ROOT)}; splits {dict(Counter(r['split'] for r in rows))}; "
          f"licenses {dict(Counter(r['license'] for r in rows))}")


def main() -> int:
    meta = load_commons()
    for ds in ("charge_led", "charge_display"):
        build(ds, meta)
    return 0


if __name__ == "__main__":
    sys.exit(main())
