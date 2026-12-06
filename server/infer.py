"""Fallback inference endpoints /v1/infer/* (docs/CONTRACTS.md, sections 2 and 5).

The app recognises devices and charge on the device (onnxruntime-web in the browser,
onnxruntime-react-native in a development build). When that is not possible - the native
runtime is missing, the answer is not confident - the client sends the photo here and
receives the same JSON the on-device models produce.

The heavy dependencies are optional: without numpy, Pillow or onnxruntime every endpoint
answers 503 infer_not_configured; without a model file 503 model_missing. Install them
from server/requirements-infer.txt. Pillow only decodes the upload; every resize and the
normalisation are a numpy port of app/src/ml/preprocess.ts (area averaging with partial
box weights when shrinking, bilinear when enlarging, rounding like JavaScript Math.round),
so both paths feed the models identical tensors. Output shapes and thresholds: CONTRACTS 5.

The endpoints are plain `def`: FastAPI runs them in its threadpool, so a slow upload or
inference never blocks the event loop and the other endpoints (review of T-035).
"""

from __future__ import annotations

import io
import json
import math
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, Form, UploadFile

from server.api import ApiError
from server.config import KYIV_TZ

router = APIRouter(prefix="/v1/infer", responses={503: {}})

MAX_BYTES = 12 * 1024 * 1024
MAX_SIDE = 1600
IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)
LED_MIN_CONFIDENCE = 0.6
DIGITS_MIN_CONFIDENCE = 0.7

DEVICE_CLASSES = [
    "powerbank",
    "power_station",
    "laptop",
    "smartphone",
    "tablet",
    "router",
    "ups",
    "rechargeable_lamp",
    "battery_12v",
    "other",
]


def models_dir() -> Path:
    """Where the ONNX models and manifest.json live (the same files the app reads)."""
    env = os.environ.get("SVITLO_MODELS_DIR")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[1] / "ml" / "models"


def _now_iso() -> str:
    return datetime.now(KYIV_TZ).replace(microsecond=0).isoformat()


def _check_deps() -> tuple[Any, Any]:
    """(numpy, PIL.Image) or 503. Called lazily so the base install stays lean."""
    try:
        import numpy as np
        from PIL import Image
    except ImportError as e:
        raise ApiError(
            503,
            "infer_not_configured",
            "inference dependencies are not installed (server/requirements-infer.txt)",
        ) from e
    return np, Image


def _round_half_up(x: Any, np: Any) -> Any:
    """JavaScript Math.round: 12.5 -> 13, unlike Python round() (12). The client is the contract."""
    return np.floor(x + 0.5)


def _round_half_up_scalar(x: float) -> int:
    """Scalar Math.round for sizes and offsets (Python round() is banker's rounding)."""
    return math.floor(x + 0.5)


def _area_axis(np: Any, src: Any, n_out: int, axis: int) -> Any:
    """The client's area branch along one axis: output j averages input [j*s, (j+1)*s) with
    partial weights at both ends, normalised by the covered length (preprocess.ts).

    Computed with prefix sums, O(n_in + n_out) per line. The previous dense weight matrix
    (n_out x n_in) took about 150 s to cap a 2000x1500 upload at 1600 (review of T-035).
    """
    x = np.moveaxis(src, axis, 0).astype(np.float64)
    n_in = x.shape[0]
    scale = n_in / n_out
    csum = np.concatenate([np.zeros((1, *x.shape[1:])), np.cumsum(x, axis=0)])  # csum[k] = sum x[:k]

    def integral(t: Any) -> Any:  # sum of x over [0, t) for real t in [0, n_in]
        k = np.floor(t).astype(np.int64)
        frac = (t - k).reshape((-1,) + (1,) * (x.ndim - 1))
        return csum[k] + frac * x[np.minimum(k, n_in - 1)]

    j = np.arange(n_out)
    lo = j * scale
    hi = np.minimum((j + 1) * scale, n_in)
    out = (integral(hi) - integral(lo)) / (hi - lo).reshape((-1,) + (1,) * (x.ndim - 1))
    return np.moveaxis(out, 0, axis)


