"""device_type acceptance: clean val/test + Denis's own photos (test-only) with TTA and calibration.

Scores an ONNX device_type model four ways on the same clean split:
  baseline        softmax(logits)
  hflip TTA       softmax(mean(logits, logits of the horizontally flipped input))
  calibrated      softmax(logits / T), T fitted on clean val only
  TTA+calibrated  softmax(mean logits / T), T fitted on clean val TTA logits

Reports top-1, top-3, ECE, confidence bands and the share of confident-but-wrong answers
(the N-18 style release rule: top-1 must not drop and confident-wrong must not grow).
Denis's own photos are printed per photo and never used for fitting; the script refuses to
use them if any of them appears in a train split.

Usage (from ml/):
  .venv/Scripts/python.exe eval_device_type_acceptance.py --onnx models/device_type.onnx
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import train_device_type as t
from eval_device_type_clean import train_files

from common.onnx_session import session_options
from common.utils import ML_DIR, ROOT, load_config

OWN_MARK = "processed/own/"


def softmax(z: np.ndarray) -> np.ndarray:
    e = np.exp(z - z.max(1, keepdims=True))
    return e / e.sum(1, keepdims=True)


def onnx_logits(sess, x: np.ndarray) -> np.ndarray:
    name = sess.get_inputs()[0].name
    out = []
    for i in range(0, len(x), 32):
        out.append(sess.run(None, {name: x[i:i + 32].astype(np.float32)})[0])
    return np.concatenate(out)


def ece(probs: np.ndarray, ys: np.ndarray, bins: int = 15) -> float:
    conf, pred = probs.max(1), probs.argmax(1)
    edges = np.linspace(0, 1, bins + 1)
    e = 0.0
    for lo, hi in zip(edges[:-1], edges[1:], strict=False):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            e += m.mean() * abs((pred[m] == ys[m]).mean() - conf[m].mean())
    return float(e)


def report(probs: np.ndarray, ys: np.ndarray, threshold: float) -> dict:
    pred = probs.argmax(1)
    conf = probs.max(1)
    top3 = np.argsort(-probs, 1)[:, :3]
    out = {
        "n": int(len(ys)),
        "top1": round(float((pred == ys).mean()), 4),
        "top3": round(float(np.mean([y in r for y, r in zip(ys, top3, strict=False)])), 4),
        "ece": round(ece(probs, ys), 4),
        "confident_wrong": round(float(((conf >= threshold) & (pred != ys)).mean()), 4),
        "bands": {},
    }
    edges = [(0.0, 0.3), (0.3, threshold), (threshold, 1.01)]
    for lo, hi in edges:
        m = (conf >= lo) & (conf < hi)
        out["bands"][f"{lo:.2f}-{hi:.2f}"] = {
            "coverage": round(float(m.mean()), 4),
            "accuracy": round(float((pred[m] == ys[m]).mean()), 4) if m.any() else None,
        }
    return out


def fit_temperature(logits: np.ndarray, ys: np.ndarray) -> float:
    """Temperature with the lowest NLL on the given split (val only by the caller)."""
    best_t, best_nll = 1.0, float("inf")
    for temp in np.arange(0.5, 5.01, 0.05):
        p = softmax(logits / temp)
        nll = -np.log(np.clip(p[np.arange(len(ys)), ys], 1e-12, 1)).mean()
        if nll < best_nll:
            best_t, best_nll = float(temp), float(nll)
    return round(best_t, 2)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/device_type.yaml")
    ap.add_argument("--commits", nargs="+", default=["8845c35", "8ff17f1", "3c4f6d4"])
    ap.add_argument("--extra-train", nargs="*", default=[])
    ap.add_argument("--onnx", default="models/device_type.onnx")
    ap.add_argument("--threshold", type=float, default=0.65)
    ap.add_argument("--out", default=str(ROOT / "data" / "_review" / "p4v9" / "device_type_acceptance.json"))
    a = ap.parse_args()

    import onnxruntime as ort

    cfg = load_config(ML_DIR / a.config)
    classes = cfg["classes"]
    size = cfg["input"]["size"]
    rows = t.load_rows(cfg)
    seen = train_files(a.commits, a.extra_train)
    own = [r for r in rows if OWN_MARK in r["file"]]
    if any(r["split"] != "test" for r in own):
        raise SystemExit("OWN PHOTOS ARE NOT TEST-ONLY - refusing to score them")
    if any(r["file"] in seen for r in own):
        raise SystemExit("an OWN PHOTO appears in a train manifest - refusing to score it")
    data = {}
    for split in ("val", "test"):
        clean = [r for r in rows if r["split"] == split and r["file"] not in seen]
        data[split] = t.ManifestDataset(clean, classes, cfg["data"]["cache_side"], t.transforms(size, False))
    own_ds = t.ManifestDataset(own, classes, cfg["data"]["cache_side"], t.transforms(size, False))

    sess = ort.InferenceSession(str(ML_DIR / a.onnx), session_options(), providers=["CPUExecutionProvider"])

    def tensors(ds):
        xs, ys = [], []
        for i in range(len(ds)):
            x, y = ds[i]
            xs.append(x.numpy())
            ys.append(y)
        return np.stack(xs), np.array(ys)

    xv, yv = tensors(data["val"])
    xt, yt = tensors(data["test"])
    zo_v, zo_t = onnx_logits(sess, xv), onnx_logits(sess, xt)
    zf_v, zf_t = onnx_logits(sess, xv[:, :, :, ::-1].copy()), onnx_logits(sess, xt[:, :, :, ::-1].copy())
    zv, zt = (zo_v + zf_v) / 2, (zo_t + zf_t) / 2
    tv, tt = fit_temperature(zo_v, yv), fit_temperature(zv, yv)

    res = {"onnx": a.onnx, "threshold": a.threshold, "temperatures": {"baseline": tv, "tta": tt}, "splits": {}}
    for split, z0, z1, ys in (("val", zo_v, zv, yv), ("test", zo_t, zt, yt)):
        res["splits"][split] = {
            "baseline": report(softmax(z0), ys, a.threshold),
            "hflip_tta": report(softmax(z1), ys, a.threshold),
            "calibrated": report(softmax(z0 / tv), ys, a.threshold),
            "tta_calibrated": report(softmax(z1 / tt), ys, a.threshold),
        }
    xo, yo = tensors(own_ds)
    zo_o, zf_o = onnx_logits(sess, xo), onnx_logits(sess, xo[:, :, :, ::-1].copy())
    zo_tt = (zo_o + zf_o) / 2
    res["own_photos"] = []
    for i, row in enumerate(own_ds.items):
        _, y, meta = row
        variants = {
            "baseline": softmax(zo_o[i:i + 1])[0],
            "hflip_tta": softmax(zo_tt[i:i + 1])[0],
            "calibrated": softmax(zo_o[i:i + 1] / tv)[0],
            "tta_calibrated": softmax(zo_tt[i:i + 1] / tt)[0],
        }
        entry = {"file": Path(meta["file"]).name, "true": classes[y]}
        for k, p in variants.items():
            order = np.argsort(-p)[:3]
            entry[k] = {"top1": classes[order[0]], "conf": round(float(p[order[0]]), 3),
                        "top3": [f"{classes[j]} {p[j]:.2f}" for j in order]}
        res["own_photos"].append(entry)

    r = res["splits"]["test"]
    base = r["baseline"]
    print(f"temperature: baseline {tv}, tta {tt} (fitted on val)")
    print(f"{'variant':16} {'top1':>6} {'top3':>6} {'ece':>6} {'conf-wrong':>10}")
    for k in ("baseline", "hflip_tta", "calibrated", "tta_calibrated"):
        m = r[k]
        print(f"{k:16} {m['top1']:6.4f} {m['top3']:6.4f} {m['ece']:6.4f} {m['confident_wrong']:10.4f}")
    print("\nrelease rule per variant (N-18 style): top1 >= baseline and confident_wrong <= baseline")
    for k in ("hflip_tta", "calibrated", "tta_calibrated"):
        m = r[k]
        ok = m["top1"] >= base["top1"] and m["confident_wrong"] <= base["confident_wrong"]
        print(f"  {k:16} {'PASS' if ok else 'FAIL'}  d_top1 {m['top1'] - base['top1']:+.4f}  "
              f"d_conf_wrong {m['confident_wrong'] - base['confident_wrong']:+.4f}")
    print("\nown photos (test-only, true class from the manifest):")
    for e in res["own_photos"]:
        b, c = e["baseline"], e["calibrated"]
        print(f"  {e['file'][:44]:44} true={e['true']:13} "
              f"base={b['top1']} {b['conf']:.2f}  cal={c['top1']} {c['conf']:.2f}")

    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nfull report: {a.out}")


if __name__ == "__main__":
    main()
