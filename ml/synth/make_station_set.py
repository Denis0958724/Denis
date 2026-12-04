"""T-083: shards of power-station panels for the digit reader (purely procedural, reads no image files).

Writes data/synth/<name>/shard_XXXX.npz in the digits format (x uint8 (N, 64, 192), y labels) with
display_sample(station_p=1.0), plus meta.json; shard i uses np.random.default_rng([seed, i]).
make_shards.py (zone of T-080) is not changed; the format is the same, so the digit trainers can read the set.
Measuring a model on these panels and on the real Bluetti photo: ml/eval_station_digits.py.

Usage (from ml/):
    .venv/Scripts/python.exe -m synth.make_station_set --name digits_station_val_v1 --shards 1 --per-shard 5000
"""
from __future__ import annotations

import argparse
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from synth.display import display_sample, letterbox_gray

ROOT = Path(__file__).resolve().parents[2]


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
    ap.add_argument("--name", default="digits_station_v1")
    ap.add_argument("--shards", type=int, default=3)
    ap.add_argument("--per-shard", type=int, default=10000)
    ap.add_argument("--seed", type=int, default=20261283)
    ap.add_argument("--procs", type=int, default=3)
    a = ap.parse_args()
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
