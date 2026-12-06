"""T-140: augmentation v2 for the device-type classifier keeps tensor shapes and value range.

The training pipeline must still produce a 3 x 224 x 224 float tensor after the new non-ideal-photo
modules (motion blur, overexposure, small object, grain, JPEG round trip), and v1 must be unchanged
by default. Pure tensor checks, no weights and no GPU. Run from ml/:
    .venv/Scripts/python.exe -m unittest tests.test_device_augment
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
import torch

ML = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ML))

from train_device_type import (  # noqa: E402
    GaussNoise,
    MotionBlur,
    Overexpose,
    SmallObject,
    recompress,
    transforms,
)


def _rgb(h: int = 300, w: int = 400, seed: int = 0) -> np.ndarray:
    return np.random.default_rng(seed).integers(0, 256, size=(h, w, 3), dtype=np.uint8)


class DeviceAugmentV2(unittest.TestCase):
    def test_v2_train_pipeline_shape_and_finite(self) -> None:
        tf = transforms(224, True, True)
        for seed in range(5):
            out = tf(_rgb(seed=seed))
            self.assertEqual(tuple(out.shape), (3, 224, 224))
            self.assertEqual(out.dtype, torch.float32)
            self.assertTrue(torch.isfinite(out).all().item())

    def test_v1_train_pipeline_default_still_works(self) -> None:
        out = transforms(224, True)(_rgb())
        self.assertEqual(tuple(out.shape), (3, 224, 224))

    def test_motion_blur_changes_image_keeps_shape(self) -> None:
        x = torch.rand(3, 224, 224)
        y = MotionBlur(p=1.0)(x)
        self.assertEqual(tuple(y.shape), (3, 224, 224))
        self.assertFalse(torch.allclose(x, y))

    def test_overexpose_stays_in_unit_range(self) -> None:
        x = torch.rand(3, 224, 224)
        y = Overexpose(p=1.0)(x)
        self.assertTrue(float(y.min()) >= 0.0 and float(y.max()) <= 1.0)

    def test_small_object_keeps_shape(self) -> None:
        x = torch.rand(3, 224, 224)
        y = SmallObject(p=1.0, size=224)(x)
        self.assertEqual(tuple(y.shape), (3, 224, 224))

    def test_gauss_noise_keeps_range(self) -> None:
        x = torch.rand(3, 224, 224)
        y = GaussNoise(p=1.0)(x)
        self.assertEqual(tuple(y.shape), (3, 224, 224))
        self.assertTrue(float(y.min()) >= 0.0 and float(y.max()) <= 1.0)

    def test_recompress_round_trip_keeps_shape_and_dtype(self) -> None:
        img = _rgb(120, 160)
        out = recompress(img, 30)
        self.assertEqual(out.shape, img.shape)
        self.assertEqual(out.dtype, np.uint8)


if __name__ == "__main__":
    unittest.main()
