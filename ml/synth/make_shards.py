"""Pre-generate synthetic training sets as uint8 shards, in parallel and reproducibly.

Each shard i is generated with numpy seed [base_seed, i], so any shard can be regenerated alone.
Output: data/synth/<name>/shard_XXXX.npz with arrays `x` (N, H, W) uint8 and `y` (labels).

Usage (from ml/):
  ../ml/.venv/Scripts/python.exe -m synth.make_shards digits --shards 20 --per-shard 10000
  ../ml/.venv/Scripts/python.exe -m synth.make_shards led --name led_v2 --shards 10 \
      --per-shard 6000 --seed 20261204 --honest-led
"""
from __future__ import annotations

import argparse
import json
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def _digits_shard(args) -> str:
    name, idx, n, seed, display_fraction, h, w = args
    from synth.display import display_sample, letterbox_gray, line_sample
    out = ROOT / "data" / "synth" / name / f"shard_{idx:04d}.npz"
    if out.exists():
        return f"skip {out.name}"
    rng = np.random.default_rng([seed, idx])
    xs = np.empty((n, h, w), np.uint8)
    ys = []
    for i in range(n):
        img, lab = display_sample(rng) if rng.random() < display_fraction else line_sample(rng)
        xs[i] = letterbox_gray(img, h, w)
        ys.append(lab)
    tmp = out.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, x=xs, y=np.array(ys))
    tmp.replace(out)
    return f"ok {out.name}"


def _queue_text_shard(args) -> str:
    """Queue-label cell crops for the table-text OCR domain (T-080). Same npz format as digits."""
    name, idx, n, seed, h, w = args
    from synth.queue_text import letterbox_gray, queue_text_sample
    out = ROOT / "data" / "synth" / name / f"shard_{idx:04d}.npz"
    if out.exists():
        return f"skip {out.name}"
    rng = np.random.default_rng([seed, idx])
    xs = np.empty((n, h, w), np.uint8)
    ys = []
    for i in range(n):
        img, lab = queue_text_sample(rng)
        xs[i] = letterbox_gray(img, h, w)
        ys.append(lab)
    tmp = out.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, x=xs, y=np.array(ys))
    tmp.replace(out)
    return f"ok {out.name}"

def _card_line_shard(args) -> str:
    """Interval lines in the Chernihiv card style (T-088). Same npz format as digits."""
    name, idx, n, seed, h, w = args
    from synth.chernihiv_cards import card_line_sample, letterbox_gray
    out = ROOT / "data" / "synth" / name / f"shard_{idx:04d}.npz"
    if out.exists():
        return f"skip {out.name}"
    rng = np.random.default_rng([seed, idx])
    xs = np.empty((n, h, w), np.uint8)
    ys = []
    for i in range(n):
        img, lab = card_line_sample(rng)
        xs[i] = letterbox_gray(img, h, w)
        ys.append(lab)
    tmp = out.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, x=xs, y=np.array(ys))
    tmp.replace(out)
    return f"ok {out.name}"


def _tonometer_shard(args) -> str:
    """T-091: tonometer-style lines with systolic 100-199 (the leading '1' was being lost)."""
    name, idx, n, seed, h, w = args
    from synth.display import letterbox_gray, tonometer_line_sample
    out = ROOT / "data" / "synth" / name / f"shard_{idx:04d}.npz"
    if out.exists():
        return f"skip {out.name}"
    rng = np.random.default_rng([seed, idx])
    xs = np.empty((n, h, w), np.uint8)
    ys = []
    for i in range(n):
        img, lab = tonometer_line_sample(rng)
        xs[i] = letterbox_gray(img, h, w)
        ys.append(lab)
    tmp = out.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, x=xs, y=np.array(ys))
    tmp.replace(out)
    return f"ok {out.name}"


def _panel_shard(args) -> str:
    """T-091 validation: whole multi-row panels squeezed into the reader frame (wrong aiming).
    The label is empty - a confident non-empty decode here is a dangerous error."""
    name, idx, n, seed, h, w = args
    from synth.display import full_panel_sample, letterbox_gray
    out = ROOT / "data" / "synth" / name / f"shard_{idx:04d}.npz"
    if out.exists():
        return f"skip {out.name}"
    rng = np.random.default_rng([seed, idx])
    xs = np.empty((n, h, w), np.uint8)
    ys = []
    for i in range(n):
        img, lab = full_panel_sample(rng)
        xs[i] = letterbox_gray(img, h, w)
        ys.append(lab)
    tmp = out.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, x=xs, y=np.array(ys))
    tmp.replace(out)
    return f"ok {out.name}"


def _station_zoom_shard(args) -> str:
    """T-112: photo crops around the percent of a station panel, label = percent text."""
    name, idx, n, seed, h, w = args
    from synth.display import letterbox_gray, station_zoom_sample
    out = ROOT / "data" / "synth" / name / f"shard_{idx:04d}.npz"
    if out.exists():
        return f"skip {out.name}"
    rng = np.random.default_rng([seed, idx])
    xs = np.empty((n, h, w), np.uint8)
    ys = []
    for i in range(n):
        img, lab = station_zoom_sample(rng)
        xs[i] = letterbox_gray(img, h, w)
        ys.append(lab)
    tmp = out.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, x=xs, y=np.array(ys))
    tmp.replace(out)
    return f"ok {out.name}"


