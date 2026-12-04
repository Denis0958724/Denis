"""Synthetic LED charge indicators (power banks, power stations, lamps).

`led_sample(rng)` returns (rgb_crop, total, lit, total_visible):
- total: number of indicator positions (2..5);
- lit: how many are on (0..total), lit positions are contiguous from one end;
- total_visible: whether unlit positions are visible at all (often they are hidden behind dark
  plastic, then only the lit count can be learned and the app takes the total from the device
  profile or the catalog).

`led_sample(rng, honest=True)` (T-082) keeps the same pictures but decides the labels on the
finished photo: unlit positions that disappear in a dark room are not labelled visible, segments
that a blown-out frame does not show are not labelled lit, and flat frames get 0/0. The generator
creates LED v2 with this mode; led_v1 stayed on the legacy labels and is still reproducible.

The crop imitates the in-app guide frame: wider than tall, the strip roughly centred, rotated up
to about 20 degrees, sometimes vertical. Run `python -m synth.led --preview 48` from ml/.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np
from common import aug

ROOT = Path(__file__).resolve().parents[2]

LED_RGB = {
    "blue": (60, 140, 255), "white": (235, 240, 255), "green": (60, 230, 90),
    "red": (255, 50, 40), "cyan": (60, 230, 230), "amber": (255, 170, 30),
}
BODY = [(22, 22, 24), (40, 40, 44), (232, 232, 230), (205, 207, 210), (130, 132, 136),
        (30, 45, 80), (200, 60, 50), (240, 140, 40), (70, 90, 70), (180, 160, 130), (90, 60, 120)]

# Honest visibility rules (T-082), colour distance in the CIE Lab space of the finished crop.
MIN_LIT_DIST = 6.0         # a lit segment must differ from the case by at least this much
MIN_UNLIT_DIST = 6.0       # an unlit position must differ from the case by at least this much
MIN_SPREAD = 8.0           # L p99 - p1 below this is a flat frame (black, white, solid noise)
BODY_BLOWN_OUT = 245.0     # a case this bright has lost every unlit position


def _to_lab(img: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(img, cv2.COLOR_RGB2LAB).astype(np.float32)


def _body_lab(lab: np.ndarray, *masks: np.ndarray | None) -> np.ndarray:
    """Median Lab colour of the case: everything outside the (dilated) segment masks."""
    take = np.zeros(lab.shape[:2], bool)
    for m in masks:
        if m is not None and m.any():
            take |= cv2.dilate(m, np.ones((3, 3), np.uint8)) > 0
    rest = lab[~take]
    return np.median(rest, axis=0) if rest.size else np.median(lab.reshape(-1, 3), axis=0)


def _mask_lab(lab: np.ndarray, mask: np.ndarray) -> np.ndarray:
    vals = lab[mask > 0]
    return np.median(vals, axis=0) if vals.size else np.full(3, np.nan, np.float32)


def _colour_dist(a: np.ndarray, b: np.ndarray) -> float:
    if np.isnan(a).any() or np.isnan(b).any():
        return 0.0
    return float(np.linalg.norm(a - b))


def honest_labels(img: np.ndarray, total: int, lit: int, lit_mask: np.ndarray,
                  unlit_mask: np.ndarray) -> tuple[int, bool]:
    """(lit, total_visible) as the finished picture actually shows them (T-082).

    A segment the frame does not show is not labelled lit; unlit positions that disappear in the
    dark are not labelled visible; flat frames get 0/0 so the total head never learns from a
    picture that carries no information.
    """
    lab = _to_lab(img)
    luma = lab[..., 0]
    lo, hi = np.percentile(luma, [1, 99])
    body = _body_lab(lab, lit_mask, unlit_mask)
    if hi - lo < MIN_SPREAD or body[0] >= BODY_BLOWN_OUT:
        return 0, False
    if lit > 0 and _colour_dist(_mask_lab(lab, lit_mask), body) < MIN_LIT_DIST:
        return 0, False
    if lit == total:  # every position is lit, so the count itself shows the total
        return total, True
    if unlit_mask is None or not unlit_mask.any():
        return lit, False
    vis = _colour_dist(_mask_lab(lab, unlit_mask), body) >= MIN_UNLIT_DIST
    return lit, bool(vis)



def _pick(rng, seq):
    return seq[int(rng.integers(len(seq)))]


def _body(rng, h, w):
    base = np.array(_pick(rng, BODY), np.float32) + rng.normal(0, 8, 3)
    img = np.empty((h, w, 3), np.float32)
    img[:] = base
    # gentle shading gradient, as from a lamp on one side
    gy, gx = np.mgrid[0:h, 0:w].astype(np.float32)
    a = rng.uniform(0, 2 * np.pi)
    grad = (np.cos(a) * gx / w + np.sin(a) * gy / h)
    img *= (1 + rng.uniform(0, 0.35) * (grad[..., None] - 0.5))
    img += rng.normal(0, rng.uniform(1, 5), (h, w, 1))  # matte plastic grain
    return np.clip(img, 0, 255), base


def _distractors(rng, img, base):
    h, w = img.shape[:2]
    dark = tuple(float(v) for v in np.clip(base * 0.25, 0, 255))
    light = tuple(float(v) for v in np.clip(base * 1.25 + 30, 0, 255))
    for _ in range(int(rng.integers(0, 3))):
        kind = rng.random()
        x, y = int(rng.integers(0, w)), int(rng.integers(0, h))
        if kind < 0.4:  # USB port
            pw, ph = int(rng.integers(w // 14, w // 6)), int(rng.integers(h // 12, h // 6))
            cv2.rectangle(img, (x, y), (x + pw, y + ph), dark, -1)
        elif kind < 0.7:  # button
            cv2.circle(img, (x, y), int(rng.integers(h // 20, h // 8)), light if rng.random() < 0.5 else dark, -1)
        else:  # printed text-like marks
            for k in range(int(rng.integers(3, 9))):
                cv2.rectangle(img, (x + k * 9, y), (x + k * 9 + 6, y + 10), light if base.mean() < 128 else dark, -1)


def render_strip(rng: np.random.Generator, honest: bool = False):
    total = int(rng.integers(2, 6)) if rng.random() < 0.35 else int(_pick(rng, [3, 4, 4, 4, 5]))
    lit = int(rng.integers(0, total + 1))
    H = int(rng.integers(80, 130))
    W = int(H * rng.uniform(2.4, 3.6))
    img, base = _body(rng, H, W)
    _distractors(rng, img, base)
    dark_room = rng.random() < 0.3
    if dark_room:  # the case is barely lit, the LEDs themselves stay bright
        dim = rng.uniform(0.08, 0.4)
        img *= dim
        base = base * dim
    lit_mask = np.zeros((H, W), np.uint8) if honest else None
    unlit_mask = np.zeros((H, W), np.uint8) if honest else None

    layout = _pick(rng, ["dots", "dots", "dots", "bars", "bars", "pipe", "ring"])
    color_mode = _pick(rng, ["blue", "blue", "white", "white", "green", "multi", "cyan", "amber", "red"])
    unlit_mode = _pick(rng, ["hidden", "hidden", "faint", "hole"])
    total_visible = unlit_mode != "hidden" or lit == total
    reverse = rng.random() < 0.25

    cx, cy = W / 2 + rng.uniform(-0.12, 0.12) * W, H / 2 + rng.uniform(-0.15, 0.15) * H
    strip_len = W * rng.uniform(0.25, 0.7)
    size = strip_len / total * rng.uniform(0.25, 0.65)
    size = min(size, H * 0.35)
    step = strip_len / total

    emit = np.zeros((H, W, 3), np.float32)  # emitted light, blurred later into bloom
    for i in range(total):
        on = (total - 1 - i if reverse else i) < lit
        if color_mode == "multi":
            col = LED_RGB[["red", "amber", "green", "green", "green"][min(i, 4)]]
        else:
            col = LED_RGB[color_mode]
        if layout == "ring":
            ang0 = -np.pi / 2 + i * 2 * np.pi / total
            rr = min(strip_len * 0.28, H * 0.3)
            pts = [(cx + rr * np.cos(ang0 + t), cy + rr * np.sin(ang0 + t))
                   for t in np.linspace(0.12, 2 * np.pi / total - 0.12, 8)]
            pts = np.int32(pts)
            thick = max(2, int(size * 0.45))
            if on:
                cv2.polylines(emit, [pts], False, col, thick, cv2.LINE_AA)
                if honest:
                    cv2.polylines(lit_mask, [pts], False, 255, thick, cv2.LINE_AA)
            elif unlit_mode != "hidden":
                cv2.polylines(img, [pts], False, tuple(float(v) for v in base * 0.6 + 20), thick, cv2.LINE_AA)
                if honest:
                    cv2.polylines(unlit_mask, [pts], False, 255, thick, cv2.LINE_AA)
            continue
        px = cx - strip_len / 2 + step * (i + 0.5)
        if layout == "dots":
            r = max(2, int(size / 2))
            if on:
                cv2.circle(emit, (int(px), int(cy)), r, col, -1, cv2.LINE_AA)
                if honest:
                    cv2.circle(lit_mask, (int(px), int(cy)), r, 255, -1, cv2.LINE_AA)
            elif unlit_mode == "faint":
                cv2.circle(img, (int(px), int(cy)), r, tuple(float(v) for v in base * 0.7 + 25), -1, cv2.LINE_AA)
                if honest:
                    cv2.circle(unlit_mask, (int(px), int(cy)), r, 255, -1, cv2.LINE_AA)
            elif unlit_mode == "hole":
                cv2.circle(img, (int(px), int(cy)), r, tuple(float(v) for v in base * 0.45), -1, cv2.LINE_AA)
                if honest:
                    cv2.circle(unlit_mask, (int(px), int(cy)), r, 255, -1, cv2.LINE_AA)
        else:
            bw = step * (rng.uniform(0.55, 0.85) if layout == "bars" else 0.92)
            bh = size * (rng.uniform(0.4, 1.0) if layout == "bars" else 0.5)
            p1 = (int(px - bw / 2), int(cy - bh / 2))
            p2 = (int(px + bw / 2), int(cy + bh / 2))
            if on:
                cv2.rectangle(emit, p1, p2, col, -1, cv2.LINE_AA)
                if honest:
                    cv2.rectangle(lit_mask, p1, p2, 255, -1, cv2.LINE_AA)
            elif unlit_mode != "hidden":
                cv2.rectangle(img, p1, p2, tuple(float(v) for v in base * 0.65 + 25), -1, cv2.LINE_AA)
                if honest:
                    cv2.rectangle(unlit_mask, p1, p2, 255, -1, cv2.LINE_AA)
    # camera response to bright LEDs: the emitter covers the case (alpha blend), the core tends
    # to clip toward white when exposure is high, and light spreads into a bloom around it
    mask = cv2.GaussianBlur((emit.max(axis=2) > 0).astype(np.float32), (0, 0), 0.7)[..., None]
    exposure = rng.uniform(0.75, 1.0)
    whiten = rng.uniform(0.0, 0.6) if not dark_room else rng.uniform(0.3, 0.8)
    core = emit * exposure
    core = core + (255 - core) * whiten * (emit.max(axis=2, keepdims=True) > 0)
    img = img * (1 - mask) + core * mask
    bloom_gain = rng.uniform(0.2, 0.8) if not dark_room else rng.uniform(0.6, 1.8)
    bloom = cv2.GaussianBlur(emit, (0, 0), size * rng.uniform(0.3, 1.0) + 1) * bloom_gain
    img = np.clip(img + bloom, 0, 255).astype(np.uint8)

    if honest:  # the label must describe the picture after the dimming and the bloom
        lab = _to_lab(img)
        body = _body_lab(lab, lit_mask, unlit_mask)
        if lit == total:
            total_visible = True
        elif unlit_mask is None or not unlit_mask.any():
            total_visible = False
        else:
            total_visible = _colour_dist(_mask_lab(lab, unlit_mask), body) >= MIN_UNLIT_DIST

    if rng.random() < 0.1:  # vertical strip (phone rotated or a column of LEDs)
        rot = cv2.ROTATE_90_CLOCKWISE if rng.random() < 0.5 else cv2.ROTATE_90_COUNTERCLOCKWISE
        img = cv2.rotate(img, rot)
        pad = (img.shape[0] * 3 - img.shape[1]) // 2
        bv = tuple(int(v) for v in np.clip(base, 0, 255))
        img = cv2.copyMakeBorder(img, 0, 0, pad, pad, cv2.BORDER_CONSTANT, value=bv)
        if honest:
            lit_mask = cv2.copyMakeBorder(cv2.rotate(lit_mask, rot), 0, 0, pad, pad,
                                          cv2.BORDER_CONSTANT, value=0)
            unlit_mask = cv2.copyMakeBorder(cv2.rotate(unlit_mask, rot), 0, 0, pad, pad,
                                            cv2.BORDER_CONSTANT, value=0)
    if honest:
        return img, total, lit, bool(total_visible), base, lit_mask, unlit_mask
    return img, total, lit, bool(total_visible), base


def led_sample(rng: np.random.Generator, honest: bool = False):
    """One LED crop. `honest=True` (T-082) relabels lit/total_visible on the finished photo."""
    if honest:
        img, total, lit, vis, base, lit_mask, unlit_mask = render_strip(rng, honest=True)
        masks = np.stack([lit_mask, unlit_mask], axis=2)
    else:
        img, total, lit, vis, base = render_strip(rng)
        masks = None
    bv = tuple(int(v) for v in np.clip(base, 0, 255))
    if rng.random() < 0.8:
        h, w = img.shape[:2]
        m = cv2.getRotationMatrix2D((w / 2, h / 2), rng.uniform(-20, 20), rng.uniform(0.85, 1.1))
        img = cv2.warpAffine(img, m, (w, h), borderMode=cv2.BORDER_REFLECT)
        if masks is not None:
            masks = cv2.warpAffine(masks, m, (w, h), flags=cv2.INTER_NEAREST,
                                   borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    if honest:
        img, masks = aug.photo_pipeline(img, rng, perspective=0.06, screen=False, border_value=bv,
                                        allow_low_light=False, aux=masks)
        lit, vis = honest_labels(img, total, lit, masks[..., 0], masks[..., 1])
    else:
        img = aug.photo_pipeline(img, rng, perspective=0.06, screen=False, border_value=bv,
                                 allow_low_light=False)
    return img, total, lit, vis


def letterbox_rgb(img: np.ndarray, out_h: int, out_w: int) -> np.ndarray:
    """Same rule as the digit reader: keep aspect, pad with the median border colour."""
    h, w = img.shape[:2]
    s = min(out_h / h, out_w / w)
    nh, nw = max(1, round(h * s)), max(1, round(w * s))
    r = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
    border = np.concatenate([r[0], r[-1], r[:, 0], r[:, -1]])
    fill = tuple(int(v) for v in np.median(border, axis=0))
    top, left = (out_h - nh) // 2, (out_w - nw) // 2
    return cv2.copyMakeBorder(r, top, out_h - nh - top, left, out_w - nw - left, cv2.BORDER_CONSTANT, value=fill)


def _preview(n: int, seed: int) -> None:
    rng = np.random.default_rng(seed)
    out = ROOT / "data" / "synth_preview"
    out.mkdir(parents=True, exist_ok=True)
    cols, th, tw = 4, 72, 216
    rows = (n + cols - 1) // cols
    sheet = np.full((rows * (th + 18), cols * (tw + 8), 3), 255, np.uint8)
    for i in range(n):
        img, total, lit, vis = led_sample(rng)
        t = letterbox_rgb(img, th, tw)
        y, x = (i // cols) * (th + 18), (i % cols) * (tw + 8)
        sheet[y:y + th, x:x + tw] = t
        cv2.putText(sheet, f"{lit}/{total}{'' if vis else ' hidden'}", (x + 2, y + th + 13),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 1, cv2.LINE_AA)
    ok, buf = cv2.imencode(".png", cv2.cvtColor(sheet, cv2.COLOR_RGB2BGR))
    buf.tofile(str(out / "led.png"))
    print("wrote", out / "led.png")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", type=int, default=32)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    _preview(a.preview, a.seed)