def _area_resize(np: Any, src: Any, dw: int, dh: int) -> Any:
    """Separable box filter: rows, then columns. Equals the client's accumulating loop up to
    float summation order (at most 1/255 on a rounding boundary)."""
    return _area_axis(np, _area_axis(np, src, dh, 0), dw, 1)


def _bilinear_resize(np: Any, src: Any, dw: int, dh: int, sx: float, sy: float) -> Any:
    """The client's bilinear branch in its exact operation order: top = a + (b-a)*tx,
    bot = c + (d-c)*tx, out = top + (bot-top)*ty (preprocess.ts)."""
    sh, sw, _ch = src.shape
    ys = np.clip((np.arange(dh) + 0.5) * sy - 0.5, 0, sh - 1)
    xs = np.clip((np.arange(dw) + 0.5) * sx - 0.5, 0, sw - 1)
    y0, x0 = np.floor(ys).astype(int), np.floor(xs).astype(int)
    y1, x1 = np.minimum(y0 + 1, sh - 1), np.minimum(x0 + 1, sw - 1)
    ty, tx = ys - y0, xs - x0
    # float64 BEFORE the subtraction: uint8 b - a would wrap around 256 on falling edges,
    # while the client's Uint8Array reads are plain numbers (preprocess.ts).
    a = src[np.ix_(y0, x0)].astype(np.float64)
    b = src[np.ix_(y0, x1)].astype(np.float64)
    c = src[np.ix_(y1, x0)].astype(np.float64)
    d = src[np.ix_(y1, x1)].astype(np.float64)
    tx3, ty3 = tx[None, :, None], ty[:, None, None]
    top = a + (b - a) * tx3
    bot = c + (d - c) * tx3
    return top + (bot - top) * ty3


def _resize_client(np: Any, src: Any, dw: int, dh: int) -> Any:
    """The resize of app/src/ml/preprocess.ts: area average when both axes shrink,
    bilinear otherwise (the client's joint condition), rounded like Math.round."""
    single = src.ndim == 2
    if single:
        src = src[:, :, None]
    sh, sw = src.shape[:2]
    sx, sy = sw / dw, sh / dh
    out = _area_resize(np, src, dw, dh) if sx >= 1 and sy >= 1 else _bilinear_resize(np, src, dw, dh, sx, sy)
    out = _round_half_up(out, np).astype(np.uint8)
    return out[:, :, 0] if single else out