def _led_shard(args) -> str:
    name, idx, n, seed, h, w, honest = args
    from synth.led import led_sample, letterbox_rgb
    out = ROOT / "data" / "synth" / name / f"shard_{idx:04d}.npz"
    if out.exists():
        return f"skip {out.name}"
    rng = np.random.default_rng([seed, idx])
    xs = np.empty((n, h, w, 3), np.uint8)
    meta = np.empty((n, 3), np.int16)  # total, lit, total_visible
    for i in range(n):
        img, total, lit, vis = led_sample(rng, honest=honest)
        xs[i] = letterbox_rgb(img, h, w)
        meta[i] = (total, lit, int(vis))
    tmp = out.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, x=xs, y=meta)
    tmp.replace(out)
    return f"ok {out.name}"


def letterbox_pair(img: np.ndarray, masks: np.ndarray, out_h: int, out_w: int) -> tuple[np.ndarray, np.ndarray]:
    """Letterbox an image (median border fill) and its masks (zero fill). Thin boundary masks are
    resized by area and thresholded so that one-pixel rules survive downscaling."""
    import cv2
    h, w = img.shape[:2]
    s = min(out_h / h, out_w / w)
    nh, nw = max(1, round(h * s)), max(1, round(w * s))
    im = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
    b = cv2.resize(masks[..., :2].astype(np.float32), (nw, nh), interpolation=cv2.INTER_AREA)
    b = (b > 0.15).astype(np.uint8)
    st = cv2.resize(masks[..., 2], (nw, nh), interpolation=cv2.INTER_NEAREST)
    m = np.concatenate([b, st[..., None]], axis=2)
    border = np.concatenate([im[0], im[-1], im[:, 0], im[:, -1]])
    fill = tuple(int(v) for v in np.median(border, axis=0))
    top, left = (out_h - nh) // 2, (out_w - nw) // 2
    im = cv2.copyMakeBorder(im, top, out_h - nh - top, left, out_w - nw - left, cv2.BORDER_CONSTANT, value=fill)
    m = cv2.copyMakeBorder(m, top, out_h - nh - top, left, out_w - nw - left, cv2.BORDER_CONSTANT, value=(0, 0, 0))
    return im, m


def _tables_shard(args) -> str:
    """Tables are big, so every sample is its own pair of files: <i>.jpg and <i>_m.png."""
    import cv2
    name, idx, n, seed, h, w = args
    from synth.tables import table_sample
    d = ROOT / "data" / "synth" / name
    done = d / f"shard_{idx:04d}.done"
    if done.exists():
        return f"skip {idx}"
    rng = np.random.default_rng([seed, idx])
    for i in range(n):
        img, _, masks = table_sample(rng, with_masks=True)
        im, m = letterbox_pair(img, masks, h, w)
        stem = d / f"{idx:04d}_{i:04d}"
        ok, buf = cv2.imencode(".jpg", cv2.cvtColor(im, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])
        buf.tofile(str(stem) + ".jpg")
        cv2.imencode(".png", m)[1].tofile(str(stem) + "_m.png")
    done.write_text("ok", encoding="utf-8")
    return f"ok {idx}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["digits", "led", "tables", "queue_text", "card_line",
                                     "tonometer_1xx", "panel_wrong_aim", "station_zoom"])
    ap.add_argument("--name", default=None)
    ap.add_argument("--shards", type=int, default=20)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--per-shard", type=int, default=10000)
    ap.add_argument("--seed", type=int, default=20261202)
    ap.add_argument("--procs", type=int, default=8)
    ap.add_argument("--h", type=int, default=None)
    ap.add_argument("--w", type=int, default=None)
    ap.add_argument("--honest-led", action="store_true",
                    help="LED sets only: label lit/total_visible on the finished photo (T-082, led_v2)")
    a = ap.parse_args()
    name = a.name or f"{a.kind}_v1"
    (ROOT / "data" / "synth" / name).mkdir(parents=True, exist_ok=True)
    meta = {"kind": a.kind, "name": name, "seed": a.seed,
            "per_shard": a.per_shard, "shards": a.shards + a.start}
    if a.kind == "led":
        meta["honest_led"] = a.honest_led
    (ROOT / "data" / "synth" / name / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    if a.kind == "digits":
        jobs = [(name, i, a.per_shard, a.seed, 0.6, a.h or 64, a.w or 192) for i in range(a.start, a.start + a.shards)]
        fn = _digits_shard
    elif a.kind == "queue_text":
        jobs = [(name, i, a.per_shard, a.seed, a.h or 64, a.w or 192) for i in range(a.start, a.start + a.shards)]
        fn = _queue_text_shard
    elif a.kind == "card_line":
        jobs = [(name, i, a.per_shard, a.seed, a.h or 64, a.w or 192) for i in range(a.start, a.start + a.shards)]
        fn = _card_line_shard
    elif a.kind == "tonometer_1xx":
        jobs = [(name, i, a.per_shard, a.seed, a.h or 64, a.w or 192) for i in range(a.start, a.start + a.shards)]
        fn = _tonometer_shard
    elif a.kind == "panel_wrong_aim":
        jobs = [(name, i, a.per_shard, a.seed, a.h or 64, a.w or 192) for i in range(a.start, a.start + a.shards)]
        fn = _panel_shard
    elif a.kind == "station_zoom":
        jobs = [(name, i, a.per_shard, a.seed, a.h or 64, a.w or 192) for i in range(a.start, a.start + a.shards)]
        fn = _station_zoom_shard
    elif a.kind == "led":
        jobs = [(name, i, a.per_shard, a.seed, a.h or 80, a.w or 240, a.honest_led)
                for i in range(a.start, a.start + a.shards)]
        fn = _led_shard
    else:
        jobs = [(name, i, a.per_shard, a.seed, a.h or 512, a.w or 768) for i in range(a.start, a.start + a.shards)]
        fn = _tables_shard
    t0 = time.time()
    with Pool(a.procs) as p:
        for r in p.imap_unordered(fn, jobs):
            print(r, f"{time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
