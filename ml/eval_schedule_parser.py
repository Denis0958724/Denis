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
from common.onnx_session import unfuse
from common.utils import ROOT
from schedparse.text import intervals_to_slots

RAW = ROOT / "data" / "schedule_images" / "raw"
ANNOTATIONS = ROOT / "ml" / "datasets" / "schedule_images" / "annotations"
MANIFEST = ROOT / "ml" / "datasets" / "schedule_images" / "manifest.csv"


def manifest_annotation_map() -> dict[str, Path]:
    """file name -> annotation path from manifest.csv column annotation_file (T-063 puts them in annotations/)."""
    out: dict[str, Path] = {}
    if not MANIFEST.exists():
        return out
    with open(MANIFEST, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            af = (r.get("annotation_file") or "").strip()
            if af:
                out[Path(r["file"]).name] = ROOT / af
    return out


def manifest_splits() -> dict[str, str]:
    """file name -> split (train/val/test) from manifest.csv; the split is by source group (D-011)."""
    out: dict[str, str] = {}
    if not MANIFEST.exists():
        return out
    with open(MANIFEST, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            s = (r.get("split") or "").strip()
            if s:
                out[Path(r["file"]).name] = s
    return out

LOE_LINE = re.compile(r"Група\s+(\d+\.\d)\.\s*(.*?)</p>", re.DOTALL)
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
        return {
            Path(r["file"]).name
            for r in csv.DictReader(f)
            if "exclu" in (r.get("notes", "") + r.get("split", "")).lower()
        }


def normalize_gt_cells(annotation: dict) -> dict[str, list[str]] | None:
    """Return ground truth as 48 half-hour slots; hourly labels are repeated twice."""
    cells = annotation.get("cells") or {}
    slot_minutes = annotation.get("slot_minutes", 30)
    expected = 1440 // slot_minutes if slot_minutes in (30, 60) else 0
    if not cells or any(len(states) != expected for states in cells.values()):
        return None
    unreadable = set(annotation.get("unreadable", []))
    out = {}
    for queue, states in cells.items():
        if queue in unreadable:
            continue
        out[queue] = states if slot_minutes == 30 else [state for state in states for _ in range(2)]
    return out or None


def load_gt(
    img_path: Path,
    side: dict,
    ann_map: dict[str, Path] | None = None,
) -> tuple[dict[str, list[str]] | None, str]:
    lab = (ann_map or {}).get(img_path.name) or ANNOTATIONS / (img_path.stem + ".json")
    if lab.exists():
        d = json.loads(lab.read_text(encoding="utf-8"))
        cells = normalize_gt_cells(d)
        if cells:
            return cells, d.get("label_method", "label")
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


def make_digits_reader(models_dir: Path | None = None, prefer: str | None = None):
    """CRNN digits reader over a list of RGB crops (ml/models/digits.onnx, T-033).

    models_dir/prefer let an eval point the reader at another models tree (T-080: the same eval
    against the table-tuned digits_tables.onnx without touching the shipped manifest entry).
    """
    models_dir = Path(models_dir) if models_dir else ROOT / "ml" / "models"
    try:
        import onnxruntime as ort
        from infer.runtime import ctc_greedy, letterbox
    except Exception:  # noqa: BLE001 - onnxruntime or the model file may be missing; text fallback degrades
        return None
    man = json.loads((models_dir / "manifest.json").read_text(encoding="utf-8"))
    # Table-tuned reader first (T-080), the display reader as the fallback for older manifests.
    names = [prefer] if prefer else ["digits_tables", "digits"]
    e = next((m for n in names for m in man["models"] if m["name"] == n), None)
    if e is None:
        return None
    # Unfused QDQ, as on the server (T-138): the measured numbers must not depend on the CPU (T-142).
    so = unfuse(ort.SessionOptions())
    so.intra_op_num_threads = 2
    sess = ort.InferenceSession(str(models_dir / e["file"]), so, providers=["CPUExecutionProvider"])
    _, _, h, w = e["input"]["shape"]
    charset = e["output"]["charset"]
    iname = e["input"]["name"]

    def reader(crops):
        import cv2
        import numpy as np
        batch = []
        for c in crops:
            g = letterbox(cv2.cvtColor(c, cv2.COLOR_RGB2GRAY), h, w)
            batch.append(((g.astype(np.float32) / 255 - 0.5) / 0.5)[None, None])
        if not batch:
            return []
        x = np.concatenate(batch, 0)
        logp = sess.run(None, {iname: x})[0]
        return [ctc_greedy(logp[i], charset) for i in range(x.shape[0])]

    return reader


def main() -> None:
    from schedparse.parse import parse_image
    ap = argparse.ArgumentParser()
    ap.add_argument("--degrade", default="none", choices=["none", "jpeg60", "half", "photo"])
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--providers", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--no-text", action="store_true", help="disable the CRNN text fallback")
    a = ap.parse_args()
    text_reader = None if a.no_text else make_digits_reader()
    rng = np.random.default_rng(0)
    skip = excluded_files()
    ann_map = manifest_annotation_map()
    splits = manifest_splits()
    per = defaultdict(
        lambda: {"images": 0, "found": 0, "cells": 0, "cells_ok": 0, "queues": 0, "queues_ok": 0, "no_gt": 0}
    )
    per_split = defaultdict(
        lambda: {"images": 0, "found": 0, "cells": 0, "cells_ok": 0, "queues": 0, "queues_ok": 0, "no_gt": 0}
    )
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
        gt, method = load_gt(img_path, side, ann_map)
        p = per[prov]
        split = splits.get(img_path.name, "unknown")
        ps = per_split[split]
        if gt is None:
            p["no_gt"] += 1
            ps["no_gt"] += 1
            continue
        if a.limit and p["images"] >= a.limit:
            continue
        img = cv2.cvtColor(cv2.imdecode(np.fromfile(str(img_path), np.uint8), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
        img = degrade(img, a.degrade, rng)
        res = parse_image(img, text_reader=text_reader)
        for t in (p, ps):
            t["images"] += 1
            t["found"] += int(bool(res.queues))
        for q, truth in gt.items():
            pred = res.queues.get(q)
            for t in (p, ps):
                t["queues"] += 1
                t["cells"] += len(truth)
            if pred is None:
                continue
            ok = sum(x == y for x, y in zip(pred, truth, strict=True))
            for t in (p, ps):
                t["cells_ok"] += ok
                t["queues_ok"] += int(ok == len(truth))
        rows.append(
            {
                "file": img_path.name,
                "provider": prov,
                "split": split,
                "gt": method,
                "layout": res.layout,
                "found": bool(res.queues),
                "notes": ";".join(res.notes),
            }
        )
    keys = ("images", "found", "cells", "cells_ok", "queues", "queues_ok", "no_gt")
    total = {k: sum(p[k] for p in per.values()) for k in keys}
    per_split_total = {k: sum(p[k] for p in per_split.values()) for k in keys}
    report = {"degrade": a.degrade, "total": total, "per_provider": dict(per), "per_split": dict(per_split)}
    for name, p in list(per.items()) + [("ALL", total)]:
        if p["images"]:
            print(
                f"{name:24s} images={p['images']:4d} found={p['found'] / p['images']:.3f} "
                f"cell_acc={p['cells_ok'] / max(1, p['cells']):.4f} "
                f"queue_exact={p['queues_ok'] / max(1, p['queues']):.4f} no_gt={p['no_gt']}"
            )
        elif p["no_gt"]:
            print(f"{name:24s} no ground truth yet: {p['no_gt']} images")
    for name, p in sorted(per_split.items()) + [("ALL", total)]:
        if p["images"]:
            print(
                f"split:{name:18s} images={p['images']:4d} found={p['found'] / p['images']:.3f} "
                f"cell_acc={p['cells_ok'] / max(1, p['cells']):.4f} "
                f"queue_exact={p['queues_ok'] / max(1, p['queues']):.4f}"
            )
    if total != per_split_total:
        print(f"split mismatch: total {total} vs per_split {per_split_total}")
    if a.out:
        report_json = json.dumps({"report": report, "rows": rows}, indent=2, ensure_ascii=False)
        Path(a.out).write_text(report_json, encoding="utf-8")


if __name__ == "__main__":
    main()
