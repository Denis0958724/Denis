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


def confident_wrong_rate(model, x: torch.Tensor, device: str, threshold: float,
                         batch: int = 256) -> float:
    """T-091 domain 'wrong aiming': the reader sees a whole multi-row panel. The honest answer is
    no reading or a low-confidence one; any non-empty decode at or above `threshold` (the
    autosave confidence, D-017) would silently overwrite a real charge. Lower is better."""
    from nets.crnn import greedy_decode

    model.eval()
    dangerous = 0
    total = 0
    with torch.no_grad():
        for i in range(0, len(x), batch):
            xb = normalize(x[i:i + batch]).to(device)
            logp = model(xb).float()  # [N, T, C]: greedy_decode expects batch first (T-091 review fix)
            for text, conf in greedy_decode(logp.cpu()):
                total += 1
                if text and conf >= threshold:
                    dangerous += 1
    return dangerous / max(1, total)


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
    ton_x, ton_y = load_npz(dcfg["tonometer_shards"]) if dcfg.get("tonometer_shards") else (None, None)
    pn_tr_x, pn_tr_y = load_npz(dcfg["panel_shards"]) if dcfg.get("panel_shards") else (None, None)
    zm_x, zm_y = load_npz(dcfg["zoom_shards"]) if dcfg.get("zoom_shards") else (None, None)
    base_t = [torch.tensor(encode(s), dtype=torch.long) for s in base_y]
    st_t = [torch.tensor(encode(s), dtype=torch.long) for s in st_y]
    ton_t = [torch.tensor(encode(s), dtype=torch.long) for s in ton_y] if ton_y is not None else []
    # T-109: whole wrong-aimed panels are training negatives with an empty label, so the reader
    # learns to stay silent on them instead of only being judged on them at checkpoint selection.
    pn_tr_t = [torch.tensor(encode(s), dtype=torch.long) for s in pn_tr_y] if pn_tr_y is not None else []
    zm_t = [torch.tensor(encode(s), dtype=torch.long) for s in zm_y] if zm_y is not None else []
    log(event="train_data", base=len(base_y), station=len(st_y), station_frac=dcfg["station_frac"],
        tonometer=0 if ton_y is None else len(ton_y), tonometer_frac=dcfg.get("tonometer_frac", 0.0),
        panel=0 if pn_tr_y is None else len(pn_tr_y), panel_frac=dcfg.get("panel_frac", 0.0),
        zoom=0 if zm_y is None else len(zm_y), zoom_frac=dcfg.get("zoom_frac", 0.0))
    val_x, val_y = build_val(cfg)
    sv_x, sv_y = load_npz(dcfg["station_val"])
    k = dcfg["station_val_select"]
    sel_x, sel_y = sv_x[:k], sv_y[:k]
    pn_x, pn_y = load_npz(dcfg["panel_val"]) if dcfg.get("panel_val") else (None, None)
    tv_x, tv_y = load_npz(dcfg["tonometer_val"]) if dcfg.get("tonometer_val") else (None, None)
    real = load_real_test(cfg)
    log(event="val_ready", ordinary=len(val_y), station_select=len(sel_y),
        panel=0 if pn_x is None else len(pn_x), tonometer_val=0 if tv_x is None else len(tv_x),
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
        n_ton = round(bs * dcfg.get("tonometer_frac", 0.0))
        n_pan = round(bs * dcfg.get("panel_frac", 0.0)) if pn_tr_x is not None else 0
        n_zm = round(bs * dcfg.get("zoom_frac", 0.0)) if zm_x is not None else 0

        def record(step: int) -> float:
            m_ord = evaluate(model, val_x, val_y, device)
            m_st = evaluate(model, sel_x, sel_y, device)
            rec = {"step": step, "event": "eval", "ordinary": m_ord, "station_select": m_st}
            # T-091: the checkpoint must be safe on the wrong-aiming domain (no confident reading
            # of a whole panel) and must not lose the leading '1' of tonometer values.
            score = min(m_ord["seq_acc"], m_st["seq_acc"])
            if pn_x is not None:
                rate = confident_wrong_rate(model, pn_x, device, dcfg.get("autosave_conf", 0.95))
                rec["panel_confident_wrong"] = round(rate, 4)
                score = min(score, 1.0 - rate)
            if tv_x is not None:
                m_ton = evaluate(model, tv_x, tv_y, device)
                rec["tonometer_1xx"] = m_ton
                score = min(score, m_ton["seq_acc"])
            if real is not None:
                rec["real_d2b_info_only"] = evaluate(model, real[0], real[1], device)
            log(**rec)
            return score

        best = record(0)  # the starting model: a fine-tune must beat it on the worst domain to be kept
        torch.save({"model": model.state_dict(), "cfg": cfg, "step": 0, "score": best}, out / "best.pt")
        t0 = time.time()
        for step in range(1, steps + 1):
            n_base = bs - n_st - n_ton - n_pan - n_zm
            ib = torch.randint(0, len(base_y), (n_base,), generator=cpu_gen)
            ist = torch.randint(0, len(st_y), (n_st,), generator=cpu_gen)
            parts_x = [base_x[ib], st_x[ist]]
            parts_t = [base_t[i] for i in ib.tolist()] + [st_t[i] for i in ist.tolist()]
            if ton_x is not None:
                it = torch.randint(0, len(ton_y), (n_ton,), generator=cpu_gen)
                parts_x.append(ton_x[it])
                parts_t += [ton_t[i] for i in it.tolist()]
            if pn_tr_x is not None:
                ip = torch.randint(0, len(pn_tr_y), (n_pan,), generator=cpu_gen)
                parts_x.append(pn_tr_x[ip])
                parts_t += [pn_tr_t[i] for i in ip.tolist()]
            if zm_x is not None:
                iz = torch.randint(0, len(zm_y), (n_zm,), generator=cpu_gen)
                parts_x.append(zm_x[iz])
                parts_t += [zm_t[i] for i in iz.tolist()]
            x = torch.cat(parts_x)
            tg = parts_t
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
