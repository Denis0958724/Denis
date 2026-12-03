"""Export trained checkpoints to ONNX, quantize to INT8 when accuracy allows, register in manifest.

Usage (from ml/):
  ../ml/.venv/Scripts/python.exe export_onnx.py device_type runs/device_type-XXXX/best.pt
  ../ml/.venv/Scripts/python.exe export_onnx.py digits runs/digits-XXXX/best.pt
  ../ml/.venv/Scripts/python.exe export_onnx.py charge_led runs/charge_led-XXXX/best.pt

Rule (prompt 4.3): INT8 is used when it loses at most `max_drop` points against FP32 on the same
evaluation set; otherwise FP32 is kept if it fits in 15 MB. Every exported graph is checked with
onnxruntime (CPU) against PyTorch on the same inputs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
from datetime import date
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
import torch
from common.utils import ML_DIR
from onnxruntime.quantization import (
    CalibrationDataReader,
    QuantFormat,
    QuantType,
    quantize_static,
)
from onnxruntime.quantization.shape_inference import quant_pre_process

MODELS_DIR = ML_DIR / "models"
MANIFEST = MODELS_DIR / "manifest.json"
MAX_BYTES = 15 * 1024 * 1024
OPSET = 17


class ArrayReader(CalibrationDataReader):
    def __init__(self, name: str, arrays: np.ndarray):
        self.name, self.arrays, self.i = name, arrays, 0

    def get_next(self):
        if self.i >= len(self.arrays):
            return None
        x = self.arrays[self.i:self.i + 1]
        self.i += 1
        return {self.name: x}


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def export(model: torch.nn.Module, sample: torch.Tensor, path: Path, in_name: str, out_name: str) -> None:
    model.eval()
    torch.onnx.export(model, (sample,), str(path), input_names=[in_name], output_names=[out_name],
                      opset_version=OPSET, dynamic_axes={in_name: {0: "n"}, out_name: {0: "n"}}, dynamo=False)
    onnx.checker.check_model(onnx.load(str(path)))


def ort_run(path: Path, x: np.ndarray, bs: int = 64) -> np.ndarray:
    so = ort.SessionOptions()
    so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    s = ort.InferenceSession(str(path), so, providers=["CPUExecutionProvider"])
    name = s.get_inputs()[0].name
    return np.concatenate([s.run(None, {name: x[i:i + bs]})[0] for i in range(0, len(x), bs)])


def quantize(fp32: Path, int8: Path, calib: np.ndarray, in_name: str, per_channel: bool = True) -> None:
    """Quantize through ASCII paths: ONNX shape inference cannot use Cyrillic paths on Windows."""
    int8.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="svitlo_qdq_") as tmp:
        tmp_path = Path(tmp)
        local_fp32 = tmp_path / "fp32.onnx"
        local_pre = tmp_path / "pre.onnx"
        local_int8 = tmp_path / "int8.onnx"
        local_fp32.write_bytes(fp32.read_bytes())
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
        int8.write_bytes(local_int8.read_bytes())


def update_manifest(entry: dict) -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    data = {"schema": 1, "models": []}
    if MANIFEST.exists():
        data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    data["models"] = [m for m in data["models"] if m["name"] != entry["name"]] + [entry]
    data["models"].sort(key=lambda m: m["name"])
    MANIFEST.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def choose(
    name: str,
    fp32: Path,
    int8: Path,
    score_fp32: float,
    score_int8: float,
    max_drop: float,
) -> tuple[Path, str]:
    final = MODELS_DIR / f"{name}.onnx"
    if score_fp32 - score_int8 <= max_drop:
        final.write_bytes(int8.read_bytes())
        prec = "int8"
    else:
        if fp32.stat().st_size > MAX_BYTES:
            raise SystemExit(f"INT8 loses {score_fp32 - score_int8:.3f} and FP32 is over 15 MB")
        final.write_bytes(fp32.read_bytes())
        prec = "fp32"
    return final, prec


# ---------------------------------------------------------------- device_type

def export_device_type(ckpt_path: Path, max_drop: float) -> None:
    from train_device_type import (
        ManifestDataset,
        build_model,
        load_rows,
        metrics,
        pick_threshold,
        transforms,
    )
    ck = torch.load(ckpt_path, map_location="cpu")
    cfg = ck["cfg"]
    classes = cfg["classes"]
    model = build_model(cfg["model"]["arch"], len(classes), cfg["model"]["dropout"])
    model.load_state_dict(ck["model"])
    model.eval()
    size = cfg["input"]["size"]
    rows = load_rows(cfg)
    tf = transforms(size, False)

    def arrays(split):
        ds = ManifestDataset([r for r in rows if r["split"] == split], classes, cfg["data"]["cache_side"], tf)
        xs = (
            np.stack([ds[i][0].numpy() for i in range(len(ds))])
            if len(ds)
            else np.zeros((0, 3, size, size), np.float32)
        )
        ys = np.array([y for _, y, _ in ds.items])
        return xs.astype(np.float32), ys

    xv, yv = arrays("val")
    xt, yt = arrays("test")
    tmp = ML_DIR / "runs" / "_export"
    tmp.mkdir(parents=True, exist_ok=True)
    fp32, int8 = tmp / "device_type.fp32.onnx", tmp / "device_type.int8.onnx"
    export(model, torch.zeros(1, 3, size, size), fp32, "image", "logits")
    with torch.no_grad():
        ref = model(torch.from_numpy(xv[:16])).numpy()
    diff = float(np.abs(ort_run(fp32, xv[:16]) - ref).max())
    rng = np.random.default_rng(0)
    calib = xv[rng.permutation(len(xv))[:200]]
    quantize(fp32, int8, calib, "image")

    def sm(z):
        z = z - z.max(1, keepdims=True)
        e = np.exp(z)
        return e / e.sum(1, keepdims=True)

    pv32, pv8 = sm(ort_run(fp32, xv)), sm(ort_run(int8, xv))
    pt32, pt8 = sm(ort_run(fp32, xt)), sm(ort_run(int8, xt))
    m32, m8 = metrics(pt32, yt, classes), metrics(pt8, yt, classes)
    v32, v8 = metrics(pv32, yv, classes), metrics(pv8, yv, classes)
    final, prec = choose("device_type", fp32, int8, v32["top1"], v8["top1"], max_drop)
    pv = pv8 if prec == "int8" else pv32
    thr = pick_threshold(pv, yv, cfg["eval"]["threshold_precision"])
    mt = m8 if prec == "int8" else m32
    entry = {
        "name": "device_type", "version": date.today().isoformat(), "file": final.name, "sha256": sha256(final),
        "size_bytes": final.stat().st_size, "precision": prec, "arch": cfg["model"]["arch"],
        "input": {"name": "image", "shape": [1, 3, size, size], "dtype": "float32", "layout": "NCHW",
                  "preprocess": {"resize_short": size, "center_crop": size, "scale": 1 / 255,
                                 "mean": [0.485, 0.456, 0.406], "std": [0.229, 0.224, 0.225]}},
        "output": {"name": "logits", "classes": classes, "postprocess": "softmax"},
        "threshold": thr["threshold"],
        "metrics": {"test_top1": mt["top1"], "test_top3": mt["top3"], "test_balanced_acc": mt["balanced_acc"],
                    "test_n": mt["n"], "val_top1_fp32": v32["top1"], "val_top1_int8": v8["top1"],
                    "test_top1_fp32": m32["top1"], "test_top1_int8": m8["top1"], "onnx_vs_torch_max_abs": diff},
        "license": (
            "weights: own training (MIT, this repo); "
            "backbone pretrained on ImageNet via torchvision (BSD-3-Clause)"
        ),
    }
    update_manifest(entry)
    report = {"fp32": {"val": v32, "test": m32}, "int8": {"val": v8, "test": m8}}
    (tmp / "device_type.export.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({k: entry[k] for k in ("file", "size_bytes", "precision", "threshold", "metrics")}, indent=2))


# ---------------------------------------------------------------- digits

def export_digits(ckpt_path: Path, max_drop: float) -> None:
    from nets.crnn import CHARSET, DigitCRNN
    from train_digits import build_val, load_real_test, normalize
    ck = torch.load(ckpt_path, map_location="cpu")
    cfg = ck["cfg"]
    model = DigitCRNN(cfg["model"]["width"])
    model.load_state_dict(ck["model"])
    model.eval()
    h, w = cfg["input"]["height"], cfg["input"]["width"]
    vx, vy = build_val(cfg)
    xv = normalize(vx).numpy()
    tmp = ML_DIR / "runs" / "_export"
    tmp.mkdir(parents=True, exist_ok=True)
    fp32, int8 = tmp / "digits.fp32.onnx", tmp / "digits.int8.onnx"
    export(model, torch.zeros(1, 1, h, w), fp32, "image", "logprobs")
    with torch.no_grad():
        ref = model(torch.from_numpy(xv[:16])).numpy()
    diff = float(np.abs(ort_run(fp32, xv[:16]) - ref).max())
    quantize(fp32, int8, xv[:300], "image")

    def seq_acc(lp, ys):
        from nets.crnn import greedy_decode
        preds = greedy_decode(torch.from_numpy(lp))
        return float(np.mean([p == g for (p, _), g in zip(preds, ys, strict=False)]))

    a32, a8 = seq_acc(ort_run(fp32, xv), vy), seq_acc(ort_run(int8, xv), vy)
    real = load_real_test(cfg)
    real_acc = None
    final, prec = choose("digits", fp32, int8, a32, a8, max_drop)
    if real is not None:
        real_acc = seq_acc(ort_run(final, normalize(real[0]).numpy()), real[1])
    entry = {
        "name": "digits", "version": date.today().isoformat(), "file": final.name, "sha256": sha256(final),
        "size_bytes": final.stat().st_size, "precision": prec, "arch": "conv CRNN + CTC",
        "input": {"name": "image", "shape": [1, 1, h, w], "dtype": "float32", "layout": "NCHW",
                  "preprocess": {"grayscale": "0.299R+0.587G+0.114B",
                                 "letterbox": "keep aspect, pad with median border value",
                                 "scale": 1 / 255, "mean": [0.5], "std": [0.5]}},
        "output": {"name": "logprobs", "shape": [1, 48, 1 + len(CHARSET)], "blank": 0, "charset": CHARSET,
                   "postprocess": "ctc greedy; confidence = min max-prob over emitted chars"},
        "metrics": {"synth_val_seq_acc_fp32": round(a32, 4), "synth_val_seq_acc_int8": round(a8, 4),
                    "real_test_seq_acc": None if real_acc is None else round(real_acc, 4),
                    "real_test_n": 0 if real is None else len(real[1]), "onnx_vs_torch_max_abs": diff},
        "license": "weights: own training on synthetic data (MIT, this repo); fonts used for synthesis are OFL-1.1",
    }
    update_manifest(entry)
    print(json.dumps({k: entry[k] for k in ("file", "size_bytes", "precision", "metrics")}, indent=2))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("model", choices=["device_type", "digits", "charge_led"])
    ap.add_argument("ckpt")
    ap.add_argument("--max-drop", type=float, default=0.015)
    a = ap.parse_args()
    ck = Path(a.ckpt)
    if not ck.is_absolute():
        ck = ML_DIR / ck
    if a.model == "device_type":
        export_device_type(ck, a.max_drop)
    elif a.model == "digits":
        export_digits(ck, a.max_drop)
    else:
        from train_charge_led import export_charge_led
        export_charge_led(ck, a.max_drop)


if __name__ == "__main__":
    main()
