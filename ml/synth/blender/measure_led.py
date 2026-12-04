"""T-084, measurement only: do the Blender LED renders help model 2a on real photos?

Fine-tunes of the shipped charge_led checkpoint, identical except for the data:
  A (control): led_v1 train only;
  B: led_v1 train + 80 % of the Blender LED renders, repeated so they are about 8 % of a batch.
Both arms run with the same seeds and schedule, so the difference is the renders, not the extra
training. Every arm is scored on
  - the led_v1 synthetic val (last 5 %, the shipped model's val, never trained on),
  - the held-out 20 % of the Blender renders (neither arm trains on them),
  - every verified real D2a strip (eval_charge_reader.evaluate_led_real on an FP32 ONNX export).
The shipped INT8 charge_led.onnx is scored on the same real strips as the reference.
Nothing goes to ml/models and the manifest is not touched; exports live in the scratch folder.

  cd ml; SVITLO_AGENT_ID=<id> .venv/Scripts/python.exe -X utf8 -m synth.blender.measure_led --out <dir>
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import torch
import torch.nn.functional as F
from common.utils import ML_DIR, ROOT, gpu_lock
from eval_charge_reader import evaluate_led_real, export_fp32_ascii
from nets.led_counter import TOTAL_MIN, LedCounter, LedCounterExport
from train_charge_led import evaluate, load_shards, to_input

SHIPPED_RUN = ML_DIR / "runs" / "charge_led-20261203-203458" / "best.pt"


def blender_split(holdout: float = 0.2):
    """First 80 % of the render crops for training, the last 20 % held out (frame order is by seed)."""
    x, y = load_shards("blender_v1/led")
    n_hold = round(len(x) * holdout)
    return (x[:-n_hold], y[:-n_hold]), (x[-n_hold:], y[-n_hold:])


def finetune(ck, xtr, ytr, seed: int, epochs: int, lr: float, device: str) -> LedCounter:
    cfg = ck["cfg"]
    model = LedCounter(cfg["model"]["dropout"], pretrained=False).to(device)
    model.load_state_dict(ck["model"])
    model.train()
    bs = cfg["train"]["batch_size"]
    steps_per = len(xtr) // bs
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=cfg["train"]["weight_decay"])
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=lr, total_steps=epochs * steps_per, pct_start=0.1)
    scaler = torch.amp.GradScaler()
    g = torch.Generator().manual_seed(seed)
    torch.manual_seed(seed)
    for _ in range(epochs):
        perm = torch.randperm(len(xtr), generator=g)
        for s in range(steps_per):
            idx = perm[s * bs:(s + 1) * bs]
            xb = to_input(xtr[idx].to(device, non_blocking=True))
            if torch.rand(1, generator=g).item() < 0.5:
                xb = xb.flip(-1)
            yb = ytr[idx].to(device)
            with torch.autocast("cuda", dtype=torch.float16):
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
    model.eval()
    return model


def real_scores(onnx_path: Path, h: int, w: int) -> dict:
    rep = evaluate_led_real(onnx_path, h, w)
    out = {k: {kk: v for kk, v in rep[k].items() if kk != "details"} for k in rep}
    out["errors"] = [
        {"file": d["file"], "gt": f"{d['gt_lit']}/{d.get('gt_total')}",
         "pred": f"{d['pred_lit']}/{d.get('pred_total')}"}
        for d in rep["wikimedia_test"]["details"] + rep["hunter_manual_clean"]["details"]
        if d["pred_lit"] != d["gt_lit"]
    ]
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--seeds", default="1,2")
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--lr", type=float, default=5e-4)
    ap.add_argument("--repeat", type=int, default=8)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    ck = torch.load(SHIPPED_RUN, map_location="cpu", weights_only=False)
    cfg = ck["cfg"]
    h, w = cfg["input"]["height"], cfg["input"]["width"]
    x, y = load_shards(cfg["data"]["shards"])
    n_val = int(len(x) * cfg["data"]["val_fraction"])
    xtr, ytr, xva, yva = x[:-n_val], y[:-n_val], x[-n_val:], y[-n_val:]
    (btr_x, btr_y), (bho_x, bho_y) = blender_split()
    arms = {
        "A_control": (xtr, ytr),
        "B_blender": (torch.cat([xtr] + [btr_x] * a.repeat), torch.cat([ytr] + [btr_y] * a.repeat)),
    }
    report: dict = {
        "shipped_ckpt": str(SHIPPED_RUN.relative_to(ROOT)), "epochs": a.epochs, "lr": a.lr, "repeat": a.repeat,
        "train_sizes": {k: len(v[0]) for k, v in arms.items()}, "blender_train": len(btr_x),
        "blender_holdout": len(bho_x), "synth_val": len(xva),
        "shipped_int8_real": real_scores(ROOT / "ml" / "models" / "charge_led.onnx", h, w),
        "runs": {},
    }
    with gpu_lock("t084_measure_led", wait_s=3600):
        device = "cuda"
        shipped = LedCounter(cfg["model"]["dropout"], pretrained=False).to(device)
        shipped.load_state_dict(ck["model"])
        report["shipped_torch"] = {"synth_val": evaluate(shipped, xva, yva, device),
                                   "blender_holdout": evaluate(shipped, bho_x, bho_y, device)}
        for seed in (int(s) for s in a.seeds.split(",")):
            for arm, (tx, ty) in arms.items():
                t0 = time.time()
                model = finetune(ck, tx, ty, seed, a.epochs, a.lr, device)
                onnx_path = out / f"{arm}_s{seed}.fp32.onnx"
                export_fp32_ascii(LedCounterExport(model.float().cpu()).eval(), torch.zeros(1, 3, h, w), onnx_path,
                                  "image", "probs")
                model.to(device)
                rec = {"synth_val": evaluate(model, xva, yva, device),
                       "blender_holdout": evaluate(model, bho_x, bho_y, device),
                       "real": real_scores(onnx_path, h, w), "minutes": round((time.time() - t0) / 60, 1)}
                report["runs"][f"{arm}_s{seed}"] = rec
                text = json.dumps(report, indent=1, ensure_ascii=False)
                (out / "measure_led.json").write_text(text, encoding="utf-8")
                r = rec["real"]["all_verified_real"]
                print(f"{arm} seed {seed}: synth_val lit {rec['synth_val']['lit_acc']} | blender_holdout lit "
                      f"{rec['blender_holdout']['lit_acc']} | real n={r['n']} lit {r['lit_acc']} total {r['total_acc']}"
                      f" | {rec['minutes']} min", flush=True)
    (out / "measure_led.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "runs"}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
