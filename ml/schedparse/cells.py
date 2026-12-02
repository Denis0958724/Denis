"""Sample cell colours of a detected grid and decide on / off / maybe for every 30-minute slot.

Colours mean different things at different operators (white = light and blue = no light at one,
light blue = light and dark blue = no light at another, a queue's own colour = no light at a third).
So the decision is made per table: slot colours are clustered, and each cluster gets a state from
its features relative to the other clusters (lightness rank, chroma, share, texture). A learned
classifier over these features (schedparse.palette_model) replaces the rule when available.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from schedparse.grid import Grid

STATES = ("on", "off", "maybe")


@dataclass
class Slots:
    lab: np.ndarray        # [rows, slots, 3] median Lab colour of each slot
    texture: np.ndarray    # [rows, slots] std of lightness inside the slot (icons, hatching)
    slot_minutes: int


def to_lab(img_rgb: np.ndarray) -> np.ndarray:
    lab = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    lab[..., 0] *= 100.0 / 255.0
    lab[..., 1:] -= 128.0
    return lab


def sample(img_rgb: np.ndarray, grid: Grid, slots_per_col: int, margin: float = 0.2) -> Slots:
    lab = to_lab(img_rgb)
    rows, cols = grid.n_rows, grid.n_cols
    n = cols * slots_per_col
    out = np.zeros((rows, n, 3), np.float32)
    tex = np.zeros((rows, n), np.float32)
    for r in range(rows):
        y0, y1 = grid.ys[r], grid.ys[r + 1]
        ya, yb = int(y0 + (y1 - y0) * margin), int(y1 - (y1 - y0) * margin)
        for c in range(cols):
            x0, x1 = grid.xs[c], grid.xs[c + 1]
            cw = (x1 - x0) / slots_per_col
            for s in range(slots_per_col):
                sx0 = x0 + cw * s
                sx1 = sx0 + cw
                xa, xb = int(sx0 + cw * margin), int(sx1 - cw * margin)
                patch = lab[ya:max(yb, ya + 1), xa:max(xb, xa + 1)].reshape(-1, 3)
                out[r, c * slots_per_col + s] = np.median(patch, axis=0)
                tex[r, c * slots_per_col + s] = float(patch[:, 0].std())
    return Slots(out, tex, 1440 // n if n else 30)


def cluster_colors(lab: np.ndarray, max_de: float = 12.0) -> tuple[np.ndarray, np.ndarray]:
    """Greedy agglomerative clustering in Lab. Returns (labels [N], centres [K,3])."""
    pts = lab.reshape(-1, 3)
    # quantise first: identical colours dominate rendered tables
    keys, inv, counts = np.unique(np.round(pts / 2.0).astype(np.int32), axis=0, return_inverse=True, return_counts=True)
    order = np.argsort(-counts)
    centres: list[np.ndarray] = []
    weights: list[float] = []
    key_lab = keys.astype(np.float32) * 2.0
    assign = np.zeros(len(keys), np.int32)
    for k in order:
        c = key_lab[k]
        if centres:
            d = np.linalg.norm(np.stack(centres) - c, axis=1)
            j = int(np.argmin(d))
            if d[j] <= max_de:
                assign[k] = j
                weights[j] += counts[k]
                centres[j] = centres[j] + (c - centres[j]) * counts[k] / weights[j]
                continue
        centres.append(c.copy())
        weights.append(float(counts[k]))
        assign[k] = len(centres) - 1
    return assign[inv.reshape(-1)], np.stack(centres)


def cluster_features(centres: np.ndarray, labels: np.ndarray, texture: np.ndarray) -> np.ndarray:
    """Per-cluster features, relative to the other clusters of the same table."""
    k = len(centres)
    share = np.bincount(labels, minlength=k) / len(labels)
    L = centres[:, 0]
    C = np.hypot(centres[:, 1], centres[:, 2])
    tex = np.array([texture.reshape(-1)[labels == i].mean() if (labels == i).any() else 0 for i in range(k)])
    rank = np.argsort(np.argsort(-L)) / max(1, k - 1)
    feats = np.stack([
        L / 100, C / 100, L / 100 - L.max() / 100, C / 100 - C.min() / 100, share, rank,
        tex / 50, np.full(k, k / 8), (L > 90).astype(float), (C < 8).astype(float),
    ], axis=1)
    return feats.astype(np.float32)


def rule_states(centres: np.ndarray, labels: np.ndarray, texture: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Baseline without learning: the lightest cluster is 'on'; light neutral greys between it and
    the darkest are 'maybe' only when they look hatched; everything else is 'off'.
    Returns (state index per cluster, confidence per cluster)."""
    k = len(centres)
    L = centres[:, 0]
    on = int(np.argmax(L))
    states = np.full(k, 1, np.int32)
    conf = np.full(k, 0.8, np.float32)
    states[on] = 0
    for i in range(k):
        if i == on:
            continue
        de = float(np.linalg.norm(centres[i] - centres[on]))
        tex = float(texture.reshape(-1)[labels == i].mean()) if (labels == i).any() else 0.0
        if tex > 12 and de < 40:
            states[i] = 2
            conf[i] = 0.6
        conf[i] = min(conf[i], 0.5 + de / 80)
    return states, conf
