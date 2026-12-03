"""T-068: build the LOCAL train-only manifest of web images (unknown license) and a combined manifest for training.

Inputs (all under data/, git-ignored):
    data/_meta/web/processed.csv   (process_web.py)
    data/_meta/web/review.csv      (visual review: file,decision,new_class,reviewer,reason; decision keep|reject|relabel)
    data/images/web/manifest.csv   (original source list with page URLs)
Outputs (git-ignored, never commit them):
    data/_meta/web/train_only.csv                 web rows only, every row split=train
    data/device_type/manifest_train_plus_web.csv  ml/datasets/device_type/manifest.csv + web rows (train only)

Rules (Denis, 2026-12-03 21:15): train only, never val/test, never published. license=unknown-web,
notes contain train_only=1. Rows without a keep/relabel decision are not used. Web rows within pHash distance 10
of any current val/test image of D1 or D2 are dropped on every build (val/test grow when new photos arrive).

Usage: ml/.venv/Scripts/python.exe -I ml/datasets/web_train_only/scripts/build_web_manifest.py
"""
from __future__ import annotations

import csv
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

import imagehash
import numpy as np
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[4]
META = ROOT / "data" / "_meta" / "web"
COLS = ["file", "source_url", "license", "author", "collected_at", "class", "annotation_file", "split",
        "is_synthetic", "notes", "group"]
CLASSES = ["powerbank", "power_station", "laptop", "smartphone", "tablet", "router", "ups",
           "rechargeable_lamp", "battery_12v", "other"]


def hamming_min(h: int, arr: np.ndarray) -> int:
    x = np.bitwise_xor(arr, np.uint64(h))
    return int(np.unpackbits(x.view(np.uint8).reshape(-1, 8), axis=1).sum(axis=1).min())


def eval_hashes() -> np.ndarray:
    """pHash of every val/test image of D1 (device_type) and D2 (charge_led, charge_display), current manifests."""
    hs = []
    for ds in ("device_type", "charge_led", "charge_display"):
        m = ROOT / "ml" / "datasets" / ds / "manifest.csv"
        if not m.exists():
            continue
        with m.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["split"] not in ("val", "test"):
                    continue
                ph = next((kv[6:] for kv in r["notes"].split(";") if kv.startswith("phash=")), None)
                if ph is None and (ROOT / r["file"]).exists():
                    ph = str(imagehash.phash(ImageOps.exif_transpose(Image.open(ROOT / r["file"])).convert("RGB")))
                if ph:
                    hs.append(int(ph, 16))
    return np.array(hs, dtype=np.uint64)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    with (META / "processed.csv").open(encoding="utf-8") as f:
        proc = list(csv.DictReader(f))
    review = {}
    rp = META / "review.csv"
    if rp.exists():
        with rp.open(encoding="utf-8") as f:
            review = {r["file"]: r for r in csv.DictReader(f)}
    with (ROOT / "data" / "images" / "web" / "manifest.csv").open(encoding="utf-8") as f:
        src = {r["file"]: r for r in csv.DictReader(f)}
    now = datetime.now(timezone(timedelta(hours=2))).isoformat(timespec="seconds")
    ev = eval_hashes()
    rows, drops = [], Counter()
    for r in proc:
        if ev.size and hamming_min(int(r["phash"], 16), ev) <= 10:
            # val/test of D1 and D2 grow over time (new photos): re-check on every build, not only in process_web.py
            drops["near_dup_of_val_test"] += 1
            continue
        rv = review.get(r["file"])
        if rv is None:
            drops["not_reviewed"] += 1
            continue
        if rv["decision"] == "reject":
            drops["rejected"] += 1
            continue
        cls = rv["new_class"] if rv["decision"] == "relabel" else r["class"]
        if cls not in CLASSES:
            drops["bad_class"] += 1
            continue
        s = src.get(r["src_file"], {})
        host = urlsplit(s.get("page_url", "")).netloc or "unknown"
        rows.append({
            "file": r["file"], "source_url": s.get("page_url", ""), "license": "unknown-web", "author": "",
            "collected_at": now, "class": cls, "annotation_file": "", "split": "train", "is_synthetic": "0",
            "notes": f"source=web-unknown-license;train_only=1;web_class={r['web_class']};d2_hint={r['d2_hint']};"
                     f"phash={r['phash']};clip_p_class={r['clip_p_class']};reviewed={rv['reviewer']}",
            "group": "web:" + host,
        })
    assert all(r["split"] == "train" for r in rows), "web rows must be train only"
    with (META / "train_only.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    with (ROOT / "ml" / "datasets" / "device_type" / "manifest.csv").open(encoding="utf-8") as f:
        public = list(csv.DictReader(f))
    combined = ROOT / "data" / "device_type" / "manifest_train_plus_web.csv"
    with combined.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS, lineterminator="\n")
        w.writeheader()
        w.writerows({c: r.get(c, "") for c in COLS} for r in public)
        w.writerows(rows)
    assert not any(r["license"] == "unknown-web" and r["split"] != "train" for r in public + rows)
    per = Counter(r["class"] for r in rows)
    print("web rows (train only):", dict(per), "total", len(rows))
    print("dropped:", dict(drops))
    base = Counter(r["class"] for r in public if r["split"] == "train")
    print("train per class, public + web:", {c: base[c] + per[c] for c in CLASSES})
    print(f"wrote {META / 'train_only.csv'} and {combined}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
