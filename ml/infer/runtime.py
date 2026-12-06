"""ONNX inference for device type, charge reading and schedule images (server fallback).

Mirrors app/src/ml/recognize.ts: same model registry (ml/models/manifest.json), same letterbox
and normalisation, same thresholds, same output shapes (CONTRACTS section 5).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import cv2
import numpy as np

MODELS = Path(__file__).resolve().parents[1] / "models"
IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], np.float32)
IMAGENET_STD = np.array([0.229, 0.224, 0.225], np.float32)
LED_MIN_CONFIDENCE = 0.6
DIGITS_MIN_CONFIDENCE = 0.7
MAX_SIDE = 1600
MAX_BYTES = 12 * 1024 * 1024


def decode_image(data: bytes) -> np.ndarray:
    """Untrusted upload -> RGB uint8, longest side at most MAX_SIDE. Raises ValueError."""
    if not data or len(data) > MAX_BYTES:
        raise ValueError("image_size")
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("image_decode")
    h, w = img.shape[:2]
    s = MAX_SIDE / max(h, w)
    if s < 1:
        img = cv2.resize(img, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


def letterbox(img: np.ndarray, out_h: int, out_w: int) -> np.ndarray:
    h, w = img.shape[:2]
    s = min(out_h / h, out_w / w)
    nh, nw = max(1, round(h * s)), max(1, round(w * s))
    r = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
    if r.ndim == 2:
        border = np.concatenate([r[0], r[-1], r[:, 0], r[:, -1]])
        fill = int(np.median(border))
    else:
        border = np.concatenate([r[0], r[-1], r[:, 0], r[:, -1]])
        fill = tuple(int(v) for v in np.median(border, axis=0))
    top, left = (out_h - nh) // 2, (out_w - nw) // 2
    return cv2.copyMakeBorder(r, top, out_h - nh - top, left, out_w - nw - left, cv2.BORDER_CONSTANT, value=fill)


def softmax(z: np.ndarray) -> np.ndarray:
    z = z - z.max(-1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(-1, keepdims=True)


def ctc_greedy(logp: np.ndarray, charset: str) -> tuple[str, float]:
    idx = logp.argmax(-1)
    p = np.exp(logp.max(-1))
    out, conf, prev = [], 1.0, 0
    for i, pi in zip(idx, p):
        if i != 0 and i != prev:
            out.append(charset[i - 1])
            conf = min(conf, float(pi))
        prev = i
    return "".join(out), (conf if out else 0.0)


def parse_percent(text: str) -> int | None:
    m = re.fullmatch(r"(\d{1,3})%?", text)
    if not m or (len(m.group(1)) > 1 and m.group(1).startswith("0")):
        return None
    v = int(m.group(1))
    return v if v <= 100 else None


def led_percent(lit: int, total: int) -> dict:
    n = max(1, total)
    k = min(max(0, lit), n)
    if k == 0:
        return {"value": 0, "min": 0, "max": 5}
    lo, hi = round((k - 1) / n * 100), round(k / n * 100)
    return {"value": min(100, round((lo + hi) / 2 / 5) * 5), "min": lo, "max": hi}


class Recognizer:
    def __init__(self, models_dir: Path = MODELS):
        import onnxruntime as ort
        self._ort = ort
        man = json.loads((models_dir / "manifest.json").read_text(encoding="utf-8"))
        self.entries = {m["name"]: m for m in man["models"]}
        self.dir = models_dir
        self._sessions: dict = {}

    def _session(self, name: str):
        if name not in self.entries:
            return None
        if name not in self._sessions:
            so = self._ort.SessionOptions()
            so.intra_op_num_threads = 2
            # Unfused QDQ, as on the server (T-138): answers must not depend on the CPU (T-142).
            so.add_session_config_entry("session.disable_quant_qdq", "1")
            self._sessions[name] = self._ort.InferenceSession(str(self.dir / self.entries[name]["file"]), so,
                                                              providers=["CPUExecutionProvider"])
        return self._sessions[name]

    def device(self, img: np.ndarray) -> dict | None:
        s = self._session("device_type")
        if s is None:
            return None
        e = self.entries["device_type"]
        size = e["input"]["shape"][2]
        h, w = img.shape[:2]
        k = size / min(h, w)
        r = cv2.resize(img, (max(size, round(w * k)), max(size, round(h * k))), interpolation=cv2.INTER_AREA)
        y0, x0 = (r.shape[0] - size) // 2, (r.shape[1] - size) // 2
        x = ((r[y0:y0 + size, x0:x0 + size].astype(np.float32) / 255 - IMAGENET_MEAN) / IMAGENET_STD).transpose(2, 0, 1)[None]
        p = softmax(s.run(None, {e["input"]["name"]: x})[0][0])
        classes = e["output"]["classes"]
        order = np.argsort(-p)[:3]
        top3 = [{"kind": classes[i], "confidence": round(float(p[i]), 4)} for i in order]
        return {"kind": top3[0]["kind"], "confidence": top3[0]["confidence"], "top3": top3,
                "accepted": top3[0]["confidence"] >= e.get("threshold", 0.6)}

    def charge(self, frame: np.ndarray, known_total: int | None = None) -> dict | None:
        d = self._display(frame)
        if d is not None:
            return d
        return self._leds(frame, known_total)

    def _display(self, frame: np.ndarray) -> dict | None:
        s = self._session("digits")
        if s is None:
            return None
        e = self.entries["digits"]
        _, _, h, w = e["input"]["shape"]
        g = letterbox(cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY), h, w)
        x = ((g.astype(np.float32) / 255 - 0.5) / 0.5)[None, None]
        text, conf = ctc_greedy(s.run(None, {e["input"]["name"]: x})[0][0], e["output"]["charset"])
        v = parse_percent(text)
        if v is None or conf < DIGITS_MIN_CONFIDENCE:
            return None
        return {"mode": "display", "percent": {"value": v, "min": v, "max": v}, "confidence": round(conf, 4)}

    def _leds(self, frame: np.ndarray, known_total: int | None) -> dict | None:
        s = self._session("charge_led")
        if s is None:
            return None
        e = self.entries["charge_led"]
        _, _, h, w = e["input"]["shape"]
        rgb = letterbox(frame, h, w)
        x = ((rgb.astype(np.float32) / 255 - IMAGENET_MEAN) / IMAGENET_STD).transpose(2, 0, 1)[None]
        p = s.run(None, {e["input"]["name"]: x})[0][0]
        lit = int(np.argmax(p[:6]))
        total = known_total or int(np.argmax(p[6:10])) + 2
        if p[lit] < LED_MIN_CONFIDENCE or lit > total:
            return None
        return {"mode": "led", "percent": led_percent(lit, total), "segments": {"total": total, "lit": lit},
                "confidence": round(float(p[lit]), 4)}
