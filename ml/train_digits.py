"""Train the digit reader (CRNN + CTC) on procedurally generated displays and text lines.

Data: pre-generated shards from `python -m synth.make_shards digits` (data/synth/digits_v1/),
plus light on-GPU augmentation (shift, contrast, inversion). Validation: a fixed synthetic set
generated with its own seed, and, when present, the real test images from
ml/datasets/charge_display/manifest.csv (split=test), reported separately and never trained on.

Usage (from ml/):  ../ml/.venv/Scripts/python.exe train_digits.py --config configs/digits.yaml
Writes runs/digits-<time>/ with log.jsonl, best.pt and metrics.json. GPU guarded by locks/gpu.lock.
"""
from __future__ import annotations

import argparse
import json
import time

import numpy as np
import torch
import torch.nn.functional as F
from common.utils import ROOT, JsonLog, gpu_lock, load_config, run_dir, seed_everything
from nets.crnn import DigitCRNN, encode, greedy_decode
from synth.display import display_sample, letterbox_gray, line_sample


def normalize(x_uint8: torch.Tensor) -> torch.Tensor:
    """uint8 [N,H,W] -> float [N,1,H,W] in -1..1 (the app does the same)."""
    return x_uint8.float().div(255.0).sub(0.5).div(0.5).unsqueeze(1)


def load_shards(dirname: str) -> tuple[torch.Tensor, list[str]]:
    d = ROOT / "data" / "synth" / dirname
    files = sorted(d.glob("shard_*.npz"))
    files = [f for f in files if not f.name.endswith(".tmp.npz")]
    xs, ys = [], []
    for f in files:
        z = np.load(f)
        xs.append(z["x"])
        ys += [str(s) for s in z["y"]]
    if not xs:
        raise FileNotFoundError(f"no shards in {d}")
    return torch.from_numpy(np.concatenate(xs)), ys


def build_val(cfg) -> tuple[torch.Tensor, list[str]]:
    rng = np.random.default_rng(cfg["data"]["val_seed"])
    h, w = cfg["input"]["height"], cfg["input"]["width"]
    xs, ys = [], []
    for _ in range(cfg["data"]["val_size"]):
        img, lab = display_sample(rng) if rng.random() < cfg["data"]["display_fraction"] else line_sample(rng)
        xs.append(letterbox_gray(img, h, w))
        ys.append(lab)
    return torch.from_numpy(np.stack(xs)), ys


