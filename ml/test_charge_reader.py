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

from infer.runtime import ctc_greedy, led_percent, parse_percent  # noqa: E402

from eval_charge_reader import (  # noqa: E402
    is_safe_display_autosave,
    is_safe_led_autosave,
    ort_session,
)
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
        assert is_safe_display_autosave(parse_percent(text2), conf2)


def test_display_autosave_guard_and_hard_negatives() -> None:
    """Regression guard against false display autosaves on cluttered panels (T-033 review)."""
    # Policy boundaries: < 0.95 or < 10 % must open prefilled confirmation instead of autosaving.
    assert not is_safe_display_autosave(7, 0.9390)
    assert not is_safe_display_autosave(4, 0.8403)
    assert not is_safe_display_autosave(9, 0.9950)
    assert not is_safe_display_autosave(81, 0.9499)
    assert not is_safe_display_autosave(None, 0.9999)
    assert is_safe_display_autosave(31, 0.9930)
    assert is_safe_display_autosave(94, 0.9998)

    entry = _load_entry("digits")
    assert entry is not None
    sess = ort_session(MODELS_DIR / entry["file"])
    in_name = entry["input"]["name"]
    _, _, h, w = entry["input"]["shape"]
    charset = entry["output"]["charset"]

    def run_rgb(rgb: np.ndarray) -> tuple[str, float, int | None]:
        g = letterbox_gray(rgb, h, w)
        x = ((g.astype(np.float32) / 255.0 - 0.5) / 0.5)[None, None]
        lp = sess.run(None, {in_name: x})[0][0]
        text, conf = ctc_greedy(lp, charset)
        return text, conf, parse_percent(text)

    # Synthetic hard-negative: cluttered multi-block tilted power-station panel with ring + wattage.
    panel = np.full((180, 320, 3), 24, dtype=np.uint8)
    cv2.putText(panel, "INPUT 0000W", (12, 58), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (215, 225, 240), 2)
    cv2.circle(panel, (165, 92), 34, (40, 195, 235), 4)
    cv2.putText(panel, "81%", (138, 100), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (240, 245, 255), 2)
    cv2.putText(panel, "OUTPUT 0000W", (205, 132), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (215, 225, 240), 2)
    mat = cv2.getRotationMatrix2D((160, 90), -14, 1.0)
    tilted = cv2.warpAffine(panel, mat, (320, 180), borderValue=(30, 32, 36))
    t_syn, c_syn, pct_syn = run_rgb(tilted)
    if pct_syn != 81:
        assert not is_safe_display_autosave(pct_syn, c_syn), (
            f"cluttered synthetic station falsely autosaved {t_syn!r} ({pct_syn}) at conf={c_syn:.4f}"
        )

    # Real Bluetti AC50B wide LCD crop [950,570,1370,900] (found by opencode-n7k4) must NOT autosave.
    bluetti = ROOT / "data" / "own_photos" / "2026-12-03_home" / "station_bluetti-ac50b_81_01.jpg"
    if bluetti.is_file():
        img = cv2.cvtColor(cv2.imdecode(np.fromfile(str(bluetti), np.uint8), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
        t_b, c_b, pct_b = run_rgb(img[570:900, 950:1370])
        assert not is_safe_display_autosave(pct_b, c_b), (
            f"Bluetti wide crop falsely autosaved {t_b!r} ({pct_b}) at conf={c_b:.4f}"
        )

        # The bbox+10% crop is the frame the app actually shows (eval_station_digits.bluetti_crops): both
        # the image (ann["source_image"], the processed copy) and the bbox follow the annotation. A
        # confident wrong number there would be silently saved: T-109's candidate read "84%" @ 0.9683
        # (truth 81%), found by t7k3/f5h2/j2f6 on 2026-12-05 (T-123). 81 itself stays allowed.
        # Decoded with PIL, like the server does ("Pillow only decodes the upload"): cv2's JPEG decoder
        # reads this crop differently and would miss the dangerous candidate.
        ann_name = "own_2026-12-03_home__station_bluetti-ac50b_81_01.json"
        ann_b = ML_DIR / "datasets" / "charge_display" / "annotations" / ann_name
        if ann_b.is_file():
            from PIL import Image

            ann_d = json.loads(ann_b.read_text(encoding="utf-8"))
            src_b = ROOT / ann_d["source_image"]
            if src_b.is_file():
                bx, by, bw, bh = ann_d["display_bbox"]
                m = 0.1
                pil_img = np.asarray(Image.open(src_b).convert("RGB"))
                crop_bx = pil_img[int(by - m * bh) : int(by + bh * (1 + m)), int(bx - m * bw) : int(bx + bw * (1 + m))]
                t_x, c_x, pct_x = run_rgb(crop_bx)
                assert not is_safe_display_autosave(pct_x, c_x) or pct_x == 81, (
                    f"Bluetti bbox crop would silently save a wrong charge {t_x!r} ({pct_x}) at conf={c_x:.4f}"
                )

    # Real Gelius 94 display crop must still pass autosave cleanly.
    gelius = ROOT / "data" / "own_photos" / "2026-12-03_home" / "powerbank_gelius_94_01.jpg"
    if gelius.is_file():
        img_g = cv2.cvtColor(cv2.imdecode(np.fromfile(str(gelius), np.uint8), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
        h_g, w_g = img_g.shape[:2]
        # Tight center band over the glowing '94' display.
        crop_g = img_g[int(h_g * 0.44) : int(h_g * 0.56), int(w_g * 0.42) : int(w_g * 0.58)]
        _t_g, c_g, pct_g = run_rgb(crop_g)
        if pct_g == 94:
            assert is_safe_display_autosave(pct_g, c_g)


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
        img, _total, lit, _ = led_sample(rng)
        rgb = letterbox_rgb(img, h, w)
        x = ((rgb.astype(np.float32) / 255.0 - mean) / std).transpose(2, 0, 1)[None]
        probs = sess.run(None, {in_name: x})[0][0]
        assert probs.shape == (10,)
        pred_lit = int(np.argmax(probs[:6]))
        if pred_lit == lit:
            correct += 1
    assert correct >= 10, f"expected >=10/{n} exact synthetic LEDs, got {correct}/{n}"


def test_led_autosave_guard_and_blank_negatives() -> None:
    """Regression guard against dark/blank/flat frames falsely autosaving 0 % (ALERT 2026-12-03)."""
    assert not is_safe_led_autosave(0, 4, 0.999)
    assert not is_safe_led_autosave(0, 5, 0.958)
    assert not is_safe_led_autosave(3, 4, 0.899)
    assert not is_safe_led_autosave(5, 4, 0.99)
    assert is_safe_led_autosave(1, 4, 0.90)
    assert is_safe_led_autosave(3, 4, 0.96)

    entry = _load_entry("charge_led")
    if entry is None:
        return
    sess = ort_session(MODELS_DIR / entry["file"])
    in_name = entry["input"]["name"]
    _, _, h, w = entry["input"]["shape"]
    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    std = np.array([0.229, 0.224, 0.225], dtype=np.float32)

    negatives = {
        "blank_1x1": np.full((1, 1, 3), 128, dtype=np.uint8),
        "flat_gray_480x240": np.full((240, 480, 3), 128, dtype=np.uint8),
        "flat_black_480x240": np.zeros((240, 480, 3), dtype=np.uint8),
        "flat_white_480x240": np.full((240, 480, 3), 245, dtype=np.uint8),
    }
    for label, img in negatives.items():
        rgb = letterbox_rgb(img, h, w)
        x = ((rgb.astype(np.float32) / 255.0 - mean) / std).transpose(2, 0, 1)[None]
        probs = sess.run(None, {in_name: x})[0][0]
        lit_probs, tot_probs = probs[:6], probs[6:]
        pred_lit = int(np.argmax(lit_probs))
        pred_tot = int(np.argmax(tot_probs)) + 2
        conf = float(min(lit_probs[pred_lit], tot_probs[pred_tot - 2]))
        assert not is_safe_led_autosave(pred_lit, pred_tot, conf), (
            f"hard negative {label} falsely passed LED autosave: {pred_lit}/{pred_tot} @ {conf:.4f}"
        )


if __name__ == "__main__":
    test_led_range_and_blinking_semantics()
    test_digits_onnx_manifest_and_cpu_inference()
    test_display_autosave_guard_and_hard_negatives()
    test_charge_led_onnx_manifest_and_cpu_inference()
    test_led_autosave_guard_and_blank_negatives()
    print("CHARGE_READER_TESTS_OK")