class Recognizer:
    """ONNX sessions and manifest entries, loaded on first use, reused across requests."""

    def __init__(self) -> None:
        self._sessions: dict[str, Any] = {}

    def _entry(self, name: str) -> dict[str, Any]:
        path = models_dir() / "manifest.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError as e:
            raise ApiError(503, "model_missing", f"manifest.json not found in {path}") from e
        except json.JSONDecodeError as e:
            raise ApiError(503, "model_missing", f"manifest.json is not valid JSON in {path}") from e
        entry = next((m for m in data.get("models", []) if m.get("name") == name), None)
        if entry is None:
            raise ApiError(503, "model_missing", f"model {name!r} is not in manifest.json")
        if not (models_dir() / entry.get("file", "")).exists():
            raise ApiError(503, "model_missing", f"model file {entry.get('file')!r} is missing")
        return entry

    def _session(self, name: str) -> tuple[Any, Any, dict[str, Any]]:
        """(numpy, session, manifest entry); onnxruntime is imported only with the deps."""
        np, _pil = _check_deps()
        entry = self._entry(name)
        if name not in self._sessions:
            import onnxruntime as ort

            options = ort.SessionOptions()
            options.intra_op_num_threads = 2
            # INT8 QDQ models fused into integer kernels answer differently on CPUs without VNNI
            # (u8s8 saturation); unfused they agree with the measured numbers on every CPU (T-138).
            options.add_session_config_entry("session.disable_quant_qdq", "1")
            path = str(models_dir() / entry["file"])
            self._sessions[name] = ort.InferenceSession(path, options, providers=["CPUExecutionProvider"])
        return np, self._sessions[name], entry

    # ---- preprocessing (a port of app/src/ml/preprocess.ts) ----

    def _decoded(self, image: Any, np: Any) -> Any:
        """Upload -> RGB uint8 array, longest side capped at MAX_SIDE with the client resize.

        Real clients shrink photos before sending, so the cap only guards against oversized
        uploads; with the prefix-sum area resize it takes well under a second.
        """
        if image.mode != "RGB":
            image = image.convert("RGB")
        rgb = np.asarray(image, dtype=np.uint8)
        h, w = rgb.shape[:2]
        side = max(h, w)
        if side > MAX_SIDE:
            s = MAX_SIDE / side
            rgb = _resize_client(np, rgb, max(1, _round_half_up_scalar(w * s)), max(1, _round_half_up_scalar(h * s)))
        return rgb

    def _to_gray(self, np: Any, rgb: Any) -> Any:
        """ITU-R BT.601 luma (preprocess.ts toGray), rounded like Math.round."""
        r, g, b = (rgb[:, :, c].astype(np.float64) for c in range(3))
        return _round_half_up(0.299 * r + 0.587 * g + 0.114 * b, np).astype(np.uint8)

    def _letterbox(self, np: Any, src: Any, out_h: int, out_w: int) -> Any:
        """Keep aspect, fit into out_h x out_w, pad with the median of the resized border."""
        single = src.ndim == 2
        if single:
            src = src[:, :, None]
        h, w = src.shape[:2]
        s = min(out_h / h, out_w / w)
        nh, nw = max(1, _round_half_up_scalar(h * s)), max(1, _round_half_up_scalar(w * s))
        r = _resize_client(np, src, nw, nh)
        border = np.concatenate([r[0], r[-1], r[:, 0], r[:, -1]])
        out = np.empty((out_h, out_w, src.shape[2]), dtype=np.uint8)
        out[:] = np.median(border, axis=0).astype(np.uint8)
        top, left = (out_h - nh) // 2, (out_w - nw) // 2
        out[top : top + nh, left : left + nw] = r
        return out[:, :, 0] if single else out

    def _center_crop_rgb(self, np: Any, rgb: Any, size: int) -> Any:
        """torchvision Resize(size) on the short side + CenterCrop(size), packed RGB uint8."""
        h, w = rgb.shape[:2]
        s = size / min(h, w)
        nw, nh = max(size, _round_half_up_scalar(w * s)), max(size, _round_half_up_scalar(h * s))
        resized = _resize_client(np, rgb, nw, nh)
        top, left = _round_half_up_scalar((nh - size) / 2), _round_half_up_scalar((nw - size) / 2)
        return resized[top : top + size, left : left + size]

    def _device_tensor(self, np: Any, rgb: Any, size: int) -> Any:
        """The crop of _center_crop_rgb, ImageNet-normalised, -> NCHW float32."""
        crop = self._center_crop_rgb(np, rgb, size).astype(np.float32) / 255.0
        crop = (crop - np.array(IMAGENET_MEAN, np.float32)) / np.array(IMAGENET_STD, np.float32)
        return crop.transpose(2, 0, 1)[None].astype(np.float32)

    # ---- endpoint bodies ----

    def device(self, image: Any) -> dict[str, Any] | None:
        np, session, entry = self._session("device_type")
        size = int(entry["input"]["shape"][2])
        rgb = self._decoded(image, np)
        x = self._device_tensor(np, rgb, size)
        logits = session.run(None, {entry["input"]["name"]: x})[0][0]
        exp = np.exp(logits - logits.max())
        p = exp / exp.sum()
        classes = entry.get("output", {}).get("classes") or DEVICE_CLASSES
        order = np.argsort(-p)[:3]
        top3 = [{"kind": classes[int(i)], "confidence": round(float(p[int(i)]), 4)} for i in order]
        threshold = float(entry.get("threshold", 0.6))
        return {
            "kind": top3[0]["kind"],
            "confidence": top3[0]["confidence"],
            "top3": top3,
            "accepted": bool(top3[0]["confidence"] >= threshold),
        }

    def charge(self, image: Any, known_total: int | None) -> dict[str, Any] | None:
        """The exact percent on a display first, then the LED strip (app readCharge)."""
        display = self._display(image)
        if display is not None:
            return display
        return self._leds(image, known_total)

    def _display(self, image: Any) -> dict[str, Any] | None:
        np, session, entry = self._session("digits")
        _, _, out_h, out_w = (int(v) for v in entry["input"]["shape"])
        rgb = self._decoded(image, np)
        gray = self._to_gray(np, rgb)
        tile = self._letterbox(np, gray, out_h, out_w)
        x = ((tile.astype(np.float32) / 255.0 - 0.5) / 0.5)[None, None].astype(np.float32)
        logprobs = session.run(None, {entry["input"]["name"]: x})[0][0]
        text, conf = _ctc_greedy(np, logprobs, entry.get("output", {}).get("charset") or "0123456789%.:-")
        value = _parse_percent(text)
        if value is None or conf < DIGITS_MIN_CONFIDENCE:
            return None
        return {
            "mode": "display",
            "percent": {"value": value, "min": value, "max": value},
            "confidence": round(conf, 4),
        }

    def _leds(self, image: Any, known_total: int | None) -> dict[str, Any] | None:
        np, session, entry = self._session("charge_led")
        _, _, out_h, out_w = (int(v) for v in entry["input"]["shape"])
        rgb = self._decoded(image, np)
        tile = self._letterbox(np, rgb, out_h, out_w).astype(np.float32) / 255.0
        tile = (tile - np.array(IMAGENET_MEAN, np.float32)) / np.array(IMAGENET_STD, np.float32)
        x = tile.transpose(2, 0, 1)[None].astype(np.float32)
        p = session.run(None, {entry["input"]["name"]: x})[0][0]
        lit = int(np.argmax(p[:6]))
        total = known_total or int(np.argmax(p[6:10])) + 2
        if float(p[lit]) < LED_MIN_CONFIDENCE or lit > total:
            return None
        return {
            "mode": "led",
            "percent": _led_percent(lit, total),
            "segments": {"total": total, "lit": lit},
            "confidence": round(float(p[lit]), 4),
        }

    def schedule_image(self, image: Any) -> dict[str, Any] | None:
        """Schedule table photo -> the CONTRACTS 5 output via the on-server parser (T-034c).

        The parser (ml/schedparse/pipeline.py) runs the combination chosen on train/val of D3:
        grid parser, then the digit reader for card/list layouts, then the TableUNet. The models
        come from the same manifest the app reads; without them the endpoint answers 503.
        """
        self._entry("table_seg")  # 503 model_missing until the segmentation model is exported
        try:
            self._entry("digits_tables")  # the table-tuned reader (T-080), the parser's first choice
        except ApiError:
            self._entry("digits")  # the display reader is the fallback for older manifests
        np, _pil = _check_deps()
        rgb = np.asarray(image.convert("RGB"), dtype=np.uint8)
        try:
            import sys
            ml_dir = Path(__file__).resolve().parents[1] / "ml"
            if str(ml_dir) not in sys.path:
                sys.path.insert(0, str(ml_dir))
            from schedparse.parse import to_contract
            from schedparse.pipeline import parse_schedule_photo
            from schedparse.text import photo_date_plausible
            res = parse_schedule_photo(rgb, models_dir())
            now = _now_iso()
            if res.date is not None and not photo_date_plausible(res.date, datetime.fromisoformat(now).date()):
                # A misread year (2023 for 2026) would be saved silently: use the request date and
                # say so instead; the misread text is not shown as "the date on the photo" (T-115).
                res.notes = [n for n in res.notes if not n.startswith("date_from_text=")] + ["date_implausible"]
                res.date = None
            out = to_contract(res, date=res.date or now[:10], fetched_at=now)
            if res.date is None:
                out["notes"].append("date_from_fetch")  # the picture carried no date
            return out
        except ImportError as e:  # the server runs without the ML dependencies by default
            raise ApiError(503, "infer_not_configured", f"schedule parser deps missing: {e}") from e
        except ApiError:
            raise
        except Exception as e:
            raise ApiError(503, "infer_failed", f"schedule parsing failed: {e}") from e


