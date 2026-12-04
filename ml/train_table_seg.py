"""Train the table segmentation network (learned part of schedule_image_parser).

Data: synthetic tables with exact masks (data/synth/tables_v1, see synth/tables.py). Augmentation
on GPU keeps the meaning of colours: flips, channel permutation, brightness and contrast (no
inversion, because "lighter = light is on" is what the network should learn from context).
Validation: held-out synthetic tables; the real test is eval_schedule_parser.py on operator images.

Usage (from ml/): ../ml/.venv/Scripts/python.exe train_table_seg.py --config configs/table_seg.yaml
"""
from __future__ import annotations

import argparse
import json
import time

import cv2
import numpy as np
import torch
import torch.nn.functional as F
from common.utils import ROOT, JsonLog, gpu_lock, load_config, run_dir, seed_everything
from nets.table_unet import TableUNet
from torch.utils.data import DataLoader, Dataset

MEAN = torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1)
STD = torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1)


class TableFiles(Dataset):
    def __init__(self, files):
        self.files = files

    def __len__(self):
        return len(self.files)

    def __getitem__(self, i):
        f = self.files[i]
        im = cv2.imdecode(np.fromfile(str(f), np.uint8), cv2.IMREAD_COLOR)
        im = cv2.cvtColor(im, cv2.COLOR_BGR2RGB)
        m = cv2.imdecode(np.fromfile(str(f).replace(".jpg", "_m.png"), np.uint8), cv2.IMREAD_UNCHANGED)
        return torch.from_numpy(im), torch.from_numpy(m)


def to_input(x_u8: torch.Tensor) -> torch.Tensor:
    x = x_u8.permute(0, 3, 1, 2).float().div(255.0)
    return (x - MEAN.to(x.device)) / STD.to(x.device)


def gpu_aug(x: torch.Tensor, m: torch.Tensor, g: torch.Generator):
    """x uint8 [N,H,W,3] on GPU, m uint8 [N,H,W,3]."""
    if torch.rand(1, generator=g, device=x.device).item() < 0.5:
        x, m = x.flip(2), m.flip(2)
    if torch.rand(1, generator=g, device=x.device).item() < 0.3:
        x, m = x.flip(1), m.flip(1)
    perm = torch.randperm(3, generator=g, device=x.device)
    x = x[..., perm].float()
    n = x.shape[0]
    c = 0.8 + 0.4 * torch.rand(n, 1, 1, 1, generator=g, device=x.device)
    b = (torch.rand(n, 1, 1, 1, generator=g, device=x.device) - 0.5) * 40
    x = ((x - 128) * c + 128 + b).clamp(0, 255)
    return x, m


def losses(out, m, cfg):
    rb, cb, st = m[..., 0].float(), m[..., 1].float(), m[..., 2].long()
    pw = torch.tensor(cfg["train"]["boundary_pos_weight"], device=out.device)
    lb = F.binary_cross_entropy_with_logits(out[:, 0], rb, pos_weight=pw) + \
        F.binary_cross_entropy_with_logits(out[:, 1], cb, pos_weight=pw)
    w = torch.tensor(cfg["train"]["state_class_weights"], device=out.device)
    ls = F.cross_entropy(out[:, 2:], st, weight=w)
    return lb + ls, lb, ls


