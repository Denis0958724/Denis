"""T-140: score device-type models on the owner's own phone photos. Own photos are test only, never train.

Supports two layouts under data/own_photos/:
- Folders with labels.csv (e.g. 2026-12-06_home): reads rows where split == 'test' and the file is an image.
- Folders without labels.csv (e.g. 2026-12-03_home): infers class from file prefix (powerbank_*, station_*).

By default runs on full-resolution RGB images (same as the app); pass --cache320 for the manifest cache path.
Run from ml/:
    .venv/Scripts/python.exe eval_own_photos_device.py --ckpt runs/device_type_v2-<time>/best.pt
    .venv/Scripts/python.exe eval_own_photos_device.py --onnx models/device_type.onnx
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import numpy as np
import torch
import train_device_type as t

from common.utils import ROOT, load_config

OWN = ROOT / "data" / "own_photos"
PREFIX_TO_CLASS = {"powerbank": "powerbank", "station": "power_station"}
IMG_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def label_of(path: Path) -> str:
    for prefix, cls in PREFIX_TO_CLASS.items():
        if path.name.startswith(prefix + "_"):
            return cls
    raise ValueError(f"no label for {path.name}")


def load_items(
    use_cache: bool = False, side: int = 320, folder: str | None = None
) -> list[tuple[str, Path, str, np.ndarray]]:
    """Return list of (group_name, path, true_class, rgb_image) for test photos only."""
    items: list[tuple[str, Path, str, np.ndarray]] = []
    if not OWN.exists():
        return items
    for sub in sorted(p for p in OWN.iterdir() if p.is_dir()):
        if folder and sub.name != folder:
            continue
        labels_csv = sub / "labels.csv"
        if labels_csv.exists():
            with labels_csv.open(encoding="utf-8-sig") as f:
                for row in csv.DictReader(f):
                    if row.get("split") != "test":
                        continue
                    p = sub / row["file"]
                    if p.suffix.lower() not in IMG_EXTS or not p.exists():
                        continue
                    src = t.cached(p, side) if use_cache else p
                    items.append((sub.name, p, row["device_type"], t.read_rgb(src)))
        else:
            for p in sorted(sub.rglob("*")):
                if p.suffix.lower() not in IMG_EXTS:
                    continue
                src = t.cached(p, side) if use_cache else p
                items.append((sub.name, p, label_of(p), t.read_rgb(src)))
    return items


def scores_torch(ckpt: Path, items) -> tuple[list[str], np.ndarray]:
    ck = torch.load(ckpt, map_location="cpu", weights_only=False)
    cfg = ck["cfg"]
    classes = cfg["classes"]
    model = t.build_model(cfg["model"]["arch"], len(classes), cfg["model"]["dropout"])
    model.load_state_dict(ck["model"])
    model.eval()
    tf = t.transforms(cfg["input"]["size"], False)
    rows = []
    with torch.no_grad():
        for _, _, _, img in items:
            rows.append(model(tf(img).unsqueeze(0)).softmax(-1)[0].numpy())
    return classes, np.array(rows)


def scores_onnx(onnx: Path, items, classes: list[str]) -> np.ndarray:
    import onnxruntime as ort

    so = ort.SessionOptions()
    so.add_session_config_entry("session.disable_quant_qdq", "1")
    sess = ort.InferenceSession(str(onnx), so, providers=["CPUExecutionProvider"])
    name = sess.get_inputs()[0].name
    tf = t.transforms(224, False)
    rows = []
    for _, _, _, img in items:
        inp = tf(img).unsqueeze(0).numpy().astype(np.float32)
        out = np.asarray(sess.run(None, {name: inp})[0][0], dtype=np.float64)
        if not (np.all(out >= 0) and abs(out.sum() - 1.0) < 1e-3):  # logits -> probabilities
            e = np.exp(out - out.max())
            out = e / e.sum()
        rows.append(out)
    return np.array(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--ckpt", type=Path)
    g.add_argument("--onnx", type=Path)
    ap.add_argument("--threshold", type=float, default=0.65)
    ap.add_argument("--cache320", action="store_true")
    ap.add_argument("--folder", type=str, default=None)
    ap.add_argument("--summary-only", action="store_true")
    a = ap.parse_args()

    items = load_items(use_cache=a.cache320, folder=a.folder)
    if a.ckpt:
        classes, probs = scores_torch(a.ckpt, items)
    else:
        classes = load_config("configs/device_type.yaml")["classes"]
        probs = scores_onnx(a.onnx, items, classes)

    by_group: dict[str, list[int]] = {}
    if not a.summary_only:
        print(f"{'group':16} {'photo':32} {'true':14} {'top1':14} {'conf':>5} {'ok':>3} {'>=thr':>5} {'top3':>5}")
    for (grp, path, true, _), p in zip(items, probs, strict=True):
        order = np.argsort(-p)
        pred = classes[int(order[0])]
        conf = float(p[order[0]])
        ok = int(pred == true)
        hit3 = int(true in [classes[int(i)] for i in order[:3]])
        above_ok = int(conf >= a.threshold and ok)
        above_bad = int(conf >= a.threshold and not ok)
        st = by_group.setdefault(grp, [0, 0, 0, 0, 0])
        st[0] += 1
        st[1] += ok
        st[2] += above_ok
        st[3] += above_bad
        st[4] += hit3
        if not a.summary_only:
            print(f"{grp:16} {path.name[:32]:32} {true:14} {pred:14} {conf:5.2f} "
                  f"{'y' if ok else 'n':>3} {'y' if conf >= a.threshold else 'n':>5} {'y' if hit3 else 'n':>5}")
    for grp, (n, ok, aok, abad, h3) in by_group.items():
        print(
            f"[{grp}] top1 {ok}/{n}, right>={a.threshold}: {aok}/{n}, "
            f"WRONG>={a.threshold}: {abad}/{n}, top3 {h3}/{n}"
        )


if __name__ == "__main__":
    main()
