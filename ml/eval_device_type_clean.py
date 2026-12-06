"""Evaluate device_type models on a clean val/test: rows that any compared run saw in train are removed.

Owner: claude-h7w2 (T-031). The data agent rebalanced rare-class splits at 2026-12-03 20:32 (commit 8ff17f1),
so 40 files of the shipped model's train (manifest at 8845c35) moved to val/test. This script rebuilds the
train lists of the given manifest commits from git, drops those files from the current val/test and scores
checkpoints (best.pt) and/or the shipped ONNX with the eval transforms of train_device_type.py.

    cd ml
    .venv/Scripts/python.exe -X utf8 eval_device_type_clean.py --commits 8845c35 8ff17f1 3c4f6d4 \
        --extra-train ../data/device_type/manifest_train_plus_web.csv \
        --runs device_type-20261203-200320 device_type_web-20261203-223824 --onnx models/device_type.onnx
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import subprocess

import numpy as np
import train_device_type as t

from common.utils import ML_DIR, ROOT, load_config

MANIFESTS = ["ml/datasets/device_type/manifest.csv", "ml/datasets/device_type/manifest_hunter.csv"]


def train_files(commits: list[str], extra: list[str]) -> set[str]:
    out: set[str] = set()
    for rev in commits:
        for m in MANIFESTS:
            r = subprocess.run(["git", "show", f"{rev}:{m}"], cwd=ROOT, capture_output=True)
            if r.returncode == 0:
                rows = csv.DictReader(io.StringIO(r.stdout.decode("utf-8")))
                out |= {x["file"] for x in rows if x.get("split") == "train"}
    for p in extra:
        with open(p, encoding="utf-8") as f:
            out |= {x["file"] for x in csv.DictReader(f) if x.get("split") == "train"}
    return out


def score(probs: np.ndarray, ys: np.ndarray, classes: list[str], thr: float) -> dict:
    m = t.metrics(probs, ys, classes)
    acc = probs.max(1) >= thr
    m["at_threshold"] = {"threshold": thr, "coverage": round(float(acc.mean()), 4),
                         "precision": round(float((probs.argmax(1)[acc] == ys[acc]).mean()), 4) if acc.any() else None}
    return m


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/device_type.yaml")
    ap.add_argument("--commits", nargs="+", default=["8845c35", "8ff17f1", "3c4f6d4"])
    ap.add_argument("--extra-train", nargs="*", default=[])
    ap.add_argument("--runs", nargs="*", default=[])
    ap.add_argument("--onnx", default=None)
    ap.add_argument("--threshold", type=float, default=0.65)
    a = ap.parse_args()

    cfg = load_config(ML_DIR / a.config)
    classes = cfg["classes"]
    seen = train_files(a.commits, a.extra_train)
    rows = t.load_rows(cfg)
    res: dict = {"removed": {}, "models": {}}
    data = {}
    for split in ("val", "test"):
        cur = [r for r in rows if r["split"] == split]
        clean = [r for r in cur if r["file"] not in seen]
        res["removed"][split] = len(cur) - len(clean)
        data[split] = t.ManifestDataset(clean, classes, cfg["data"]["cache_side"], t.transforms(cfg["input"]["size"], False))

    if a.runs:
        import torch
        from torch.utils.data import DataLoader
        dev = "cuda" if torch.cuda.is_available() and torch.cuda.device_count() > 0 else "cpu"  # CPU-only works too
        for run in a.runs:
            ck = torch.load(ML_DIR / "runs" / run / "best.pt", map_location=dev)
            model = t.build_model(ck["cfg"]["model"]["arch"], len(classes), ck["cfg"]["model"]["dropout"]).to(dev)
            model.load_state_dict(ck["model"])
            for split, ds in data.items():
                p, y = t.predict(model, DataLoader(ds, batch_size=64), dev)
                res["models"].setdefault(run, {})[split] = score(p, y, classes, a.threshold)

    if a.onnx:
        import onnxruntime as ort

        # Unfused QDQ, as on the server (T-138): numbers must not depend on the CPU (T-142).
        so = ort.SessionOptions()
        so.add_session_config_entry("session.disable_quant_qdq", "1")
        s = ort.InferenceSession((ML_DIR / a.onnx).read_bytes(), so, providers=["CPUExecutionProvider"])
        name = s.get_inputs()[0].name
        for split, ds in data.items():
            probs, ys = [], []
            for i in range(len(ds)):
                x, y = ds[i]
                logit = s.run(None, {name: x.numpy()[None].astype(np.float32)})[0][0]
                e = np.exp(logit - logit.max())
                probs.append(e / e.sum())
                ys.append(y)
            res["models"].setdefault(a.onnx, {})[split] = score(np.array(probs), np.array(ys), classes, a.threshold)

    print(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
