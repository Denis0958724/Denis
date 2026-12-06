"""Export, quantize (Windows Cyrillic-path safe), evaluate, and register Model 2 (charge_reader).

Handles both sub-models of T-033:
- `digits`: DigitCRNN + CTC for 7-segment displays, battery screenshots, and schedule text headers.
- `charge_led`: MobileNetV3-Small 2-head LED segment counter (lit 0..5, total 2..5).

Reports honest, separated metrics on:
- synthetic validation (FP32 vs INT8, max abs diff vs PyTorch, CPU latency);
- real D2b single-line device displays vs multi-line BP monitor displays (`hf_bp_monitor`);
- real D2a Wikimedia powerbank LED strips (`manifest.csv`) and Flickr CC BY manual strips (`manifest_hunter.csv`);
- blinking-LED range semantics (2-frame toggle -> union interval).

Usage (from repo root):
  ml\\.venv\\Scripts\\python.exe ml/eval_charge_reader.py digits ml/runs/digits-XXXX/best.pt
  ml\\.venv\\Scripts\\python.exe ml/eval_charge_reader.py charge_led ml/runs/charge_led-XXXX/best.pt
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

import cv2
import numpy as np
import onnx
import onnxruntime as ort
import torch
from onnxruntime.quantization import (
    CalibrationDataReader,
    QuantFormat,
    QuantType,
    quantize_static,
)
from onnxruntime.quantization.shape_inference import quant_pre_process

from common.onnx_session import unfuse

ROOT = Path(__file__).resolve().parents[1]
ML_DIR = ROOT / "ml"
if str(ML_DIR) not in sys.path:
    sys.path.insert(0, str(ML_DIR))

MODELS_DIR = ML_DIR / "models"
MANIFEST_PATH = MODELS_DIR / "manifest.json"
MANIFEST_LOCK = ROOT / "locks" / "manifest.json.lock"
MAX_BYTES = 15 * 1024 * 1024

# Calibrated autosave thresholds (Denis's 2026-12-03 decision, docs/models/charge_reader.md).
# Display readings below 10 % are always sent to the prefilled confirmation sheet because
# single-digit false positives on cluttered multi-block panels are the main failure mode
# (e.g. Bluetti AC50B wide crop -> '7' at 0.939) and < 10 % is a critical battery state.
LED_AUTOSAVE_MIN_CONF = 0.90
LED_AUTOSAVE_MIN_LIT = 1
DISPLAY_AUTOSAVE_MIN_CONF = 0.95
DISPLAY_AUTOSAVE_MIN_PERCENT = 10


def is_safe_led_autosave(lit: int, total: int, conf: float) -> bool:
    """Return True only when an LED reading is safe to save without confirmation.

    `lit == 0` is never autosaved because plain dark/gray/empty frames also trigger `lit=0/4`
    at high confidence (~0.958, found on /v1/infer/charge by claude-j2f6); synced with result.ts.
    """
    return lit >= LED_AUTOSAVE_MIN_LIT and total >= 2 and lit <= total and conf >= LED_AUTOSAVE_MIN_CONF


def is_safe_display_autosave(percent: int | None, conf: float) -> bool:
    """Return True only when a digital display reading is safe to save without confirmation."""
    return percent is not None and percent >= DISPLAY_AUTOSAVE_MIN_PERCENT and conf >= DISPLAY_AUTOSAVE_MIN_CONF
OPSET = 17


class ArrayReader(CalibrationDataReader):
    def __init__(self, name: str, arrays: np.ndarray) -> None:
        self.name = name
        self.arrays = arrays
        self.i = 0

    def get_next(self) -> dict[str, np.ndarray] | None:
        if self.i >= len(self.arrays):
            return None
        batch = self.arrays[self.i : self.i + 1]
        self.i += 1
        return {self.name: batch}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def export_fp32_ascii(
    model: torch.nn.Module,
    sample: torch.Tensor,
    dest: Path,
    in_name: str,
    out_name: str,
) -> None:
    """Export ONNX through an ASCII temp directory so C++ protobuf never chokes on Cyrillic Windows paths."""
    model.eval()
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="svitlo_onnx_") as td:
        tmp_onnx = Path(td) / "model.onnx"
        torch.onnx.export(
            model,
            (sample,),
            str(tmp_onnx),
            input_names=[in_name],
            output_names=[out_name],
            opset_version=OPSET,
            dynamic_axes={in_name: {0: "n"}, out_name: {0: "n"}},
            dynamo=False,
        )
        onnx.checker.check_model(onnx.load(str(tmp_onnx)))
        dest.write_bytes(tmp_onnx.read_bytes())


def quantize_int8_ascii(
    fp32_src: Path,
    int8_dest: Path,
    calib: np.ndarray,
    in_name: str,
    *,
    per_channel: bool = True,
) -> None:
    """Static QDQ INT8 quantization inside an ASCII temp directory (Windows Cyrillic-path safe)."""
    int8_dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="svitlo_qdq_") as td:
        td_p = Path(td)
        local_fp32 = td_p / "fp32.onnx"
        local_pre = td_p / "pre.onnx"
        local_int8 = td_p / "int8.onnx"
        local_fp32.write_bytes(fp32_src.read_bytes())
        quant_pre_process(str(local_fp32), str(local_pre), skip_symbolic_shape=True)
        quantize_static(
            str(local_pre),
            str(local_int8),
            ArrayReader(in_name, calib),
            quant_format=QuantFormat.QDQ,
            activation_type=QuantType.QUInt8,
            weight_type=QuantType.QInt8,
            per_channel=per_channel,
        )
        onnx.checker.check_model(onnx.load(str(local_int8)))
        int8_dest.write_bytes(local_int8.read_bytes())


def ort_session(path: Path) -> ort.InferenceSession:
    """Load ONNXRuntime session from bytes so non-ASCII Windows paths work reliably."""
    # Unfused QDQ, as on the server (T-138): the measured numbers must not depend on the CPU (T-142).
    so = unfuse(ort.SessionOptions())
    so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    return ort.InferenceSession(path.read_bytes(), so, providers=["CPUExecutionProvider"])


def ort_run(path: Path, x: np.ndarray, bs: int = 64) -> np.ndarray:
    sess = ort_session(path)
    name = sess.get_inputs()[0].name
    if len(x) == 0:
        return np.zeros((0,), dtype=np.float32)
    return np.concatenate([sess.run(None, {name: x[i : i + bs]})[0] for i in range(0, len(x), bs)], axis=0)


def bench_latency_ms(path: Path, sample_1: np.ndarray, repeats: int = 30) -> float:
    sess = ort_session(path)
    name = sess.get_inputs()[0].name
    for _ in range(5):
        sess.run(None, {name: sample_1})
    t0 = time.perf_counter()
    for _ in range(repeats):
        sess.run(None, {name: sample_1})
    return round((time.perf_counter() - t0) * 1000.0 / repeats, 2)


def update_manifest_locked(entry: dict) -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_LOCK.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.time() + 60.0
    fd = None
    while time.time() < deadline:
        try:
            fd = os.open(str(MANIFEST_LOCK), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, f"antigravity-v8n4 {time.strftime('%Y-%m-%d %H:%M')}\n".encode())
            os.close(fd)
            break
        except FileExistsError:
            time.sleep(0.5)
    if fd is None:
        raise TimeoutError(f"Could not acquire {MANIFEST_LOCK}")
    try:
        data = {"schema": 1, "models": []}
        if MANIFEST_PATH.exists():
            data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        data["models"] = [m for m in data["models"] if m["name"] != entry["name"]] + [entry]
        data["models"].sort(key=lambda m: m["name"])
        MANIFEST_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    finally:
        MANIFEST_LOCK.unlink(missing_ok=True)


def evaluate_digits_real(onnx_path: Path, h: int, w: int) -> dict:
    from nets.crnn import CHARSET
    from synth.display import letterbox_gray
    from train_digits import lev

    sess = ort_session(onnx_path)
    in_name = sess.get_inputs()[0].name

    def run_crop(crop_rgb: np.ndarray) -> tuple[str, float]:
        g = letterbox_gray(crop_rgb, h, w)
        x = ((g.astype(np.float32) / 255.0 - 0.5) / 0.5)[None, None]
        lp = sess.run(None, {in_name: x})[0][0]
        idx = lp.argmax(-1)
        probs = np.exp(lp.max(-1))
        out, conf, prev = [], 1.0, 0
        for i, pi in zip(idx, probs, strict=True):
            if i != 0 and i != prev:
                out.append(CHARSET[int(i) - 1])
                conf = min(conf, float(pi))
            prev = int(i)
        return "".join(out), (conf if out else 0.0)

    man = ROOT / "ml" / "datasets" / "charge_display" / "manifest.csv"
    single_items: list[dict] = []
    bp_full_items: list[dict] = []
    bp_top_items: list[dict] = []

    if man.exists():
        with man.open(encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                if row.get("split") != "test" or row.get("is_synthetic") == "1":
                    continue
                ann = json.loads((ROOT / row["annotation_file"]).read_text(encoding="utf-8"))
                img = cv2.imdecode(np.fromfile(str(ROOT / row["file"]), np.uint8), cv2.IMREAD_COLOR)
                if img is None:
                    continue
                img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
                x, y, bw, bh = ann["display_bbox"]
                mx, my = int(bw * 0.1), int(bh * 0.1)
                crop = img[max(0, y - my) : y + bh + my, max(0, x - mx) : x + bw + mx]
                gt = ann["text"] + ("%" if ann.get("has_percent_sign") else "")
                pred, conf = run_crop(crop)
                rec = {
                    "file": Path(row["file"]).name,
                    "device_class": ann.get("device_class", "other"),
                    "gt": gt,
                    "pred": pred,
                    "conf": round(conf, 4),
                    "exact": pred == gt,
                    "edits": lev(pred, gt),
                }
                if ann.get("lines") and len(ann["lines"]) > 1:
                    bp_full_items.append(rec)
                    # Also test single-line top-third crop (systolic line = ann["text"]) to measure
                    # 7-segment legibility independently from multi-line layout mismatch.
                    top_crop = crop[: max(16, int(crop.shape[0] * 0.40)), :]
                    pred_t, conf_t = run_crop(top_crop)
                    bp_top_items.append(
                        {
                            "file": Path(row["file"]).name,
                            "gt": gt,
                            "pred": pred_t,
                            "conf": round(conf_t, 4),
                            "exact": pred_t == gt,
                            "edits": lev(pred_t, gt),
                        }
                    )
                else:
                    single_items.append(rec)

    def summarize(items: list[dict]) -> dict:
        if not items:
            return {"n": 0, "seq_acc": None, "char_acc": None}
        seq = sum(1 for r in items if r["exact"]) / len(items)
        edits = sum(r["edits"] for r in items)
        chars = sum(len(r["gt"]) for r in items)
        return {
            "n": len(items),
            "seq_acc": round(seq, 4),
            "char_acc": round(max(0.0, 1.0 - edits / max(1, chars)), 4),
        }

    return {
        "real_single_line": {**summarize(single_items), "details": single_items},
        "real_bp_multiline_full": summarize(bp_full_items),
        "real_bp_top_line_crop": summarize(bp_top_items),
    }


def export_digits(ckpt_path: Path, max_drop: float, *, val_size: int = 1000) -> dict:
    from nets.crnn import CHARSET, DigitCRNN, greedy_decode
    from synth.display import display_sample, letterbox_gray, line_sample
    from train_digits import lev, normalize

    ck = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    cfg = ck["cfg"]
    model = DigitCRNN(cfg["model"]["width"])
    model.load_state_dict(ck["model"])
    model.eval()
    h, w = cfg["input"]["height"], cfg["input"]["width"]

    rng = np.random.default_rng(cfg["data"]["val_seed"])
    disp_x, disp_y = [], []
    line_x, line_y = [], []
    n_disp = int(val_size * cfg["data"]["display_fraction"])
    n_line = val_size - n_disp
    for _ in range(n_disp):
        img, lab = display_sample(rng)
        disp_x.append(letterbox_gray(img, h, w))
        disp_y.append(lab)
    for _ in range(n_line):
        img, lab = line_sample(rng)
        line_x.append(letterbox_gray(img, h, w))
        line_y.append(lab)

    vx_all = torch.from_numpy(np.stack(disp_x + line_x))
    vy_all = disp_y + line_y
    xv = normalize(vx_all).numpy().astype(np.float32)

    tmp = ML_DIR / "runs" / "_export"
    fp32 = tmp / "digits.fp32.onnx"
    int8 = tmp / "digits.int8.onnx"
    export_fp32_ascii(model, torch.zeros(1, 1, h, w), fp32, "image", "logprobs")

    with torch.no_grad():
        ref = model(torch.from_numpy(xv[:16])).numpy()
    diff = float(np.abs(ort_run(fp32, xv[:16]) - ref).max())
    quantize_int8_ascii(fp32, int8, xv[:300], "image")

    def eval_arr(lp: np.ndarray, ys: list[str]) -> tuple[float, float]:
        preds = greedy_decode(torch.from_numpy(lp))
        seq = float(np.mean([p == g for (p, _), g in zip(preds, ys, strict=True)]))
        edits = sum(lev(p, g) for (p, _), g in zip(preds, ys, strict=True))
        chars = sum(len(g) for g in ys)
        return round(seq, 4), round(1.0 - edits / max(1, chars), 4)

    lp32 = ort_run(fp32, xv)
    lp8 = ort_run(int8, xv)
    s32, c32 = eval_arr(lp32, vy_all)
    s8, c8 = eval_arr(lp8, vy_all)

    final = MODELS_DIR / "digits.onnx"
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    if s32 - s8 <= max_drop:
        final.write_bytes(int8.read_bytes())
        prec = "int8"
        lp_fin = lp8
    else:
        if fp32.stat().st_size > MAX_BYTES:
            raise SystemExit(f"INT8 loses {s32 - s8:.4f} and FP32 > 15 MB")
        final.write_bytes(fp32.read_bytes())
        prec = "fp32"
        lp_fin = lp32

    disp_seq, disp_char = eval_arr(lp_fin[:n_disp], disp_y)
    line_seq, line_char = eval_arr(lp_fin[n_disp:], line_y)
    real_eval = evaluate_digits_real(final, h, w)
    lat_ms = bench_latency_ms(final, xv[:1])

    entry = {
        "name": "digits",
        "version": date.today().isoformat(),
        "file": final.name,
        "sha256": sha256_file(final),
        "size_bytes": final.stat().st_size,
        "precision": prec,
        "arch": "conv CRNN + CTC",
        "input": {
            "name": "image",
            "shape": [1, 1, h, w],
            "dtype": "float32",
            "layout": "NCHW",
            "preprocess": {
                "grayscale": "0.299R+0.587G+0.114B",
                "letterbox": "keep aspect, pad with median border value",
                "scale": 1 / 255,
                "mean": [0.5],
                "std": [0.5],
            },
        },
        "output": {
            "name": "logprobs",
            "shape": [1, 48, 1 + len(CHARSET)],
            "blank": 0,
            "charset": CHARSET,
            "postprocess": "ctc greedy; confidence = min max-prob over emitted chars",
        },
        "metrics": {
            "synth_val_n": val_size,
            "synth_val_seq_acc_fp32": s32,
            "synth_val_char_acc_fp32": c32,
            "synth_val_seq_acc_int8": s8,
            "synth_val_char_acc_int8": c8,
            "synth_display_seq_acc": disp_seq,
            "synth_display_char_acc": disp_char,
            "synth_line_seq_acc": line_seq,
            "synth_line_char_acc": line_char,
            "real_single_line_n": real_eval["real_single_line"]["n"],
            "real_single_line_seq_acc": real_eval["real_single_line"]["seq_acc"],
            "real_single_line_char_acc": real_eval["real_single_line"]["char_acc"],
            "real_bp_top_line_n": real_eval["real_bp_top_line_crop"]["n"],
            "real_bp_top_line_char_acc": real_eval["real_bp_top_line_crop"]["char_acc"],
            "onnx_vs_torch_max_abs": round(diff, 7),
            "cpu_latency_ms": lat_ms,
        },
        "license": "weights: own training on synthetic data (MIT, this repo); fonts used for synthesis are OFL-1.1",
    }
    update_manifest_locked(entry)
    report = {"entry": entry, "real_eval": real_eval, "ckpt": str(ckpt_path)}
    (tmp / "digits.export.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


def evaluate_led_real(onnx_path: Path, h: int, w: int) -> dict:
    from train_charge_led import classical_count, crop_strip, to_input

    from nets.led_counter import TOTAL_MIN
    from synth.led import letterbox_rgb

    sess = ort_session(onnx_path)
    in_name = sess.get_inputs()[0].name

    def eval_manifest(man_path: Path, allowed_splits: set[str], skip_unknown: bool = True) -> dict:
        if not man_path.exists():
            return {"n": 0, "lit_acc": None, "lit_within_1": None, "classical_lit_acc": None, "details": []}
        details = []
        with man_path.open(encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                if row.get("split") not in allowed_splits or row.get("is_synthetic") == "1":
                    continue
                ann = json.loads((ROOT / row["annotation_file"]).read_text(encoding="utf-8"))
                if skip_unknown and ann.get("label_status") == "unknown":
                    continue
                img = cv2.imdecode(np.fromfile(str(ROOT / row["file"]), np.uint8), cv2.IMREAD_COLOR)
                if img is None:
                    continue
                img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
                crop = letterbox_rgb(crop_strip(img, ann["strip_bbox"]), h, w)
                x = to_input(torch.from_numpy(crop[None])).numpy().astype(np.float32)
                p = sess.run(None, {in_name: x})[0][0]
                lit_pred = int(np.argmax(p[:6]))
                tot_pred = int(np.argmax(p[6:10])) + TOTAL_MIN
                base_pred = classical_count(crop)
                gt_lit = int(ann["n_lit"])
                gt_tot = int(ann["n_segments"])
                details.append(
                    {
                        "file": Path(row["file"]).name,
                        "split": row.get("split"),
                        "gt_lit": gt_lit,
                        "gt_total": gt_tot,
                        "pred_lit": lit_pred,
                        "pred_total": tot_pred,
                        "conf": round(float(p[lit_pred]), 4),
                        "classical_lit": base_pred,
                    }
                )
        if not details:
            return {"n": 0, "lit_acc": None, "lit_within_1": None, "classical_lit_acc": None, "details": []}
        n = len(details)
        return {
            "n": n,
            "lit_acc": round(sum(1 for d in details if d["pred_lit"] == d["gt_lit"]) / n, 4),
            "lit_within_1": round(sum(1 for d in details if abs(d["pred_lit"] - d["gt_lit"]) <= 1) / n, 4),
            "total_acc": round(sum(1 for d in details if d["pred_total"] == d["gt_total"]) / n, 4),
            "classical_lit_acc": round(sum(1 for d in details if d["classical_lit"] == d["gt_lit"]) / n, 4),
            "details": details,
        }

    wm_test = eval_manifest(ROOT / "ml" / "datasets" / "charge_led" / "manifest.csv", {"test"})
    wm_all = eval_manifest(ROOT / "ml" / "datasets" / "charge_led" / "manifest.csv", {"test", "val"})
    hunter_clean = eval_manifest(
        ROOT / "ml" / "datasets" / "charge_led" / "manifest_hunter.csv", {"train", "test", "val"}, skip_unknown=True
    )
    seen_files: set[str] = set()
    all_details: list[dict] = []
    for item in wm_all["details"] + hunter_clean["details"]:
        if item["file"] not in seen_files:
            seen_files.add(item["file"])
            all_details.append(item)
    n_all = len(all_details)
    combined = {
        "n": n_all,
        "lit_acc": round(sum(1 for d in all_details if d["pred_lit"] == d["gt_lit"]) / max(1, n_all), 4),
        "lit_within_1": round(sum(1 for d in all_details if abs(d["pred_lit"] - d["gt_lit"]) <= 1) / max(1, n_all), 4),
        "total_acc": round(sum(1 for d in all_details if d["pred_total"] == d["gt_total"]) / max(1, n_all), 4),
        "classical_lit_acc": round(
            sum(1 for d in all_details if d["classical_lit"] == d["gt_lit"]) / max(1, n_all), 4
        ),
    }
    return {
        "wikimedia_test": wm_test,
        "hunter_manual_clean": hunter_clean,
        "all_verified_real": combined,
    }


def export_charge_led(ckpt_path: Path, max_drop: float) -> dict:
    from train_charge_led import load_shards, to_input

    from nets.led_counter import TOTAL_MIN, LedCounter, LedCounterExport

    ck = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    cfg = ck["cfg"]
    m = LedCounter(cfg["model"]["dropout"], pretrained=False)
    m.load_state_dict(ck["model"])
    wrapped = LedCounterExport(m).eval()
    h, w = cfg["input"]["height"], cfg["input"]["width"]

    x, y = load_shards(cfg["data"]["shards"])
    n_val = max(200, int(len(x) * cfg["data"]["val_fraction"]))
    xv, yv = x[-n_val:], y[-n_val:]
    xin = to_input(xv).numpy().astype(np.float32)

    tmp = ML_DIR / "runs" / "_export"
    fp32 = tmp / "charge_led.fp32.onnx"
    int8 = tmp / "charge_led.int8.onnx"
    export_fp32_ascii(wrapped, torch.zeros(1, 3, h, w), fp32, "image", "probs")

    with torch.no_grad():
        ref = wrapped(torch.from_numpy(xin[:16])).numpy()
    diff = float(np.abs(ort_run(fp32, xin[:16]) - ref).max())
    quantize_int8_ascii(fp32, int8, xin[:300], "image")

    def eval_p(p: np.ndarray, yy: torch.Tensor) -> dict:
        yn = yy.numpy()
        lit_pred = p[:, :6].argmax(1)
        tot_pred = p[:, 6:10].argmax(1) + TOTAL_MIN
        vis = yn[:, 2].astype(bool)
        return {
            "lit_acc": round(float((lit_pred == yn[:, 1]).mean()), 4),
            "lit_within_1": round(float((np.abs(lit_pred - yn[:, 1]) <= 1).mean()), 4),
            "total_acc_visible": round(float((tot_pred[vis] == yn[vis, 0]).mean()), 4) if vis.any() else None,
        }

    m32 = eval_p(ort_run(fp32, xin), yv)
    m8 = eval_p(ort_run(int8, xin), yv)

    final = MODELS_DIR / "charge_led.onnx"
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    if m32["lit_acc"] - m8["lit_acc"] <= max_drop:
        final.write_bytes(int8.read_bytes())
        prec = "int8"
    else:
        if fp32.stat().st_size > MAX_BYTES:
            raise SystemExit(f"INT8 loses {m32['lit_acc'] - m8['lit_acc']:.4f} and FP32 > 15 MB")
        final.write_bytes(fp32.read_bytes())
        prec = "fp32"

    real_eval = evaluate_led_real(final, h, w)
    lat_ms = bench_latency_ms(final, xin[:1])

    entry = {
        "name": "charge_led",
        "version": date.today().isoformat(),
        "file": final.name,
        "sha256": sha256_file(final),
        "size_bytes": final.stat().st_size,
        "precision": prec,
        "arch": "MobileNetV3-Small + 2 heads",
        "input": {
            "name": "image",
            "shape": [1, 3, h, w],
            "dtype": "float32",
            "layout": "NCHW",
            "preprocess": {
                "crop": "guide frame, aspect 3:1",
                "letterbox": "keep aspect, pad with median border colour",
                "scale": 1 / 255,
                "mean": [0.485, 0.456, 0.406],
                "std": [0.229, 0.224, 0.225],
            },
        },
        "output": {
            "name": "probs",
            "shape": [1, 10],
            "layout": "lit 0..5 (6) | total 2..5 (4)",
            "postprocess": "percent range = ((lit-1)/total, lit/total], total from device profile when known",
        },
        "metrics": {
            "synth_val_n": len(yv),
            "synth_val_lit_acc_fp32": m32["lit_acc"],
            "synth_val_lit_acc_int8": m8["lit_acc"],
            "synth_val_total_acc_visible": m8["total_acc_visible"] if prec == "int8" else m32["total_acc_visible"],
            "real_test_n": real_eval["wikimedia_test"]["n"],
            "real_test_lit_acc": real_eval["wikimedia_test"]["lit_acc"],
            "real_all_verified_n": real_eval["all_verified_real"]["n"],
            "real_all_verified_lit_acc": real_eval["all_verified_real"]["lit_acc"],
            "real_all_verified_within_1": real_eval["all_verified_real"]["lit_within_1"],
            "real_classical_baseline_lit_acc": real_eval["all_verified_real"]["classical_lit_acc"],
            "onnx_vs_torch_max_abs": round(diff, 7),
            "cpu_latency_ms": lat_ms,
        },
        "license": (
            "weights: own training on synthetic data (MIT, this repo); "
            "backbone ImageNet-pretrained via torchvision (BSD-3-Clause)"
        ),
    }
    update_manifest_locked(entry)
    report = {"entry": entry, "real_eval": real_eval, "ckpt": str(ckpt_path)}
    (tmp / "charge_led.export.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("model", choices=["digits", "charge_led"])
    ap.add_argument("ckpt")
    ap.add_argument("--max-drop", type=float, default=0.015)
    ap.add_argument("--val-size", type=int, default=1000)
    args = ap.parse_args()
    ckpt = Path(args.ckpt)
    if not ckpt.is_absolute():
        ckpt = ROOT / ckpt
    if args.model == "digits":
        rep = export_digits(ckpt, args.max_drop, val_size=args.val_size)
    else:
        rep = export_charge_led(ckpt, args.max_drop)
    print(json.dumps(rep["entry"], indent=2, ensure_ascii=False))
    print("=== REAL EVAL ===")
    print(json.dumps(rep["real_eval"], indent=2, ensure_ascii=False))
    shutil.rmtree(ML_DIR / "runs" / "_export_tmp", ignore_errors=True)


if __name__ == "__main__":
    main()