_recognizer: Recognizer | None = None


def get_recognizer() -> Recognizer:
    global _recognizer
    if _recognizer is None:
        _recognizer = Recognizer()
    return _recognizer


def reset_recognizer() -> None:
    """Tests point SVITLO_MODELS_DIR at temporary models and reset the cache."""
    global _recognizer
    _recognizer = None


def _ctc_greedy(np: Any, logprobs: Any, charset: str) -> tuple[str, float]:
    """Greedy CTC over [steps, classes]; blank is index 0 (app/src/ml/decode.ts)."""
    idx = np.argmax(logprobs, axis=-1)
    prob = np.exp(logprobs)
    best = prob.max(axis=-1)
    out: list[str] = []
    conf = 1.0
    prev = 0
    for i, p in zip(idx, best, strict=True):
        i = int(i)
        if i != 0 and i != prev:
            if i - 1 >= len(charset):
                return "", 0.0
            out.append(charset[i - 1])
            conf = min(conf, float(p))
        prev = i
    text = "".join(out)
    return text, (conf if text else 0.0)


def _parse_percent(text: str) -> int | None:
    """The same rule as parsePercent in app/src/ml/decode.ts (whitespace stripped)."""
    match = re.fullmatch(r"(\d{1,3})%?", re.sub(r"\s", "", text))
    if not match or (len(match.group(1)) > 1 and match.group(1).startswith("0")):
        return None
    value = int(match.group(1))
    return value if value <= 100 else None


