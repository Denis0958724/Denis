"""Fine-tune the digit reader on queue-label cells of operator tables (T-080).

Two synthetic domains, one model: digits_v1 (device displays and generic text lines - the
charge_reader domain) and queue_text_v1 (queue label cells like operators print them - the
schedule_image_parser domain, where the shipped model reads 2/8, 3/8, 5/0). The batch mix keeps
the display domain alive; validation is reported per domain and the best checkpoint is chosen by
the worse of the two char_acc, so improving tables never costs displays. Real display photos
(D2b, split=test) are measured separately and never trained on.

Usage (from ml/): ../ml/.venv/Scripts/python.exe train_digits_tables.py --config configs/digits_tables.yaml
Writes runs/digits_tables-<time>/ with log.jsonl, best.pt and metrics.json. GPU under locks/gpu.lock.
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
from synth.chernihiv_cards import card_line_sample
from synth.chernihiv_cards import letterbox_gray as letterbox_gray_card
from synth.display import display_sample, letterbox_gray, line_sample
from synth.queue_text import letterbox_gray as letterbox_gray_qt
from synth.queue_text import queue_text_sample


def normalize(x_uint8: torch.Tensor) -> torch.Tensor:
    """uint8 [N,H,W] -> float [N,1,H,W] in -1..1 (the app does the same)."""
    return x_uint8.float().div(255.0).sub(0.5).div(0.5).unsqueeze(1)


DOMAIN_SEED = {"display": 1, "queue": 2, "cards": 3}  # stable per-domain seed, never Python's hash()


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


def build_domain_val(cfg, domain: str) -> tuple[torch.Tensor, list[str]]:
    """Fixed validation set of one domain, generated with its own seed (never trained on).

    The domain seed is a constant, not Python's hash(): hash() is randomized per process, so the
    "fixed" validation set would change between runs and the run could not be reproduced from the
    config alone.
    """
    rng = np.random.default_rng([cfg["data"]["val_seed"], DOMAIN_SEED[domain]])
    h, w = cfg["input"]["height"], cfg["input"]["width"]
    xs, ys = [], []
    for _ in range(cfg["data"]["val_size"]):
        if domain == "queue":
            img, lab = queue_text_sample(rng)
            xs.append(letterbox_gray_qt(img, h, w))
        elif domain == "cards":
            img, lab = card_line_sample(rng)
            xs.append(letterbox_gray_card(img, h, w))
        else:
            img, lab = display_sample(rng) if rng.random() < 0.6 else line_sample(rng)
            xs.append(letterbox_gray(img, h, w))
        ys.append(lab)
    return torch.from_numpy(np.stack(xs)), ys


def load_real_test(cfg) -> tuple[torch.Tensor, list[str]] | None:
    """Real display photos (D2b), test split only - measured, never trained on."""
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
    ap.add_argument("--config", default="configs/digits_tables.yaml")
    ap.add_argument("--steps", type=int, default=None)
    a = ap.parse_args()
    cfg = load_config(a.config)
    if a.steps:
        cfg["train"]["steps"] = a.steps
    seed_everything(cfg["seed"])
    out = run_dir(cfg["name"])
    (out / "config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    log = JsonLog(out / "log.jsonl")

    disp_x, disp_y = load_shards(cfg["data"]["shards_display"])
    queue_x, queue_y = load_shards(cfg["data"]["shards_queue"])
    disp_t = [torch.tensor(encode(s), dtype=torch.long) for s in disp_y]
    queue_t = [torch.tensor(encode(s), dtype=torch.long) for s in queue_y]
    card_name = cfg["data"].get("shards_cards")
    card_x, card_y, card_t = None, None, []
    if card_name:
        card_x, card_y = load_shards(card_name)
        card_t = [torch.tensor(encode(s), dtype=torch.long) for s in card_y]
    log(event="train_data", display=len(disp_y), queue=len(queue_y),
        cards=0 if card_y is None else len(card_y))
    val_disp = build_domain_val(cfg, "display")
    val_queue = build_domain_val(cfg, "queue")
    val_cards = build_domain_val(cfg, "cards") if card_y is not None else None
    real = load_real_test(cfg)
    log(event="val_ready", display=len(val_disp[1]), queue=len(val_queue[1]),
        cards=0 if val_cards is None else len(val_cards[1]),
        real_test=0 if real is None else len(real[1]))

    init_from = ROOT / "ml" / cfg["train"].get("init_from", "")
    with gpu_lock("train_digits_tables", wait_s=3600):
        device = "cuda"
        gen = torch.Generator(device=device).manual_seed(cfg["seed"])
        cpu_gen = torch.Generator().manual_seed(cfg["seed"])
        model = DigitCRNN(cfg["model"]["width"]).to(device)
        init_note = "from scratch"
        if init_from.is_file():
            ck = torch.load(init_from, map_location=device)
            state = ck.get("model", ck)
            model.load_state_dict(state)
            init_note = f"fine-tuned from {init_from.name}"
        log(event="model", params=sum(p.numel() for p in model.parameters()), init=init_note)
        opt = torch.optim.AdamW(model.parameters(), lr=cfg["train"]["lr"], weight_decay=cfg["train"]["weight_decay"])
        steps, bs = cfg["train"]["steps"], cfg["train"]["batch_size"]
        sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=cfg["train"]["lr"], total_steps=steps, pct_start=0.05)
        ctc = torch.nn.CTCLoss(blank=0, zero_infinity=True)
        scaler = torch.amp.GradScaler(enabled=cfg["train"]["amp"])
        qf = cfg["data"]["queue_fraction"]
        cf = cfg["data"].get("card_fraction", 0.0) if card_y is not None else 0.0
        best, t0 = -1.0, time.time()
        for step in range(1, steps + 1):
            r = float(torch.rand((), generator=cpu_gen).item())
            if cf and r < cf:
                n_cards, n_queue = bs, 0
            elif r < cf + qf:
                n_cards, n_queue = 0, bs
            else:
                n_cards, n_queue = 0, 0
            n_disp = bs - n_queue - n_cards
            idx_d = torch.randint(0, len(disp_y), (n_disp,), generator=cpu_gen) if n_disp else None
            idx_q = torch.randint(0, len(queue_y), (n_queue,), generator=cpu_gen) if n_queue else None
            idx_c = torch.randint(0, len(card_y), (n_cards,), generator=cpu_gen) if n_cards else None
            parts_x, parts_t = [], []
            if n_disp:
                parts_x.append(disp_x[idx_d])
                parts_t += [disp_t[i] for i in idx_d.tolist()]
            if n_queue:
                parts_x.append(queue_x[idx_q])
                parts_t += [queue_t[i] for i in idx_q.tolist()]
            if n_cards:
                parts_x.append(card_x[idx_c])
                parts_t += [card_t[i] for i in idx_c.tolist()]
            x = normalize(torch.cat(parts_x).to(device, non_blocking=True))
            x = gpu_augment(x, gen)
            lens = torch.tensor([len(t) for t in parts_t], dtype=torch.long)
            tg = torch.cat(parts_t)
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
            if step % cfg["train"]["eval_every"] == 0 or step == steps:
                m_disp = evaluate(model, val_disp[0], val_disp[1], device)
                m_queue = evaluate(model, val_queue[0], val_queue[1], device)
                m_cards = evaluate(model, val_cards[0], val_cards[1], device) if val_cards else None
                scores = [m_disp["char_acc"], m_queue["char_acc"]] + ([m_cards["char_acc"]] if m_cards else [])
                score = min(scores)  # no domain may suffer
                log(step=step, loss=round(float(loss.item()), 4), display_char=m_disp["char_acc"],
                    queue_char=m_queue["char_acc"], queue_seq=m_queue["seq_acc"],
                    cards_char=None if m_cards is None else m_cards["char_acc"],
                    cards_seq=None if m_cards is None else m_cards["seq_acc"],
                    score=round(score, 4), minutes=round((time.time() - t0) / 60, 1))
                if score > best:
                    best = score
                    torch.save({"model": model.state_dict(), "cfg": cfg, "step": step}, out / "best.pt")
        final = evaluate(model, val_disp[0], val_disp[1], device)
        final_q = evaluate(model, val_queue[0], val_queue[1], device)
        res = {"init": init_note, "val_display": final, "val_queue": final_q,
               "val_cards": None if val_cards is None else evaluate(model, val_cards[0], val_cards[1], device),
               "best_score": round(best, 4),
               "real_test": None if real is None else evaluate(model, real[0], real[1], device)}
        (out / "metrics.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
        log(event="done", run=str(out), **res)


if __name__ == "__main__":
    main()
