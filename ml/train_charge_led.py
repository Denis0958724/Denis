"""Model 2a: LED indicator reader. Trains on synthetic shards, evaluates on real photos (D2a test).

Usage (from ml/):
  ../ml/.venv/Scripts/python.exe -m synth.make_shards led --shards 10 --per-shard 6000
  ../ml/.venv/Scripts/python.exe train_charge_led.py --config configs/charge_led.yaml
The `total` head is trained only on samples where unlit positions are visible (total_visible=1).
Also reports a classical baseline (bright-blob counting) on the same real test set.
"""
from __future__ import annotations

import argparse
import csv
import json
import time
from datetime import date
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn.functional as F
from common.utils import ML_DIR, ROOT, JsonLog, gpu_lock, load_config, run_dir, seed_everything
from nets.led_counter import TOTAL_MIN, LedCounter, LedCounterExport
from synth.led import letterbox_rgb

MEAN = torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1)
STD = torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1)


def to_input(x_u8: torch.Tensor) -> torch.Tensor:
    """uint8 [N,H,W,3] -> float [N,3,H,W] normalised (same as the app)."""
    x = x_u8.permute(0, 3, 1, 2).float().div(255.0)
    return (x - MEAN.to(x.device)) / STD.to(x.device)


def load_shards(name: str):
    d = ROOT / "data" / "synth" / name
    xs, ys = [], []
    for f in sorted(d.glob("shard_*.npz")):
        if f.name.endswith(".tmp.npz"):
            continue
        z = np.load(f)
        xs.append(z["x"])
        ys.append(z["y"])
    if not xs:
        raise FileNotFoundError(d)
    return torch.from_numpy(np.concatenate(xs)), torch.from_numpy(np.concatenate(ys).astype(np.int64))


def crop_strip(img: np.ndarray, bbox, aspect: float = 3.0) -> np.ndarray:
    """Expand the annotated strip box to the guide-frame aspect ratio with a margin, like the app frame."""
    x, y, w, h = bbox
    cx, cy = x + w / 2, y + h / 2
    w2 = max(w * 1.3, h * 1.3 * aspect)
    h2 = w2 / aspect
    x0, y0 = int(max(0, cx - w2 / 2)), int(max(0, cy - h2 / 2))
    x1, y1 = int(min(img.shape[1], cx + w2 / 2)), int(min(img.shape[0], cy + h2 / 2))
    return img[y0:y1, x0:x1]


def load_real(cfg):
    man = ROOT / "ml" / "datasets" / "charge_led" / "manifest.csv"
    if not man.exists():
        return None
    h, w = cfg["input"]["height"], cfg["input"]["width"]
    xs, ys, files = [], [], []
    with open(man, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row.get("split") != "test" or row.get("is_synthetic") == "1":
                continue
            ann = json.loads((ROOT / row["annotation_file"]).read_text(encoding="utf-8"))
            img = cv2.imdecode(np.fromfile(str(ROOT / row["file"]), np.uint8), cv2.IMREAD_COLOR)
            if img is None:
                continue
            img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            xs.append(letterbox_rgb(crop_strip(img, ann["strip_bbox"]), h, w))
            ys.append((ann["n_segments"], ann["n_lit"], 1))
            files.append(row["file"])
    if not xs:
        return None
    return torch.from_numpy(np.stack(xs)), torch.tensor(ys), files


def classical_count(img_rgb: np.ndarray) -> int:
    """Baseline without learning: count bright, saturated blobs aligned in the crop."""
    hsv = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2HSV)
    v = hsv[..., 2].astype(np.float32)
    thr = max(200.0, float(np.percentile(v, 97)))
    mask = (v >= thr).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask)
    areas = stats[1:, cv2.CC_STAT_AREA]
    if len(areas) == 0:
        return 0
    keep = areas >= max(4, 0.25 * np.median(areas))
    return int(min(5, keep.sum()))