def _led_percent(lit: int, total: int) -> dict[str, int]:
    """The same rule as ledPercent in app/src/ml/decode.ts."""
    n = max(1, total)
    k = min(max(0, lit), n)
    if k == 0:
        return {"value": 0, "min": 0, "max": 5}
    lo, hi = _round_half_up_scalar((k - 1) / n * 100), _round_half_up_scalar(k / n * 100)
    return {"value": min(100, _round_half_up_scalar((lo + hi) / 2 / 5) * 5), "min": lo, "max": hi}


def _upload_image(file: UploadFile, pil: Any) -> Any:
    """Untrusted upload -> PIL image. Size and format are checked before decoding.

    Synchronous on purpose: the endpoints run in FastAPI's threadpool, and reading at most
    MAX_BYTES + 1 bytes is enough to reject an oversized upload without buffering all of it.
    """
    data = file.file.read(MAX_BYTES + 1)
    if not data or len(data) > MAX_BYTES:
        raise ApiError(400, "image_size", "the image is empty or larger than 12 MB")
    try:
        image = pil.open(io.BytesIO(data))
        image.load()  # PIL is lazy: force the parse here, so corrupt data answers 400
    except Exception as e:  # PIL raises several exception types on corrupt data
        raise ApiError(400, "image_decode", "the upload is not a readable image") from e
    return image


@router.post("/device")
def infer_device(file: UploadFile = File(...)) -> dict[str, Any]:
    """Device type from a photo of the whole device (CONTRACTS 5, device_type)."""
    _np, pil = _check_deps()
    image = _upload_image(file, pil)
    try:
        result = get_recognizer().device(image)
    except ApiError:
        raise
    except Exception as e:  # corrupt data, unexpected model outputs
        raise ApiError(503, "infer_failed", f"inference failed: {e}") from e
    return {"result": result, "updated_at": _now_iso()}


@router.post("/charge")
def infer_charge(
    file: UploadFile = File(...),
    known_total: int | None = Form(default=None),
) -> dict[str, Any]:
    """Charge from a photo: the exact percent on a display first, then the LED strip."""
    _np, pil = _check_deps()
    if known_total is not None and not 1 <= known_total <= 10:
        raise ApiError(422, "invalid_request", "known_total must be between 1 and 10")
    image = _upload_image(file, pil)
    try:
        result = get_recognizer().charge(image, known_total)
    except ApiError:
        raise
    except Exception as e:
        raise ApiError(503, "infer_failed", f"inference failed: {e}") from e
    return {"result": result, "updated_at": _now_iso()}


@router.post("/schedule-image")
def infer_schedule_image(file: UploadFile = File(...)) -> dict[str, Any]:
    """Schedule table photo -> days with kind photo (CONTRACTS 5, schedule_image_parser).

    The model is trained in T-034. Until it is exported this endpoint answers
    503 model_missing and the photo regions stay on manual queue selection.
    """
    _np, pil = _check_deps()
    image = _upload_image(file, pil)  # decoded here, so 400 answers come before 503 model_missing
    try:
        result = get_recognizer().schedule_image(image)
    except ApiError:
        raise
    except Exception as e:
        raise ApiError(503, "infer_failed", f"inference failed: {e}") from e
    return {"result": result, "updated_at": _now_iso()}
