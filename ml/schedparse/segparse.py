"""Schedule parsing from the table segmentation network output.

1. The network predicts, for every pixel of the letterboxed image, row boundaries, time-column
   boundaries and the slot state (background, on, off, maybe).
2. Data regions are connected areas of non-background state. Each region is rectified to a
   rectangle with a perspective transform (photos of screens are slightly skewed).
3. Rows are counted from the row-boundary profile of the rectified region; a region spans the whole
   day, or half a day when two regions of the same width are stacked (two-table layout).
4. Each 30-minute slot takes the mean state probability over its inner area.
The same steps are implemented in TypeScript for the app (app/src/ml/schedule.ts).
"""
from __future__ import annotations

import cv2
import numpy as np

from schedparse.grid import _merge_close, _peaks
from schedparse.parse import ParseResult, default_queue_names

STATE_NAMES = ("on", "off", "maybe")


def _order_quad(pts: np.ndarray) -> np.ndarray:
    pts = pts.reshape(-1, 2).astype(np.float32)
    s = pts.sum(1)
    d = np.diff(pts, axis=1).ravel()
    return np.array([pts[np.argmin(s)], pts[np.argmin(d)], pts[np.argmax(s)], pts[np.argmax(d)]], np.float32)


def _quad(mask: np.ndarray) -> np.ndarray:
    cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    c = max(cnts, key=cv2.contourArea)
    hull = cv2.convexHull(c)
    peri = cv2.arcLength(hull, True)
    for eps in (0.01, 0.02, 0.03, 0.05):
        ap = cv2.approxPolyDP(hull, eps * peri, True)
        if len(ap) == 4:
            return _order_quad(ap)
    return _order_quad(cv2.boxPoints(cv2.minAreaRect(c)))


def regions(state_prob: np.ndarray, min_frac: float = 0.01) -> list[np.ndarray]:
    """Quadrilaterals of data regions, top to bottom. state_prob: [4, H, W] softmax."""
    data = (state_prob.argmax(0) > 0).astype(np.uint8)
    data = cv2.morphologyEx(data, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(data)
    out = []
    H, W = data.shape
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] < min_frac * H * W:
            continue
        out.append(_quad((lab == i).astype(np.uint8)))
    out.sort(key=lambda q: q[:, 1].mean())
    return out


def _rectify(maps: np.ndarray, quad: np.ndarray, out_w: int, out_h: int) -> np.ndarray:
    dst = np.float32([[0, 0], [out_w - 1, 0], [out_w - 1, out_h - 1], [0, out_h - 1]])
    m = cv2.getPerspectiveTransform(quad, dst)
    chans = [cv2.warpPerspective(maps[k], m, (out_w, out_h), flags=cv2.INTER_LINEAR) for k in range(maps.shape[0])]
    return np.stack(chans)


def count_rows(row_prob: np.ndarray) -> int:
    prof = row_prob.mean(1)
    peaks = _merge_close(_peaks(prof, 0.35))
    return max(1, len(peaks) - 1)


