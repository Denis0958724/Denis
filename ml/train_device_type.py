"""Model 1: device type classifier.

Reads only the dataset manifests (ml/datasets/device_type/manifest.csv), never the network.
Split comes from the manifest (by source group), the test split is evaluated once at the end.

Usage (from ml/):
  ../ml/.venv/Scripts/python.exe train_device_type.py --config configs/device_type.yaml
Outputs runs/device_type-<time>/: log.jsonl, best.pt, metrics.json (val + test, per class,
confusion matrix, confidence threshold), errors.csv (misclassified test images).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import time
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn.functional as F
from torch import nn
from torch.utils.data import DataLoader, Dataset, WeightedRandomSampler
from torchvision import models
from torchvision.transforms import v2 as T

from common.utils import ROOT, JsonLog, gpu_lock, load_config, run_dir, seed_everything

MEAN, STD = [0.485, 0.456, 0.406], [0.229, 0.224, 0.225]


def read_rgb(path: Path) -> np.ndarray | None:
    data = np.fromfile(str(path), np.uint8)
    img = cv2.imdecode(data, cv2.IMREAD_COLOR)
    return None if img is None else cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


def cached(path: Path, side: int) -> Path | None:
    """Resize once (longest side = `side`) into data/device_type/_cache<side>/ for fast epochs."""
    key = hashlib.sha1(str(path).encode("utf-8")).hexdigest()[:20]
    dst = ROOT / "data" / "device_type" / f"_cache{side}" / f"{key}.jpg"
    if dst.exists():
        return dst
    img = read_rgb(path)
    if img is None:
        return None
    h, w = img.shape[:2]
    s = side / max(h, w)
    if s < 1:
        img = cv2.resize(img, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA)
    dst.parent.mkdir(parents=True, exist_ok=True)
    ok, buf = cv2.imencode(".jpg", cv2.cvtColor(img, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 93])
    buf.tofile(str(dst))
    return dst


def load_rows(cfg) -> list[dict]:
    rows = []
    for m in cfg["data"]["manifests"]:
        p = ROOT / m
        if not p.exists():
            continue
        with open(p, encoding="utf-8") as f:
            rows += list(csv.DictReader(f))
    classes = cfg["classes"]
    out = []
    seen: set[str] = set()
    for r in rows:
        if r.get("class") not in classes or r.get("split") not in ("train", "val", "test"):
            continue
        if r["file"] in seen:
            continue  # the same file can be listed by two manifests (data agent merges image-hunter rows)
        seen.add(r["file"])
        if r.get("split") == "test" and r.get("is_synthetic") == "1":
            continue  # never evaluate on synthetic images
        if r.get("split") in ("val", "test") and r.get("license") in ("unknown-web", "owner-local-train-only"):
            continue  # train-only sources (web images or owner local train videos) never enter val/test
        out.append(r)
    return out


class LowLight(nn.Module):
    """Dark room shot with a phone: darker, colour cast, sensor noise. Works on float tensors 0..1."""

    def __init__(self, p: float = 0.2):
        super().__init__()
        self.p = p

    def forward(self, x):
        if torch.rand(1).item() > self.p:
            return x
        x = x * torch.empty(1).uniform_(0.25, 0.6)
        x = x * (1 + torch.empty(3, 1, 1).uniform_(-0.15, 0.15))
        x = x + torch.randn_like(x) * torch.empty(1).uniform_(0.01, 0.06)
        return x.clamp(0, 1)


class MotionBlur(nn.Module):
    """Hand shake or a moving camera: straight-line blur at a random angle (T-140 v2). Float tensors 0..1."""

    def __init__(self, p: float = 0.25, k_min: int = 5, k_max: int = 13):
        super().__init__()
        self.p, self.k_min, self.k_max = p, k_min, k_max

    def forward(self, x):
        if torch.rand(1).item() > self.p:
            return x
        k = int(torch.randint(self.k_min, self.k_max + 1, (1,)).item()) | 1  # odd kernel size
        c = k // 2
        angle = float(torch.rand(1).item()) * float(np.pi)
        kernel = torch.zeros(k, k)
        for t in torch.linspace(-c, c, steps=4 * k).tolist():
            kernel[round(c + t * float(np.sin(angle))), round(c + t * float(np.cos(angle)))] = 1.0
        kernel = (kernel / kernel.sum()).to(x.dtype)
        w = kernel.expand(x.shape[0], 1, k, k).contiguous()
        return F.conv2d(x.unsqueeze(0), w, padding=c, groups=x.shape[0]).squeeze(0)


class Overexpose(nn.Module):
    """Flash or a bright window: highlights blown out (T-140 v2)."""

    def __init__(self, p: float = 0.15):
        super().__init__()
        self.p = p

    def forward(self, x):
        if torch.rand(1).item() > self.p:
            return x
        return (x * torch.empty(1).uniform_(1.3, 2.2)).clamp(0, 1)


class SmallObject(nn.Module):
    """Device small in the frame: shrink the photo onto a flat random background (T-140 v2)."""

    def __init__(self, p: float = 0.2, size: int = 224, scale: tuple[float, float] = (0.4, 0.7)):
        super().__init__()
        self.p, self.size, self.scale = p, size, scale

    def forward(self, x):
        if torch.rand(1).item() > self.p:
            return x
        s = float(torch.empty(1).uniform_(*self.scale).item())
        n = max(8, int(self.size * s))
        small = F.interpolate(x.unsqueeze(0), size=(n, n), mode="bilinear", align_corners=False, antialias=True)
        out = (torch.rand(x.shape[0], 1, 1) * 0.6 + 0.2).expand(x.shape[0], self.size, self.size).clone()
        oy = int(torch.randint(0, self.size - n + 1, (1,)).item())
        ox = int(torch.randint(0, self.size - n + 1, (1,)).item())
        out[:, oy:oy + n, ox:ox + n] = small.squeeze(0)
        return out


class GaussNoise(nn.Module):
    """Sensor grain on an ordinary photo, not only in the dark (T-140 v2). Float tensors 0..1."""

    def __init__(self, p: float = 0.2):
        super().__init__()
        self.p = p

    def forward(self, x):
        if torch.rand(1).item() > self.p:
            return x
        sigma = float(torch.empty(1).uniform_(0.01, 0.05).item())
        return (x + torch.randn_like(x) * sigma).clamp(0, 1)


def transforms(size: int, train: bool, v2: bool | str = False):
    mode = "v2" if v2 is True else ("v1" if v2 is False else str(v2))
    if train:
        steps = [
            T.ToImage(),
            T.RandomResizedCrop(size, scale=(0.35, 1.0), ratio=(0.7, 1.4), antialias=True),
            T.RandomHorizontalFlip(),
            T.RandomApply([T.RandomRotation(15)], p=0.3),
            T.RandomApply([T.ColorJitter(0.4, 0.4, 0.3, 0.05)], p=0.8),
            T.RandomGrayscale(0.05),
            T.RandomApply([T.GaussianBlur(5, (0.1, 2.0))], p=0.2),
            T.ToDtype(torch.float32, scale=True),
            LowLight(0.2),
        ]
        if mode == "v2":  # T-140: shake, flash, far-away device, grain, partial occlusion
            steps += [MotionBlur(0.25), Overexpose(0.15), SmallObject(0.2, size), GaussNoise(0.2)]
        elif mode == "v3":  # T-140 v3: milder phone-photo augs without Overexpose/SmallObject/heavy erasing
            steps += [MotionBlur(0.20, k_min=5, k_max=9), GaussNoise(0.15)]
        steps += [
            T.Normalize(MEAN, STD),
            T.RandomErasing(p=0.3 if mode == "v2" else 0.2, scale=(0.02, 0.2) if mode == "v2" else (0.02, 0.15)),
        ]
        return T.Compose(steps)
    return T.Compose([
        T.ToImage(),
        T.Resize(size, antialias=True),
        T.CenterCrop(size),
        T.ToDtype(torch.float32, scale=True),
        T.Normalize(MEAN, STD),
    ])


def recompress(img_rgb: np.ndarray, quality: int) -> np.ndarray:
    """JPEG round trip at a low quality, as messengers and sites deliver photos (T-140 v2)."""
    ok, buf = cv2.imencode(".jpg", cv2.cvtColor(img_rgb, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        return img_rgb
    return cv2.cvtColor(cv2.imdecode(buf, cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)


class ManifestDataset(Dataset):
    def __init__(self, rows, classes, side, tf, jpeg_p: float = 0.0):
        self.items = []
        for r in rows:
            c = cached(ROOT / r["file"], side)
            if c is not None:
                self.items.append((c, classes.index(r["class"]), r))
        self.tf = tf
        self.jpeg_p = jpeg_p

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        path, y, _ = self.items[i]
        img = read_rgb(path)
        if self.jpeg_p > 0 and torch.rand(1).item() < self.jpeg_p:
            img = recompress(img, int(torch.randint(30, 81, (1,)).item()))
        return self.tf(img), y


def build_model(arch: str, n: int, dropout: float) -> nn.Module:
    if arch == "mobilenet_v3_large":
        m = models.mobilenet_v3_large(weights=models.MobileNet_V3_Large_Weights.IMAGENET1K_V2)
        m.classifier[2] = nn.Dropout(dropout)
        m.classifier[3] = nn.Linear(m.classifier[3].in_features, n)
    elif arch == "mobilenet_v3_small":
        m = models.mobilenet_v3_small(weights=models.MobileNet_V3_Small_Weights.IMAGENET1K_V1)
        m.classifier[2] = nn.Dropout(dropout)
        m.classifier[3] = nn.Linear(m.classifier[3].in_features, n)
    elif arch == "efficientnet_b0":
        m = models.efficientnet_b0(weights=models.EfficientNet_B0_Weights.IMAGENET1K_V1)
        m.classifier[0] = nn.Dropout(dropout)
        m.classifier[1] = nn.Linear(m.classifier[1].in_features, n)
    else:
        raise ValueError(arch)
    return m


def head_params(m: nn.Module):
    return list(m.classifier.parameters())


@torch.no_grad()
def predict(model, dl, device) -> tuple[np.ndarray, np.ndarray]:
    model.eval()
    probs, ys = [], []
    for x, y in dl:
        with torch.autocast("cuda", dtype=torch.float16):
            p = model(x.to(device)).float().softmax(-1)
        probs.append(p.cpu().numpy())
        ys.append(y.numpy())
    model.train()
    return np.concatenate(probs), np.concatenate(ys)


def metrics(probs: np.ndarray, ys: np.ndarray, classes: list[str]) -> dict:
    pred = probs.argmax(1)
    top3 = np.argsort(-probs, 1)[:, :3]
    k = len(classes)
    cm = np.zeros((k, k), int)
    for t, p in zip(ys, pred):
        cm[t, p] += 1
    per = {}
    for i, c in enumerate(classes):
        tp = cm[i, i]
        prec = tp / max(cm[:, i].sum(), 1)
        rec = tp / max(cm[i].sum(), 1)
        per[c] = {"n": int(cm[i].sum()), "precision": round(float(prec), 4), "recall": round(float(rec), 4)}
    present = [i for i in range(k) if cm[i].sum() > 0]
    bal = float(np.mean([cm[i, i] / cm[i].sum() for i in present])) if present else 0.0
    conf = probs.max(1)
    bins = np.linspace(0, 1, 11)
    ece = 0.0
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            ece += m.mean() * abs((pred[m] == ys[m]).mean() - conf[m].mean())
    return {
        "n": int(len(ys)), "top1": round(float((pred == ys).mean()), 4) if len(ys) else 0.0,
        "top3": round(float((top3 == ys[:, None]).any(1).mean()), 4) if len(ys) else 0.0,
        "balanced_acc": round(bal, 4), "ece": round(float(ece), 4), "per_class": per, "confusion": cm.tolist(),
    }


def pick_threshold(probs: np.ndarray, ys: np.ndarray, target: float) -> dict:
    """Lowest confidence threshold whose accepted predictions reach `target` precision on val."""
    conf, pred = probs.max(1), probs.argmax(1)
    best = {"threshold": 0.99, "precision": None, "coverage": 0.0}
    for t in np.arange(0.30, 0.99, 0.01):
        acc = conf >= t
        if acc.sum() < 10:
            continue
        prec = (pred[acc] == ys[acc]).mean()
        if prec >= target:
            return {"threshold": round(float(t), 2), "precision": round(float(prec), 4), "coverage": round(float(acc.mean()), 4)}
    return best


def cutmix(x, y, n_cls, alpha=1.0):
    lam = np.random.beta(alpha, alpha)
    idx = torch.randperm(x.size(0), device=x.device)
    h, w = x.shape[2:]
    rh, rw = int(h * np.sqrt(1 - lam)), int(w * np.sqrt(1 - lam))
    cy, cx = np.random.randint(h), np.random.randint(w)
    y0, y1 = max(cy - rh // 2, 0), min(cy + rh // 2, h)
    x0, x1 = max(cx - rw // 2, 0), min(cx + rw // 2, w)
    x[:, :, y0:y1, x0:x1] = x[idx, :, y0:y1, x0:x1]
    lam = 1 - (y1 - y0) * (x1 - x0) / (h * w)
    yt = F.one_hot(y, n_cls).float()
    return x, lam * yt + (1 - lam) * yt[idx]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/device_type.yaml")
    ap.add_argument("--epochs", type=int, default=None)
    ap.add_argument("--arch", default=None)
    a = ap.parse_args()
    cfg = load_config(a.config)
    if a.epochs is not None:
        cfg["train"]["epochs"] = a.epochs
    if a.arch:
        cfg["model"]["arch"] = a.arch
    seed_everything(cfg["seed"])
    classes = cfg["classes"]
    out = run_dir(cfg["name"])
    (out / "config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    log = JsonLog(out / "log.jsonl")

    rows = load_rows(cfg)
    by_split = {s: [r for r in rows if r["split"] == s] for s in ("train", "val", "test")}
    counts = {s: dict(Counter(r["class"] for r in v)) for s, v in by_split.items()}
    log(event="data", **{s: len(v) for s, v in by_split.items()}, counts=counts)
    size, side = cfg["input"]["size"], cfg["data"]["cache_side"]
    aug_mode = str(cfg.get("augment", "v1"))  # v1 default, v2/v3 T-140 augmentations
    ds_tr = ManifestDataset(by_split["train"], classes, side, transforms(size, True, aug_mode),
                            jpeg_p=float(cfg["train"].get("jpeg_p", 0.0)))
    ds_va = ManifestDataset(by_split["val"], classes, side, transforms(size, False))
    ds_te = ManifestDataset(by_split["test"], classes, side, transforms(size, False))
    cc = Counter(y for _, y, _ in ds_tr.items)
    w = [(1.0 / cc[y]) ** cfg["train"]["balance_power"] for _, y, _ in ds_tr.items]
    g = torch.Generator().manual_seed(cfg["seed"])
    sampler = WeightedRandomSampler(w, num_samples=len(w), replacement=True, generator=g)
    nw = cfg["data"]["workers"]
    dl_tr = DataLoader(ds_tr, batch_size=cfg["train"]["batch_size"], sampler=sampler, num_workers=nw,
                       drop_last=True, persistent_workers=nw > 0)
    dl_va = DataLoader(ds_va, batch_size=128, num_workers=nw)
    dl_te = DataLoader(ds_te, batch_size=128, num_workers=nw)

    with gpu_lock("train_device_type", wait_s=3600):
        device = "cuda"
        model = build_model(cfg["model"]["arch"], len(classes), cfg["model"]["dropout"]).to(device)
        crit = nn.CrossEntropyLoss(label_smoothing=cfg["train"]["label_smoothing"])
        scaler = torch.amp.GradScaler()
        best, best_ep, t0 = -1.0, -1, time.time()
        total_ep = cfg["train"]["head_epochs"] + cfg["train"]["epochs"]
        for ep in range(total_ep):
            if ep == 0:
                for p in model.parameters():
                    p.requires_grad = False
                for p in head_params(model):
                    p.requires_grad = True
                opt = torch.optim.AdamW(head_params(model), lr=cfg["train"]["lr_head"], weight_decay=cfg["train"]["weight_decay"])
                sched = None
            if ep == cfg["train"]["head_epochs"]:
                for p in model.parameters():
                    p.requires_grad = True
                opt = torch.optim.AdamW(model.parameters(), lr=cfg["train"]["lr"], weight_decay=cfg["train"]["weight_decay"])
                sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=cfg["train"]["lr"],
                                                            total_steps=cfg["train"]["epochs"] * len(dl_tr), pct_start=0.1)
            losses = []
            for x, y in dl_tr:
                x, y = x.to(device, non_blocking=True), y.to(device, non_blocking=True)
                if np.random.rand() < cfg["train"]["mixup_cutmix"]:
                    x, yt = cutmix(x, y, len(classes))
                else:
                    yt = None
                with torch.autocast("cuda", dtype=torch.float16, enabled=cfg["train"]["amp"]):
                    logits = model(x)
                    loss = crit(logits, yt if yt is not None else y)
                opt.zero_grad(set_to_none=True)
                scaler.scale(loss).backward()
                scaler.step(opt)
                scaler.update()
                if sched is not None:
                    sched.step()
                losses.append(loss.item())
            pv, yv = predict(model, dl_va, device)
            mv = metrics(pv, yv, classes)
            log(epoch=ep, loss=round(float(np.mean(losses)), 4), val_top1=mv["top1"], val_bal=mv["balanced_acc"],
                minutes=round((time.time() - t0) / 60, 1))
            if mv["balanced_acc"] > best:
                best, best_ep = mv["balanced_acc"], ep
                torch.save({"model": model.state_dict(), "cfg": cfg, "epoch": ep}, out / "best.pt")

        ck = torch.load(out / "best.pt", map_location=device)
        model.load_state_dict(ck["model"])
        pv, yv = predict(model, dl_va, device)
        pt, yt_ = predict(model, dl_te, device)
        thr = pick_threshold(pv, yv, cfg["eval"]["threshold_precision"])
        mt = metrics(pt, yt_, classes)
        acc_t = pt.max(1) >= thr["threshold"]
        mt["at_threshold"] = {
            "threshold": thr["threshold"], "coverage": round(float(acc_t.mean()), 4) if len(yt_) else 0.0,
            "precision": round(float((pt.argmax(1)[acc_t] == yt_[acc_t]).mean()), 4) if acc_t.any() else None,
        }
        res = {"best_epoch": best_ep, "val": metrics(pv, yv, classes), "test": mt, "threshold": thr,
               "counts": counts, "arch": cfg["model"]["arch"]}
        (out / "metrics.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
        with open(out / "errors.csv", "w", encoding="utf-8", newline="") as f:
            wr = csv.writer(f)
            wr.writerow(["file", "true", "pred", "conf", "source_url"])
            for (path, y, r), p in zip(ds_te.items, pt):
                if p.argmax() != y:
                    wr.writerow([r["file"], classes[y], classes[int(p.argmax())], round(float(p.max()), 3), r.get("source_url", "")])
        log(event="done", run=str(out), test_top1=mt["top1"], test_top3=mt["top3"], test_bal=mt["balanced_acc"],
            threshold=thr)


if __name__ == "__main__":
    main()
