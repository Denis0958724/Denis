"""Evaluate the schedule image parser on real images (D3) against ground truth.

Ground truth sources, in order of preference:
1. ml/datasets/schedule_images/labels/<file stem>.json (data agent, contract D3: cells per queue);
2. the operator's own text published together with the image (`paired_text` in the sidecar json,
   Lviv): an independent source, so this is a true test of reading the picture.
Images flagged `excluded` in the manifest (D-013) are skipped.

Metrics: share of correct 30-minute cells, share of queues read without a single error, share of
images where a table was found. Also run on degraded copies (JPEG, downscale, simulated phone
photo of a screen) to measure robustness, reported separately.

Usage (from ml/): ../ml/.venv/Scripts/python.exe eval_schedule_parser.py [--degrade] [--limit N]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

from common import aug
from common.utils import ROOT
from schedparse.text import intervals_to_slots

RAW = ROOT / "data" / "schedule_images" / "raw"
LABELS = ROOT / "ml" / "datasets" / "schedule_images" / "labels"
MANIFEST = ROOT / "ml" / "datasets" / "schedule_images" / "manifest.csv"

LOE_LINE = re.compile(r"Група\s+(\d+\.\d)\.\s*(.*?)</p>", re.S)
LOE_IV = re.compile(r"з\s*(\d{1,2}):(\d{2})\s*до\s*(\d{1,2}):(\d{2})")


def gt_from_loe(paired_text: str) -> dict[str, list[str]] | None:
    out = {}
    for q, rest in LOE_LINE.findall(paired_text):
        ivs = []
        for h1, m1, h2, m2 in LOE_IV.findall(rest):
            a, b = int(h1) * 60 + int(m1), int(h2) * 60 + int(m2)
            if b == 0:
                b = 1440
            ivs.append((a, b))
        if "немає" in rest and not ivs:
            return None  # unparseable sentence: do not guess the truth
        out[q] = intervals_to_slots(ivs)
    return out or None


def excluded_files() -> set[str]:
    if not MANIFEST.exists():
        return set()
    with open(MANIFEST, encoding="utf-8") as f:
        return {Path(r["file"]).name for r in csv.DictReader(f) if "exclu" in (r.get("notes", "") + r.get("split", "")).lower()}


def load_gt(img_path: Path, side: dict) -> tuple[dict[str, list[str]] | None, str]:
    lab = LABELS / (img_path.stem + ".json")
    if lab.exists():
        d = json.loads(lab.read_text(encoding="utf-8"))
        cells = d.get("cells") or {}
        if d.get("slot_minutes", 30) == 30 and cells:
            return {q: v for q, v in cells.items() if q not in d.get("unreadable", [])}, d.get("label_method", "label")
    if side.get("paired_text"):
        return gt_from_loe(side["paired_text"]), "operator_text"
    return None, "none"


def degrade(img: np.ndarray, kind: str, rng: np.random.Generator) -> np.ndarray:
    if kind == "jpeg60":
        return aug.jpeg(img, rng, 60, 60)
    if kind == "half":
        h, w = img.shape[:2]
        small = cv2.resize(img, (w // 2, h // 2), interpolation=cv2.INTER_AREA)
        return aug.jpeg(small, rng, 80, 80)
    if kind == "photo":
        h, w = img.shape[:2]
        s = 1400 / max(h, w)
        img = cv2.resize(img, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA) if s < 1 else img
        pad = int(0.04 * max(img.shape[:2]))
        img = cv2.copyMakeBorder(img, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=(30, 30, 30))
        out, _ = aug.rand_perspective(img, rng, 0.03, (30, 30, 30))
        out = aug.moire(out, rng, 0.06)
        out = aug.color_jitter(out, rng, 0.15, 0.15, 0.15, 0.04)
        out = aug.gaussian_blur(out, rng, 0.8)
        return aug.jpeg(out, rng, 70, 85)
    return img


def main() -> None:
    from schedparse.parse import parse_image
    ap = argparse.ArgumentParser()
    ap.add_argument("--degrade", default="none", choices=["none", "jpeg60", "half", "photo"])
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--providers", default="")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    rng = np.random.default_rng(0)
    skip = excluded_files()
    per = defaultdict(lambda: {"images": 0, "found": 0, "cells": 0, "cells_ok": 0, "queues": 0, "queues_ok": 0, "no_gt": 0})
    rows = []
    provs = [p for p in a.providers.split(",") if p]
    for side_path in sorted(RAW.glob("*/*.json")):
        prov = side_path.parent.name
        if provs and prov not in provs:
            continue
        side = json.loads(side_path.read_text(encoding="utf-8"))
        img_path = side_path.with_name(side.get("file_name", side_path.stem + ".png"))
        if not img_path.exists() or img_path.name in skip:
            continue
        gt, method = load_gt(img_path, side)
        p = per[prov]
        if gt is None:
            p["no_gt"] += 1
            continue
        if a.limit and p["images"] >= a.limit:
            continue
        img = cv2.cvtColor(cv2.imdecode(np.fromfile(str(img_path), np.uint8), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
        img = degrade(img, a.degrade, rng)
        res = parse_image(img)
        p["images"] += 1
        p["found"] += int(bool(res.queues))
        for q, truth in gt.items():
            pred = res.queues.get(q)
            p["queues"] += 1
            p["cells"] += len(truth)
            if pred is None:
                continue
            ok = sum(x == y for x, y in zip(pred, truth))
            p["cells_ok"] += ok
            p["queues_ok"] += int(ok == len(truth))
        rows.append({"file": img_path.name, "provider": prov, "gt": method, "layout": res.layout,
                     "found": bool(res.queues), "notes": ";".join(res.notes)})
    total = {k: sum(p[k] for p in per.values()) for k in ("images", "found", "cells", "cells_ok", "queues", "queues_ok", "no_gt")}
    report = {"degrade": a.degrade, "total": total, "per_provider": dict(per)}
    for name, p in list(per.items()) + [("ALL", total)]:
        if p["images"]:
            print(f"{name:24s} images={p['images']:4d} found={p['found'] / p['images']:.3f} "
                  f"cell_acc={p['cells_ok'] / max(1, p['cells']):.4f} queue_exact={p['queues_ok'] / max(1, p['queues']):.4f} no_gt={p['no_gt']}")
        elif p["no_gt"]:
            print(f"{name:24s} no ground truth yet: {p['no_gt']} images")
    if a.out:
        Path(a.out).write_text(json.dumps({"report": report, "rows": rows}, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