def parse_from_maps(row_b: np.ndarray, col_b: np.ndarray, state: np.ndarray) -> ParseResult:
    """row_b, col_b: [H, W] probabilities; state: [4, H, W] softmax probabilities."""
    res = ParseResult()
    quads = regions(state)
    if not quads:
        res.layout = "none"
        res.notes.append("table_not_found")
        return res
    widths = [np.linalg.norm(q[1] - q[0]) for q in quads]
    halves = (len(quads) >= 2 and abs(widths[0] - widths[1]) < 0.08 * max(widths[:2])
              and quads[1][:, 1].min() > quads[0][:, 1].max() - 2)
    parts = [(quads[0], 24, 0), (quads[1], 24, 24)] if halves else [(max(quads, key=cv2.contourArea), 48, 0)]
    res.layout = "two_halves_30min" if halves else "single"
    maps = np.concatenate([row_b[None], col_b[None], state], axis=0).astype(np.float32)
    rows_per_part = []
    slot_probs = []
    for quad, n_slots, off in parts:
        h = int(max(np.linalg.norm(quad[3] - quad[0]), np.linalg.norm(quad[2] - quad[1])))
        w = n_slots * 16
        rect = _rectify(maps, quad, w, max(16, h * 2))
        n_rows = count_rows(rect[0])
        rows_per_part.append(n_rows)
        rh = rect.shape[1] / n_rows
        probs = np.zeros((n_rows, n_slots, 3), np.float32)
        for r in range(n_rows):
            y0, y1 = int(r * rh + rh * 0.25), int((r + 1) * rh - rh * 0.25)
            for s in range(n_slots):
                x0, x1 = s * 16 + 4, s * 16 + 12
                p = rect[3:6, y0:max(y1, y0 + 1), x0:x1].reshape(3, -1).mean(1)
                probs[r, s] = p / max(1e-6, p.sum())
        slot_probs.append((probs, off))
    if len(set(rows_per_part)) > 1:
        res.notes.append(f"row_count_mismatch={rows_per_part}")
    n_rows = min(rows_per_part)
    full = np.zeros((n_rows, 48, 3), np.float32)
    for probs, off in slot_probs:
        full[:, off:off + probs.shape[1]] = probs[:n_rows]
    names = default_queue_names(n_rows)
    for i, q in enumerate(names):
        res.queues[q] = [STATE_NAMES[int(k)] for k in full[i].argmax(1)]
        res.confidence[q] = [round(float(v), 3) for v in full[i].max(1)]
    return res


def letterbox_pair(img: np.ndarray, masks: np.ndarray, out_h: int, out_w: int) -> tuple[np.ndarray, np.ndarray]:
    """Letterbox an image and its masks (the schedparse-local copy of the former synth helper).

    Lives here so the server (/v1/infer/schedule-image) needs only ml/schedparse, not ml/synth:
    the image is fitted with the median border colour, thin boundary masks are resized by area
    so one-pixel rules survive downscaling.
    """
    # Must stay identical to ml/synth/make_shards.py:letterbox_pair, which built the training
    # inputs (ml/tests/test_segparse_letterbox.py checks it byte for byte).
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
    pad = (top, out_h - nh - top, left, out_w - nw - left)
    im = cv2.copyMakeBorder(im, *pad, cv2.BORDER_CONSTANT, value=fill)
    m = cv2.copyMakeBorder(m, *pad, cv2.BORDER_CONSTANT, value=(0, 0, 0))
    return im, m


class SegParser:
    """Runs the exported ONNX network (or a torch module) and parses its output."""

    def __init__(self, onnx_path=None, torch_model=None, h: int = 512, w: int = 768):
        self.h, self.w = h, w
        self.sess = None
        self.model = torch_model
        if onnx_path is not None:
            import onnxruntime as ort
            so = ort.SessionOptions()
            # INT8 QDQ model: keep it unfused so the answer does not depend on the CPU (T-138).
            so.add_session_config_entry("session.disable_quant_qdq", "1")
            self.sess = ort.InferenceSession(str(onnx_path), so, providers=["CPUExecutionProvider"])

    def predict(self, img_rgb: np.ndarray):
        im, _ = letterbox_pair(img_rgb, np.zeros(img_rgb.shape[:2] + (3,), np.uint8), self.h, self.w)
        mean = np.array([0.485, 0.456, 0.406], np.float32)
        std = np.array([0.229, 0.224, 0.225], np.float32)
        x = (im.astype(np.float32) / 255.0 - mean) / std
        x = x.transpose(2, 0, 1)[None]
        if self.sess is not None:
            out = self.sess.run(None, {self.sess.get_inputs()[0].name: x})[0][0]
        else:
            import torch
            with torch.no_grad():
                dev = next(self.model.parameters()).device
                out = self.model(torch.from_numpy(x).to(dev)).float().cpu().numpy()[0]
        sig = 1 / (1 + np.exp(-out[:2]))
        z = out[2:] - out[2:].max(0, keepdims=True)
        e = np.exp(z)
        return sig[0], sig[1], e / e.sum(0, keepdims=True)

    def __call__(self, img_rgb: np.ndarray) -> ParseResult:
        return parse_from_maps(*self.predict(img_rgb))