def load_real_test(cfg) -> tuple[torch.Tensor, list[str]] | None:
    """Real display photos (D2b), test split only. Crops by display_bbox with 10 % margin."""
    import csv

    import cv2
    man = ROOT / "ml" / "datasets" / "charge_display" / "manifest.csv"
    if not man.exists():
        return None
    h, w = cfg["input"]["height"], cfg["input"]["width"]
    xs, ys = [], []
    with open(man, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row.get("split") != "test" or row.get("is_synthetic") == "1":
                continue
            ann = json.loads((ROOT / row["annotation_file"]).read_text(encoding="utf-8"))
            img = cv2.imdecode(np.fromfile(str(ROOT / row["file"]), np.uint8), cv2.IMREAD_COLOR)
            if img is None:
                continue
            img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            x, y, bw, bh = ann["display_bbox"]
            mx, my = int(bw * 0.1), int(bh * 0.1)
            crop = img[max(0, y - my):y + bh + my, max(0, x - mx):x + bw + mx]
            xs.append(letterbox_gray(crop, h, w))
            ys.append(ann["text"] + ("%" if ann.get("has_percent_sign") else ""))
    if not xs:
        return None
    return torch.from_numpy(np.stack(xs)), ys


def gpu_augment(x: torch.Tensor, gen: torch.Generator) -> torch.Tensor:
    """x float [N,1,H,W] in -1..1. Random translation, contrast, brightness, inversion."""
    n = x.shape[0]
    dev = x.device
    theta = torch.zeros(n, 2, 3, device=dev)
    s = 1 + (torch.rand(n, device=dev, generator=gen) - 0.5) * 0.16
    theta[:, 0, 0] = s
    theta[:, 1, 1] = s
    theta[:, 0, 2] = (torch.rand(n, device=dev, generator=gen) - 0.5) * 0.08
    theta[:, 1, 2] = (torch.rand(n, device=dev, generator=gen) - 0.5) * 0.12
    grid = F.affine_grid(theta, x.shape, align_corners=False)
    x = F.grid_sample(x, grid, padding_mode="border", align_corners=False)
    c = 0.7 + torch.rand(n, 1, 1, 1, device=dev, generator=gen) * 0.6
    b = (torch.rand(n, 1, 1, 1, device=dev, generator=gen) - 0.5) * 0.4
    x = (x * c + b).clamp(-1, 1)
    inv = torch.rand(n, 1, 1, 1, device=dev, generator=gen) < 0.15
    return torch.where(inv, -x, x)


def lev(pred: str, gt: str) -> int:
    d = list(range(len(gt) + 1))
    for i, pc in enumerate(pred, 1):
        prev, d[0] = d[0], i
        for j, gc in enumerate(gt, 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (pc != gc))
    return d[len(gt)]


@torch.no_grad()
def evaluate(model, x_u8, y, device, bs=512) -> dict:
    model.eval()
    preds = []
    for i in range(0, len(x_u8), bs):
        preds += greedy_decode(model(normalize(x_u8[i:i + bs].to(device))).float().cpu())
    model.train()
    seq = sum(p == g for (p, _), g in zip(preds, y, strict=True)) / len(y)
    edits = sum(lev(p, g) for (p, _), g in zip(preds, y, strict=True))
    chars = sum(len(g) for g in y)
    return {"n": len(y), "seq_acc": round(seq, 4), "char_acc": round(1 - edits / max(chars, 1), 4)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/digits.yaml")
    ap.add_argument("--steps", type=int, default=None)
    a = ap.parse_args()
    cfg = load_config(a.config)
    if a.steps:
        cfg["train"]["steps"] = a.steps
    seed_everything(cfg["seed"])
    out = run_dir(cfg["name"])
    (out / "config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    log = JsonLog(out / "log.jsonl")

    train_x, train_y = load_shards(cfg["data"]["shards"])
    train_t = [torch.tensor(encode(s), dtype=torch.long) for s in train_y]
    log(event="train_data", n=len(train_y))
    val_x, val_y = build_val(cfg)
    real = load_real_test(cfg)
    log(event="val_ready", n=len(val_y), real_test=0 if real is None else len(real[1]))

    with gpu_lock("train_digits", wait_s=3600):
        device = "cuda"
        gen = torch.Generator(device=device).manual_seed(cfg["seed"])
        cpu_gen = torch.Generator().manual_seed(cfg["seed"])
        model = DigitCRNN(cfg["model"]["width"]).to(device)
        log(event="model", params=sum(p.numel() for p in model.parameters()))
        opt = torch.optim.AdamW(model.parameters(), lr=cfg["train"]["lr"], weight_decay=cfg["train"]["weight_decay"])
        steps, bs = cfg["train"]["steps"], cfg["train"]["batch_size"]
        sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=cfg["train"]["lr"], total_steps=steps, pct_start=0.05)
        ctc = torch.nn.CTCLoss(blank=0, zero_infinity=True)
        scaler = torch.amp.GradScaler(enabled=cfg["train"]["amp"])
        best, t0 = -1.0, time.time()
        for step in range(1, steps + 1):
            idx = torch.randint(0, len(train_y), (bs,), generator=cpu_gen)
            x = normalize(train_x[idx].to(device, non_blocking=True))
            x = gpu_augment(x, gen)
            tg = [train_t[i] for i in idx.tolist()]
            lens = torch.tensor([len(t) for t in tg], dtype=torch.long)
            tg = torch.cat(tg)
            with torch.autocast("cuda", dtype=torch.float16, enabled=cfg["train"]["amp"]):
                logp = model(x)
            logp = logp.float().permute(1, 0, 2)
            in_lens = torch.full((bs,), logp.shape[0], dtype=torch.long)
            loss = ctc(logp, tg, in_lens, lens)
            opt.zero_grad(set_to_none=True)
            scaler.scale(loss).backward()
            scaler.unscale_(opt)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            scaler.step(opt)
            scaler.update()
            sched.step()
            if step % 200 == 0:
                log(step=step, loss=round(loss.item(), 4), lr=round(sched.get_last_lr()[0], 6),
                    sps=round(step * bs / (time.time() - t0), 1))
            if step % cfg["train"]["eval_every"] == 0 or step == steps:
                m = evaluate(model, val_x, val_y, device)
                log(step=step, event="eval_synth", **m)
                if real is not None:
                    log(step=step, event="eval_real", **evaluate(model, real[0], real[1], device))
                if m["seq_acc"] > best:
                    best = m["seq_acc"]
                    torch.save({"model": model.state_dict(), "cfg": cfg, "metrics": m, "step": step}, out / "best.pt")
        final = {"synth_val": evaluate(model, val_x, val_y, device)}
        if real is not None:
            final["real_test"] = evaluate(model, real[0], real[1], device)
        (out / "metrics.json").write_text(json.dumps(final, indent=2), encoding="utf-8")
        torch.save({"model": model.state_dict(), "cfg": cfg, "metrics": final, "step": steps}, out / "last.pt")
        log(event="done", best_seq_acc=best, minutes=round((time.time() - t0) / 60, 1), run=str(out), **final)


if __name__ == "__main__":
    main()
