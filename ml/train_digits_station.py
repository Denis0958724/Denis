"""T-083: fine-tune the Model 2 digit reader with power-station panels (ring gauge, side watts with ghost zeros).

Starts from `init_from` (the checkpoint of the shipped ml/models/digits.onnx), trains on its original shards plus
`station_frac` of every batch from the station shards (synth/make_station_set.py). Checkpoint selection uses only
synthetic validation: the worst of (ordinary displays and lines, station panels 0..station_val_select). Real D2b test
photos are logged for information and never used for selection. Export and the decision to replace digits.onnx are
separate steps (eval_station_digits.py and eval_charge_reader.evaluate_digits_real before and after).

Usage (from ml/, with SVITLO_AGENT_ID set for locks/gpu.lock):
    .venv/Scripts/python.exe train_digits_station.py --config configs/digits_station.yaml
"""
from __future__ import annotations

import argparse
import json
import time

import numpy as np
import torch

from common.utils import ML_DIR, ROOT, JsonLog, gpu_lock, load_config, run_dir, seed_everything
from nets.crnn import DigitCRNN, encode
from train_digits import build_val, evaluate, gpu_augment, load_real_test, normalize


def load_npz(dirname: str, limit: int | None = None) -> tuple[torch.Tensor, list[str]]:
    d = ROOT / "data" / "synth" / dirname
    files = [f for f in sorted(d.glob("shard_*.npz")) if not f.name.endswith(".tmp.npz")][:limit]
    if not files:
        raise FileNotFoundError(f"no shards in {d}")
    xs, ys = [], []
    for f in files:
        z = np.load(f)
        xs.append(z["x"])
        ys += [str(s) for s in z["y"]]
    return torch.from_numpy(np.concatenate(xs)), ys


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/digits_station.yaml")
    ap.add_argument("--steps", type=int, default=None)
    a = ap.parse_args()
    cfg = load_config(a.config)
    if a.steps:
        cfg["train"]["steps"] = a.steps
    seed_everything(cfg["seed"])
    out = run_dir(cfg["name"])
    (out / "config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    log = JsonLog(out / "log.jsonl")
    dcfg = cfg["data"]

    base_x, base_y = load_npz(dcfg["shards"], dcfg.get("shard_limit"))
    st_x, st_y = load_npz(dcfg["station_shards"])
    base_t = [torch.tensor(encode(s), dtype=torch.long) for s in base_y]
    st_t = [torch.tensor(encode(s), dtype=torch.long) for s in st_y]
    log(event="train_data", base=len(base_y), station=len(st_y), station_frac=dcfg["station_frac"])
    val_x, val_y = build_val(cfg)
    sv_x, sv_y = load_npz(dcfg["station_val"])
    k = dcfg["station_val_select"]
    sel_x, sel_y = sv_x[:k], sv_y[:k]
    real = load_real_test(cfg)
    log(event="val_ready", ordinary=len(val_y), station_select=len(sel_y),
        real_test=0 if real is None else len(real[1]))

    with gpu_lock("train_digits_station", wait_s=3600):
        device = "cuda"
        gen = torch.Generator(device=device).manual_seed(cfg["seed"])
        cpu_gen = torch.Generator().manual_seed(cfg["seed"])
        model = DigitCRNN(cfg["model"]["width"]).to(device)
        ck = torch.load(ML_DIR / cfg["init_from"], map_location="cpu")
        model.load_state_dict(ck["model"])
        opt = torch.optim.AdamW(model.parameters(), lr=cfg["train"]["lr"], weight_decay=cfg["train"]["weight_decay"])
        steps, bs = cfg["train"]["steps"], cfg["train"]["batch_size"]
        sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=cfg["train"]["lr"], total_steps=steps, pct_start=0.1)
        ctc = torch.nn.CTCLoss(blank=0, zero_infinity=True)
        scaler = torch.amp.GradScaler(enabled=cfg["train"]["amp"])
        n_st = round(bs * dcfg["station_frac"])

        def record(step: int) -> float:
            m_ord = evaluate(model, val_x, val_y, device)
            m_st = evaluate(model, sel_x, sel_y, device)
            rec = {"step": step, "event": "eval", "ordinary": m_ord, "station_select": m_st}
            if real is not None:
                rec["real_d2b_info_only"] = evaluate(model, real[0], real[1], device)
            log(**rec)
            return min(m_ord["seq_acc"], m_st["seq_acc"])

        best = record(0)  # the starting model: a fine-tune must beat it on the worst domain to be kept
        torch.save({"model": model.state_dict(), "cfg": cfg, "step": 0, "score": best}, out / "best.pt")
        t0 = time.time()
        for step in range(1, steps + 1):
            ib = torch.randint(0, len(base_y), (bs - n_st,), generator=cpu_gen)
            ist = torch.randint(0, len(st_y), (n_st,), generator=cpu_gen)
            x = torch.cat([base_x[ib], st_x[ist]])
            tg = [base_t[i] for i in ib.tolist()] + [st_t[i] for i in ist.tolist()]
            x = gpu_augment(normalize(x.to(device, non_blocking=True)), gen)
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
                log(step=step, loss=round(loss.item(), 4), lr=round(sched.get_last_lr()[0], 7),
                    sps=round(step * bs / (time.time() - t0), 1))
            if step % cfg["train"]["eval_every"] == 0 or step == steps:
                score = record(step)
                if score > best:
                    best = score
                    torch.save({"model": model.state_dict(), "cfg": cfg, "step": step, "score": score},
                               out / "best.pt")
        torch.save({"model": model.state_dict(), "cfg": cfg, "step": steps}, out / "last.pt")
        log(event="done", best_worst_domain_seq_acc=best, minutes=round((time.time() - t0) / 60, 1), run=str(out))


if __name__ == "__main__":
    main()
