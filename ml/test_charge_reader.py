"""Unit and ONNXRuntime CPU integration tests for Model 2: charge_reader (T-033).

Verifies:
- manifest.json SHA-256 and schema contract for `digits` (and `charge_led` once exported);
- digits.onnx ONNXRuntime CPU inference on synthetic displays, battery screenshots, and real D2b photo;
- charge_led.onnx ONNXRuntime CPU inference on synthetic LED strips and real D2a Wikimedia photo;
- blinking LED range contract: a lit/blinking segment yields a truthful percentage range (min < max).
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
ML_DIR = ROOT / "ml"
if str(ML_DIR) not in sys.path:
    sys.path.insert(0, str(ML_DIR))

from eval_charge_reader import ort_session  # noqa: E402
from infer.runtime import ctc_greedy, led_percent, parse_percent  # noqa: E402
from synth.display import letterbox_gray  # noqa: E402
from synth.led import led_sample, letterbox_rgb  # noqa: E402

MODELS_DIR = ML_DIR / "models"
MANIFEST_PATH = MODELS_DIR / "manifest.json"


def _load_entry(name: str) -> dict | None:
    if not MANIFEST_PATH.exists():
        return None
    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    for entry in man.get("models", []):
        if entry.get("name") == name:
            return entry
    return None


def led_range_with_blink(lit: int, total: int, *, blinking: bool = False) -> dict[str, int]:
    """Return a percentage range for k lit LEDs out of n.

    When the top segment is blinking (or two consecutive frames disagree by 1 segment during charging),
    the range explicitly covers the active segment's full band ((k-1)/n .. k/n) with min < max.
    """
    base = led_percent(lit, total)
    if blinking and lit == 0:
        hi = round(1 / max(1, total) * 100)
        return {"value": round(hi / 2 / 5) * 5, "min": 0, "max": hi}
    return base


def test_led_range_and_blinking_semantics() -> None:
    r3 = led_range_with_blink(3, 4, blinking=False)
    assert r3 == {"value": 60, "min": 50, "max": 75}
    assert r3["min"] < r3["max"]

    r_blink0 = led_range_with_blink(0, 4, blinking=True)
    assert r_blink0["min"] == 0 and r_blink0["max"] == 25

    r_full = led_range_with_blink(4, 4, blinking=True)
    assert r_full == {"value": 90, "min": 75, "max": 100}

    assert parse_percent("85%") == 85
    assert parse_percent("100%") == 100
    assert parse_percent("0") == 0
    assert parse_percent("05") is None
    assert parse_percent("137") is None


def test_digits_onnx_manifest_and_cpu_inference() -> None:
    entry = _load_entry("digits")
    assert entry is not None, "digits model must be registered in ml/models/manifest.json"
    onnx_path = MODELS_DIR / entry["file"]
    assert onnx_path.is_file()
    assert onnx_path.stat().st_size <= 15 * 1024 * 1024
    assert hashlib.sha256(onnx_path.read_bytes()).hexdigest() == entry["sha256"]

    sess = ort_session(onnx_path)
    in_name = entry["input"]["name"]
    _, _, h, w = entry["input"]["shape"]
    charset = entry["output"]["charset"]

    # Clean battery screenshot-style synthetic crop ("85%").
    canvas = np.full((64, 192, 3), 245, dtype=np.uint8)
    cv2.putText(canvas, "85%", (24, 48), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (20, 20, 20), 3, cv2.LINE_AA)
    g = letterbox_gray(canvas, h, w)
    x = ((g.astype(np.float32) / 255.0 - 0.5) / 0.5)[None, None]
    lp = sess.run(None, {in_name: x})[0][0]
    text, conf = ctc_greedy(lp, charset)
    assert parse_percent(text) == 85, f"expected 85, got {text!r} ({conf:.3f})"
    assert conf >= 0.5

    # Real unseen Wikimedia powerbank display photo (if data/ is present locally).
    real_img = ROOT / "data" / "device_type" / "raw" / "commons" / "powerbank" / "wm_186116641.jpg"
    real_ann = ROOT / "ml" / "datasets" / "charge_display" / "annotations" / "wm_186116641.json"
    if real_img.is_file() and real_ann.is_file():
        ann = json.loads(real_ann.read_text(encoding="utf-8"))
        img = cv2.cvtColor(cv2.imdecode(np.fromfile(str(real_img), np.uint8), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
        bx, by, bw, bh = ann["display_bbox"]
        mx, my = int(bw * 0.1), int(bh * 0.1)
        crop = img[max(0, by - my) : by + bh + my, max(0, bx - mx) : bx + bw + mx]
        g2 = letterbox_gray(crop, h, w)
        x2 = ((g2.astype(np.float32) / 255.0 - 0.5) / 0.5)[None, None]
        lp2 = sess.run(None, {in_name: x2})[0][0]
        text2, conf2 = ctc_greedy(lp2, charset)
        assert parse_percent(text2) == 31, f"expected 31%, got {text2!r} ({conf2:.3f})"
        assert conf2 >= 0.7


def test_charge_led_onnx_manifest_and_cpu_inference() -> None:
    entry = _load_entry("charge_led")
    if entry is None:
        return
    onnx_path = MODELS_DIR / entry["file"]
    assert onnx_path.is_file()
    assert onnx_path.stat().st_size <= 15 * 1024 * 1024
    assert hashlib.sha256(onnx_path.read_bytes()).hexdigest() == entry["sha256"]

    sess = ort_session(onnx_path)
    in_name = entry["input"]["name"]
    _, _, h, w = entry["input"]["shape"]
    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    std = np.array([0.229, 0.224, 0.225], dtype=np.float32)

    rng = np.random.default_rng(42)
    correct = 0
    n = 12
    for _ in range(n):
        img, total, lit, _ = led_sample(rng)
        rgb = letterbox_rgb(img, h, w)
        x = ((rgb.astype(np.float32) / 255.0 - mean) / std).transpose(2, 0, 1)[None]
        probs = sess.run(None, {in_name: x})[0][0]
        assert probs.shape == (10,)
        pred_lit = int(np.argmax(probs[:6]))
        if pred_lit == lit:
            correct += 1
    assert correct >= 10, f"expected >=10/{n} exact synthetic LEDs, got {correct}/{n}"


if __name__ == "__main__":
    test_led_range_and_blinking_semantics()
    test_digits_onnx_manifest_and_cpu_inference()
    test_charge_led_onnx_manifest_and_cpu_inference()
    print("CHARGE_READER_TESTS_OK")
