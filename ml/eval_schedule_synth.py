"""Sanity check of the schedule parser on synthetic tables with exact ground truth.

Usage (from ml/): ../ml/.venv/Scripts/python.exe eval_schedule_synth.py --n 200 --seed 99
Reports cell accuracy per degradation and per layout/style, so regressions are visible quickly.
Synthetic numbers are never reported as the model's quality; the real test is eval_schedule_parser.py.
"""
from __future__ import annotations

import argparse
from collections import defaultdict

import numpy as np

from schedparse.parse import parse_image
from synth.tables import table_sample


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--seed", type=int, default=99)
    ap.add_argument("--degrade", default="random")
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    acc = defaultdict(lambda: [0, 0, 0, 0])  # cells_ok, cells, found, images
    for _ in range(a.n):
        img, truth = table_sample(rng, a.degrade)
        res = parse_image(img)
        for key in (f"degrade={truth['degrade']}", f"layout={truth['layout']}", f"style={truth['style']}",
                    f"rules={truth['rules']}", "ALL"):
            s = acc[key]
            s[3] += 1
            s[2] += int(bool(res.queues))
            for q, t in truth["queues"].items():
                p = res.queues.get(q)
                s[1] += len(t)
                if p:
                    s[0] += sum(x == y for x, y in zip(p, t))
    for k in sorted(acc):
        ok, n, found, imgs = acc[k]
        print(f"{k:28s} images={imgs:4d} found={found / imgs:.3f} cell_acc={ok / max(1, n):.4f}")


if __name__ == "__main__":
    main()
