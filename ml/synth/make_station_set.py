"""T-083: power-station panels for the digit reader.

    measure  run the shipped ml/models/digits.onnx on N synthetic station panels, N ordinary synthetic displays and
             the real Bluetti AC50B photo of D2b test (crop by its annotation and the wider crop from the T-033
             review). Measurement only: nothing is tuned on the real photo.
    gen      write shards in the digits format (x uint8 (N, 64, 192), y labels) with display_sample(station_p=1.0):
             data/synth/<name>/shard_XXXX.npz + meta.json; shard i uses np.random.default_rng([seed, i]).

make_shards.py (zone of T-080) is not changed; the shard format is the same, so train_digits*.py can read the set.
Usage (from ml/):
    .venv/Scripts/python.exe -m synth.make_station_set measure --n 600
    .venv/Scripts/python.exe -m synth.make_station_set gen --name digits_station_v1 --shards 3 --per-shard 10000
"""
from __future__ import annotations

import argparse
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image

from synth.display import CHARSET, display_sample, letterbox_gray

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "ml" / "models"


def _session():
    import onnxruntime as ort
    so = ort.SessionOptions()
    so.log_severity_level = 3
    return ort.InferenceSession((MODELS / "digits.onnx").read_bytes(), so, providers=["CPUExecutionProvider"])


def read(sess, crops: list[np.ndarray]) -> list[tuple[str, float]]:
    """Preprocess as in ml/models/manifest.json (letterbox gray 64x192, (x/255-0.5)/0.5), CTC greedy decode."""
    out = []
    for c in crops:
        g = letterbox_gray(c, 64, 192).astype(np.float32) / 255.0
        lp = sess.run(None, {"image": ((g - 0.5) / 0.5)[None, None]})[0][0]  # (T, 15)
        best = lp.argmax(axis=1)
        p = np.exp(lp.max(axis=1))
        text, conf, prev = [], 1.0, 0
        for k, b in zip(best, p, strict=True):
            if k != 0 and k != prev:
                text.append(CHARSET[k - 1])
                conf = min(conf, float(b))
            prev = k
        out.append(("".join(text), conf if text else 0.0))
    return out


def measure(n: int) -> dict:
    sess = _session()
    res = {}
    for name, p in (("station", 1.0), ("ordinary", 0.0)):
        rng = np.random.default_rng([8300, int(p * 10)])
        imgs, labs = [], []
        for _ in range(n):
            img, lab = display_sample(rng, station_p=p)
            imgs.append(img)
            labs.append(lab)
        pred = read(sess, imgs)
        ok = [pt == lab for (pt, _), lab in zip(pred, labs, strict=True)]
        num_ok = [pt.rstrip("%") == lab.rstrip("%") for (pt, _), lab in zip(pred, labs, strict=True)]
        hi = [c >= 0.95 for _, c in pred]
        wrong_hi = sum(1 for o, h in zip(num_ok, hi, strict=True) if h and not o)
        res[name] = {"n": n, "seq_acc": round(float(np.mean(ok)), 4), "number_acc": round(float(np.mean(num_ok)), 4),
                     "wrong_with_conf_ge_0.95": wrong_hi,
                     "examples_wrong": [(lab, pt, round(c, 3)) for (pt, c), lab, o in
                                        zip(pred, labs, num_ok, strict=True) if not o][:8]}
    # real Bluetti AC50B, 81 % (own photo, D2b test): processed copy + display_bbox, and the wide crop of the review
    ann = json.loads((ROOT / "ml/datasets/charge_display/annotations/"
                      "own_2026-12-03_home__station_bluetti-ac50b_81_01.json").read_text(encoding="utf-8"))
    im = np.asarray(Image.open(ROOT / ann["source_image"]).convert("RGB"))
    x, y, w, h = ann["display_bbox"]
    m = 0.1
    tight = im[max(0, int(y - m * h)):int(y + h * (1 + m)), max(0, int(x - m * w)):int(x + w * (1 + m))]
    orig = ROOT / "data/own_photos/2026-12-03_home/station_bluetti-ac50b_81_01.jpg"
    crops, names = [tight], ["display_bbox+10%"]
    if orig.exists():
        o = np.asarray(Image.open(orig).convert("RGB"))
        crops.append(o[570:900, 950:1370])
        names.append("review wide crop [950,570,1370,900]")
    res["real_bluetti_81"] = {nm: read(sess, [c])[0] for nm, c in zip(names, crops, strict=True)}
    return res


def _shard(args) -> str:
    name, idx, n, seed = args
    out = ROOT / "data" / "synth" / name / f"shard_{idx:04d}.npz"
    if out.exists():
        return f"skip {out.name}"
    rng = np.random.default_rng([seed, idx])
    xs = np.empty((n, 64, 192), np.uint8)
    ys = []
    for i in range(n):
        img, lab = display_sample(rng, station_p=1.0)
        xs[i] = letterbox_gray(img, 64, 192)
        ys.append(lab)
    tmp = out.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, x=xs, y=np.array(ys))
    tmp.replace(out)
    return f"ok {out.name}"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("measure")
    m.add_argument("--n", type=int, default=600)
    g = sub.add_parser("gen")
    g.add_argument("--name", default="digits_station_v1")
    g.add_argument("--shards", type=int, default=3)
    g.add_argument("--per-shard", type=int, default=10000)
    g.add_argument("--seed", type=int, default=20261283)
    g.add_argument("--procs", type=int, default=3)
    a = ap.parse_args()
    if a.cmd == "measure":
        print(json.dumps(measure(a.n), indent=1, ensure_ascii=False))
        return 0
    d = ROOT / "data" / "synth" / a.name
    d.mkdir(parents=True, exist_ok=True)
    meta = {"kind": "digits", "generator": "synth.make_station_set (display_sample station_p=1.0)",
            "seed": a.seed, "per_shard": a.per_shard, "shards": a.shards}
    (d / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    with Pool(a.procs) as p:
        for r in p.imap_unordered(_shard, [(a.name, i, a.per_shard, a.seed) for i in range(a.shards)]):
            print(r, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