@torch.no_grad()
def evaluate(model, dl, device) -> dict:
    model.eval()
    tp = np.zeros(2)
    fp = np.zeros(2)
    fn = np.zeros(2)
    conf = np.zeros((4, 4), np.int64)
    for x, m in dl:
        x, m = x.to(device), m.to(device)
        with torch.autocast("cuda", dtype=torch.float16):
            out = model(to_input(x)).float()
        for k in range(2):
            p = out[:, k] > 0
            t = m[..., k] > 0
            tp[k] += (p & t).sum().item()
            fp[k] += (p & ~t).sum().item()
            fn[k] += (~p & t).sum().item()
        ps = out[:, 2:].argmax(1).flatten().cpu().numpy()
        ts = m[..., 2].long().flatten().cpu().numpy()
        conf += np.bincount(ts * 4 + ps, minlength=16).reshape(4, 4)
    model.train()
    f1 = 2 * tp / np.maximum(1, 2 * tp + fp + fn)
    cell = conf[1:, 1:]
    return {"row_f1": round(float(f1[0]), 4), "col_f1": round(float(f1[1]), 4),
            "state_acc_in_cells": round(float(np.trace(cell) / max(1, conf[1:].sum())), 4),
            "state_confusion": conf.tolist()}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/table_seg.yaml")
    ap.add_argument("--epochs", type=int, default=None)
    a = ap.parse_args()
    cfg = load_config(a.config)
    if a.epochs:
        cfg["train"]["epochs"] = a.epochs
    seed_everything(cfg["seed"])
    out = run_dir(cfg["name"])
    (out / "config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    log = JsonLog(out / "log.jsonl")
    files = sorted((ROOT / "data" / "synth" / cfg["data"]["dir"]).glob("*.jpg"))
    files = [f for f in files if (f.parent / (f.stem + "_m.png")).exists()]
    n_val = max(16, int(len(files) * cfg["data"]["val_fraction"]))
    # validation = the last shards (generated with their own seeds), never seen in training
    tr, va = files[:-n_val], files[-n_val:]
    log(event="data", train=len(tr), val=len(va))
    nw = cfg["data"]["workers"]
    dl_tr = DataLoader(TableFiles(tr), batch_size=cfg["train"]["batch_size"], shuffle=True, num_workers=nw,
                       drop_last=True, persistent_workers=True, generator=torch.Generator().manual_seed(cfg["seed"]))
    dl_va = DataLoader(TableFiles(va), batch_size=8, num_workers=2)
    with gpu_lock("train_table_seg", wait_s=7200):
        device = "cuda"
        model = TableUNet(tuple(cfg["model"]["channels"])).to(device)
        log(event="model", params=sum(p.numel() for p in model.parameters()))
        epochs = cfg["train"]["epochs"]
        opt = torch.optim.AdamW(model.parameters(), lr=cfg["train"]["lr"], weight_decay=cfg["train"]["weight_decay"])
        sched = torch.optim.lr_scheduler.OneCycleLR(
            opt, max_lr=cfg["train"]["lr"], total_steps=epochs * len(dl_tr), pct_start=0.1
        )
        scaler = torch.amp.GradScaler()
        g = torch.Generator(device=device).manual_seed(cfg["seed"])
        best, t0 = -1.0, time.time()
        for ep in range(epochs):
            agg = []
            for x, m in dl_tr:
                x, m = gpu_aug(x.to(device, non_blocking=True), m.to(device, non_blocking=True), g)
                xin = (x.permute(0, 3, 1, 2) / 255.0 - MEAN.to(device)) / STD.to(device)
                with torch.autocast("cuda", dtype=torch.float16, enabled=cfg["train"]["amp"]):
                    o = model(xin)
                loss, lb, ls = losses(o.float(), m, cfg)
                opt.zero_grad(set_to_none=True)
                scaler.scale(loss).backward()
                scaler.step(opt)
                scaler.update()
                sched.step()
                agg.append((loss.item(), lb.item(), ls.item()))
            mv = evaluate(model, dl_va, device)
            a_ = np.mean(agg, 0)
            log(epoch=ep, loss=round(float(a_[0]), 4), l_bound=round(float(a_[1]), 4), l_state=round(float(a_[2]), 4),
                **{k: v for k, v in mv.items() if k != "state_confusion"}, minutes=round((time.time() - t0) / 60, 1))
            score = mv["state_acc_in_cells"] + 0.5 * (mv["row_f1"] + mv["col_f1"])
            if score > best:
                best = score
                torch.save({"model": model.state_dict(), "cfg": cfg, "epoch": ep, "val": mv}, out / "best.pt")
        log(event="done", run=str(out), best=round(best, 4))


if __name__ == "__main__":
    main()
