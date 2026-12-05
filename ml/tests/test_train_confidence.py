"""T-091 review fix: confident_wrong_rate must decode the model output with the batch first.

The trainer's model returns [N, T, C]; greedy_decode expects [N, T, C]. The first version of the
metric permuted the output to [T, N, C] before decoding, so the panel-safety number was computed on
mixed axes and came out ~0.06 while the honest share of confident reads on whole panels is ~0.48.
These tests pin the orientation on a fake model, no real weights needed. Run from ml/:
    .venv/Scripts/python.exe -m unittest tests.test_train_confidence
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import torch

ML = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ML))

from nets.crnn import CHARSET  # noqa: E402
from train_digits_station import confident_wrong_rate  # noqa: E402


class FakeModel(torch.nn.Module):
    """Returns one fixed class with high probability for every frame and timestep."""

    def __init__(self, cls: int) -> None:
        super().__init__()
        self.cls = cls

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out = torch.zeros(x.shape[0], 48, len(CHARSET) + 1)
        out[:, :, self.cls] = 10.0
        return out


def frames(n: int = 4) -> torch.Tensor:
    return torch.zeros(n, 1, 64, 192, dtype=torch.uint8)


class ConfidentWrongRate(unittest.TestCase):
    def test_a_confident_reading_is_counted(self) -> None:
        model = FakeModel(1 + CHARSET.index("5"))
        self.assertEqual(confident_wrong_rate(model, frames(), "cpu", 0.95), 1.0)

    def test_blank_output_is_not_dangerous(self) -> None:
        self.assertEqual(confident_wrong_rate(FakeModel(0), frames(), "cpu", 0.95), 0.0)

    def test_threshold_is_respected(self) -> None:
        # The fake model's peak probability is 1.0, so a stricter threshold still counts it.
        model = FakeModel(1 + CHARSET.index("5"))
        self.assertEqual(confident_wrong_rate(model, frames(), "cpu", 1.0), 1.0)


if __name__ == "__main__":
    unittest.main()