@torch.no_grad()
def evaluate(model, x_u8, y, device, bs=256) -> dict:
    model.eval()
    lit_p, tot_p = [], []
    for i in range(0, len(x_u8), bs):
        with torch.autocast("cuda", dtype=torch.float16):
            a, b = model(to_input(x_u8[i:i + bs].to(device)))
        lit_p.append(a.float().softmax(-1).cpu())
        tot_p.append(b.float().softmax(-1).cpu())
    model.train()
    lp, tp = torch.cat(lit_p), torch.cat(tot_p)
    lit_pred = lp.argmax(-1)
    tot_pred = tp.argmax(-1) + TOTAL_MIN
    total, lit, vis = y[:, 0], y[:, 1], y[:, 2].bool()
    out = {"n": len(y), "lit_acc": round(float((lit_pred == lit).float().mean()), 4),
           "lit_within_1": round(float(((lit_pred - lit).abs() <= 1).float().mean()), 4)}
    if vis.any():
        out["total_acc_visible"] = round(float((tot_pred[vis] == total[vis]).float().mean()), 4)
    # percent bucket accuracy with the true total known (the app knows it from the device profile)
    out["mean_conf"] = round(float(lp.max(-1).values.mean()), 4)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/charge_led.yaml")
    ap.add_argument("--epochs", type=int, default=None)
    a = ap.parse_args()
    cfg = load_config(a.config)
    if a.epochs:
        cfg["train"]["epochs"] = a.epochs
    seed_everything(cfg["seed"])
    out = run_dir(cfg["name"])
    (out / "config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    log = JsonLog(out / "log.jsonl")
    x, y = load_shards(cfg["data"]["shards"])
    n_val = int(len(x) * cfg["data"]["val_fraction"])
    xtr, ytr, xva, yva = x[:-n_val], y[:-n_val], x[-n_val:], y[-n_val:]
    real = load_real(cfg)
    log(event="data", train=len(xtr), val=len(xva), real_test=0 if real is None else len(real[1]))
    if real is not None:
        base = [classical_count(img.numpy()) for img in real[0]]
        acc = float(np.mean([b == int(t) for b, t in zip(base, real[1][:, 1], strict=True)]))
        log(event="baseline_classical_real", lit_acc=round(acc, 4))

    with gpu_lock("train_charge_led", wait_s=3600):
        device = "cuda"
        model = LedCounter(cfg["model"]["dropout"]).to(device)
        bs, epochs = cfg["train"]["batch_size"], cfg["train"]["epochs"]
        steps_per = len(xtr) // bs
        opt = torch.optim.AdamW(model.parameters(), lr=cfg["train"]["lr"], weight_decay=cfg["train"]["weight_decay"])
        sched = torch.optim.lr_scheduler.OneCycleLR(
            opt, max_lr=cfg["train"]["lr"], total_steps=epochs * steps_per, pct_start=0.1
        )
        scaler = torch.amp.GradScaler()
        g = torch.Generator().manual_seed(cfg["seed"])
        best, t0 = -1.0, time.time()
        for ep in range(epochs):
            perm = torch.randperm(len(xtr), generator=g)
            losses = []
            for s in range(steps_per):
                idx = perm[s * bs:(s + 1) * bs]
                xb = to_input(xtr[idx].to(device, non_blocking=True))
                if torch.rand(1, generator=g).item() < 0.5:
                    xb = xb.flip(-1)  # direction of lighting order does not change the count
                yb = ytr[idx].to(device)
                with torch.autocast("cuda", dtype=torch.float16, enabled=cfg["train"]["amp"]):
                    la, lb = model(xb)
                loss = F.cross_entropy(la.float(), yb[:, 1], label_smoothing=0.05)
                vis = yb[:, 2].bool()
                if vis.any():
                    loss = loss + 0.5 * F.cross_entropy(lb.float()[vis], yb[vis, 0] - TOTAL_MIN, label_smoothing=0.05)
                opt.zero_grad(set_to_none=True)
                scaler.scale(loss).backward()
                scaler.step(opt)
                scaler.update()
                sched.step()
                losses.append(loss.item())
            mv = evaluate(model, xva, yva, device)
            rec = {"epoch": ep, "loss": round(float(np.mean(losses)), 4), **{f"val_{k}": v for k, v in mv.items()},
                   "minutes": round((time.time() - t0) / 60, 1)}
            if real is not None:
                rec.update({f"real_{k}": v for k, v in evaluate(model, real[0], real[1], device).items()})
            log(**rec)
            if mv["lit_acc"] > best:
                best = mv["lit_acc"]
                torch.save({"model": model.state_dict(), "cfg": cfg, "epoch": ep}, out / "best.pt")
        final = {"synth_val": evaluate(model, xva, yva, device)}
        if real is not None:
            final["real_test"] = evaluate(model, real[0], real[1], device)
        (out / "metrics.json").write_text(json.dumps(final, indent=2), encoding="utf-8")
        log(event="done", run=str(out), **final)


def export_charge_led(ckpt_path: Path, max_drop: float) -> None:
    from export_onnx import choose, export, ort_run, quantize, sha256, update_manifest
    ck = torch.load(ckpt_path, map_location="cpu")
    cfg = ck["cfg"]
    m = LedCounter(cfg["model"]["dropout"], pretrained=False)
    m.load_state_dict(ck["model"])
    wrapped = LedCounterExport(m).eval()
    h, w = cfg["input"]["height"], cfg["input"]["width"]
    x, y = load_shards(cfg["data"]["shards"])
    n_val = int(len(x) * cfg["data"]["val_fraction"])
    xv, yv = x[-n_val:], y[-n_val:]
    xin = to_input(xv).numpy().astype(np.float32)
    tmp = ML_DIR / "runs" / "_export"
    tmp.mkdir(parents=True, exist_ok=True)
    fp32, int8 = tmp / "charge_led.fp32.onnx", tmp / "charge_led.int8.onnx"
    export(wrapped, torch.zeros(1, 3, h, w), fp32, "image", "probs")
    with torch.no_grad():
        ref = wrapped(torch.from_numpy(xin[:16])).numpy()
    diff = float(np.abs(ort_run(fp32, xin[:16]) - ref).max())
    quantize(fp32, int8, xin[:300], "image")

    def acc(p, yy):
        return float((p[:, :6].argmax(1) == yy[:, 1].numpy()).mean())

    a32, a8 = acc(ort_run(fp32, xin), yv), acc(ort_run(int8, xin), yv)
    final, prec = choose("charge_led", fp32, int8, a32, a8, max_drop)
    real = load_real(cfg)
    real_acc = None
    if real is not None:
        real_acc = acc(ort_run(final, to_input(real[0]).numpy().astype(np.float32)), real[1])
    entry = {
        "name": "charge_led", "version": date.today().isoformat(), "file": final.name, "sha256": sha256(final),
        "size_bytes": final.stat().st_size, "precision": prec, "arch": "MobileNetV3-Small + 2 heads",
        "input": {
            "name": "image",
            "shape": [1, 3, h, w],
            "dtype": "float32",
            "layout": "NCHW",
            "preprocess": {
                "crop": "guide frame, aspect 3:1",
                "letterbox": "keep aspect, pad with median border colour",
                "scale": 1 / 255,
                "mean": [0.485, 0.456, 0.406],
                "std": [0.229, 0.224, 0.225],
            },
        },
        "output": {"name": "probs", "shape": [1, 10], "layout": "lit 0..5 (6) | total 2..5 (4)",
                   "postprocess": "percent range = ((lit-1)/total, lit/total], total from device profile when known"},
        "metrics": {"synth_val_lit_acc_fp32": round(a32, 4), "synth_val_lit_acc_int8": round(a8, 4),
                    "real_test_lit_acc": None if real_acc is None else round(real_acc, 4),
                    "real_test_n": 0 if real is None else len(real[1]), "onnx_vs_torch_max_abs": diff},
        "license": (
            "weights: own training on synthetic data (MIT, this repo); "
            "backbone ImageNet-pretrained via torchvision (BSD-3-Clause)"
        ),
    }
    update_manifest(entry)
    print(json.dumps({k: entry[k] for k in ("file", "size_bytes", "precision", "metrics")}, indent=2))


if __name__ == "__main__":
    main()
