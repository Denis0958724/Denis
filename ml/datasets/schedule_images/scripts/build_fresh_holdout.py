"""T-096: build ml/datasets/schedule_images/manifest_fresh.csv, the D3-fresh holdout.

Images in data/schedule_images/fresh (fetched with D3_RAW=data/schedule_images/fresh, never in D3: the store skips
any byte-identical image or source URL already in data/schedule_images/raw), labels in annotations_fresh/. Every row
is split=test. A row whose schedule day (group = provider + date) also has an image in D3 is marked
"excluded_same_day_as_d3" in notes and is not scored (eval_schedule_parser skips notes containing "exclu"): another
version of the same day was seen when the parser and its mode were tuned on D3 train and val.

Fetch (same sources and rules as D3, cache bypassed only for list pages):
    D3_RAW=data/schedule_images/fresh  fetch_voe.py --since 2026-12-04 --max 20 ;
    fetch_zakarpattia.py --since 2026-12-04 --max 20 ; fetch_loe.py --since 2026-12-04 --refresh-list ;
    fetch_sumy.py --since 2026-12-04 --max 15 --max-pages 3 --refresh-list ;
    fetch_chernihiv.py --since 2026-12-04 --max 15 --max-pages 3 --refresh-list ; fetch_hoe.py --max 10
Labels (D3_RAW and D3_ANN=ml/datasets/schedule_images/annotations_fresh): pair_labels_loe.py, annotate_volyn.py
--overlay, annotate_grid.py --provider zakarpattiaoblenergo|khmelnytskoblenergo --overlay, intervals_to_label.py
ml/datasets/schedule_images/reading_fresh/manual_d7n4.jsonl; every automatic label checked on its overlay by eye.

Usage: ml/.venv/Scripts/python.exe -I ml/datasets/schedule_images/scripts/build_fresh_holdout.py
"""
from __future__ import annotations

import csv
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
FRESH = "ml/datasets/schedule_images/manifest_fresh.csv"
MAIN = ROOT / "ml" / "datasets" / "schedule_images" / "manifest.csv"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    env = dict(os.environ, D3_RAW="data/schedule_images/fresh", D3_ANN="ml/datasets/schedule_images/annotations_fresh",
               D3_MANIFEST=FRESH, D3_FORCE_SPLIT="test", PYTHONIOENCODING="utf-8")
    subprocess.run([sys.executable, "-I", str(HERE / "build_manifest.py")], env=env, check=True)
    with MAIN.open(encoding="utf-8") as f:
        d3_groups = {r["group"] for r in csv.DictReader(f)}
    p = ROOT / FRESH
    with p.open(encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f)
        cols, rows = rd.fieldnames, list(rd)
    n_ex = 0
    for r in rows:
        r["notes"] = r["notes"] + ";holdout=fresh-2026-12-05"
        if r["group"] in d3_groups:
            r["notes"] += ";excluded_same_day_as_d3"
            n_ex += 1
    with p.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    print(f"{FRESH}: {len(rows)} rows, {n_ex} excluded (same schedule day as a D3 image), {len(rows) - n_ex} scored")
    return 0


if __name__ == "__main__":
    sys.exit(main())
