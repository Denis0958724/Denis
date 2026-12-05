"""Smoke checks for the shared ML environment and ONNX export contract."""
from __future__ import annotations

import hashlib
import json
import random
import tempfile
import unittest
from pathlib import Path

import numpy as np
import onnx
import torch

from common.utils import ML_DIR, load_config, seed_everything
from export_onnx import MAX_BYTES, export, ort_run, quantize


class EnvironmentTests(unittest.TestCase):
    def test_training_skeleton_and_fixed_seeds(self) -> None:
        entrypoints = [
            "train_device_type.py",
            "train_digits.py",
            "train_charge_led.py",
            "train_table_seg.py",
            "eval_schedule_parser.py",
            "eval_schedule_synth.py",
            "export_onnx.py",
        ]
        for name in entrypoints:
            self.assertTrue((ML_DIR / name).is_file(), name)

        for name in ["device_type", "digits", "charge_led", "table_seg", "outage_text"]:
            cfg = load_config(ML_DIR / "configs" / f"{name}.yaml")
            self.assertIsInstance(cfg.get("seed"), int, name)

        seed_everything(20261203)
        first = (random.random(), np.random.rand(4), torch.rand(4))
        seed_everything(20261203)
        second = (random.random(), np.random.rand(4), torch.rand(4))
        self.assertEqual(first[0], second[0])
        np.testing.assert_array_equal(first[1], second[1])
        torch.testing.assert_close(first[2], second[2], rtol=0, atol=0)

    def test_onnx_export_matches_pytorch_on_cpu(self) -> None:
        seed_everything(20261203)
        model = torch.nn.Sequential(torch.nn.Flatten(), torch.nn.Linear(6, 4)).eval()
        sample = torch.zeros(1, 1, 2, 3, dtype=torch.float32)
        (ML_DIR / "runs").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="_env_smoke_", dir=ML_DIR / "runs") as tmp:
            path = Path(tmp) / "smoke.onnx"
            export(model, sample, path, "image", "logits")
            onnx.checker.check_model(onnx.load(str(path)))

            x = np.random.default_rng(20261203).normal(size=(3, 1, 2, 3)).astype(np.float32)
            with torch.no_grad():
                expected = model(torch.from_numpy(x)).numpy()
            actual = ort_run(path, x, bs=2)
            np.testing.assert_allclose(actual, expected, rtol=1e-5, atol=1e-6)

    def test_int8_quantization_handles_non_ascii_paths(self) -> None:
        seed_everything(20261203)
        model = torch.nn.Sequential(torch.nn.Flatten(), torch.nn.Linear(6, 4)).eval()
        sample = torch.zeros(1, 1, 2, 3, dtype=torch.float32)
        (ML_DIR / "runs").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="_env_smoke_", dir=ML_DIR / "runs") as tmp:
            fp32 = Path(tmp) / "модель.fp32.onnx"
            int8 = Path(tmp) / "модель.int8.onnx"
            export(model, sample, fp32, "image", "logits")
            calib = np.random.default_rng(20261203).normal(size=(4, 1, 2, 3)).astype(np.float32)
            quantize(fp32, int8, calib, "image")

            onnx.checker.check_model(onnx.load(str(int8)))
            actual = ort_run(int8, calib[:2])
            self.assertEqual(actual.shape, (2, 4))

    def test_model_manifest_matches_files(self) -> None:
        path = ML_DIR / "models" / "manifest.json"
        registry = json.loads(path.read_text(encoding="utf-8"))
        self.assertIsInstance(registry.get("models"), list)
        required = {"name", "version", "file", "sha256", "size_bytes", "input", "output", "metrics", "license"}
        for entry in registry["models"]:
            with self.subTest(model=entry.get("name")):
                self.assertFalse(required - entry.keys())
                model_path = path.parent / entry["file"]
                self.assertTrue(model_path.is_file())
                payload = model_path.read_bytes()
                self.assertEqual(entry["size_bytes"], len(payload))
                self.assertLessEqual(len(payload), MAX_BYTES)
                self.assertEqual(entry["sha256"], hashlib.sha256(payload).hexdigest())


if __name__ == "__main__":
    unittest.main()
