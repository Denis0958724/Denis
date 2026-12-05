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
    """One class with high probability; by default for every frame and timestep."""

    def __init__(self, cls: int, only_frame: int | None = None) -> None:
        super().__init__()
        self.cls = cls
        self.only_frame = only_frame

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out = torch.zeros(x.shape[0], 48, len(CHARSET) + 1)
        if self.only_frame is None:
            out[:, :, self.cls] = 10.0
        else:
            out[:, :, 0] = 10.0  # the other frames are blank
            out[self.only_frame, :, :] = 0.0
            out[self.only_frame, :, self.cls] = 10.0
        return torch.log_softmax(out, dim=-1)  # greedy_decode exponentiates log-probs


def frames(n: int = 4) -> torch.Tensor:
    return torch.zeros(n, 1, 64, 192, dtype=torch.uint8)


class ConfidentWrongRate(unittest.TestCase):
    def test_a_confident_reading_is_counted(self) -> None:
        model = FakeModel(1 + CHARSET.index("5"))
        self.assertEqual(confident_wrong_rate(model, frames(), "cpu", 0.95), 1.0)

    def test_a_mixed_batch_counts_only_the_confident_frame(self) -> None:
        # The orientation test: frame 0 decodes "5" on every timestep, frames 1..3 stay blank.
        # With [N, T, C] (correct) the rate is 1/4; with the old [T, N, C] permute every one of the
        # 48 timesteps would look like a confident frame and the rate would be 1.0.
        model = FakeModel(1 + CHARSET.index("5"), only_frame=0)
        self.assertAlmostEqual(confident_wrong_rate(model, frames(4), "cpu", 0.95), 0.25, places=6)

    def test_blank_output_is_not_dangerous(self) -> None:
        self.assertEqual(confident_wrong_rate(FakeModel(0), frames(), "cpu", 0.95), 0.0)

    def test_threshold_is_respected(self) -> None:
        # log_softmax peak is just below 1.0, so a threshold of exactly 1.0 counts nothing while 0.95 counts.
        model = FakeModel(1 + CHARSET.index("5"))
        self.assertEqual(confident_wrong_rate(model, frames(), "cpu", 0.95), 1.0)
        self.assertEqual(confident_wrong_rate(model, frames(), "cpu", 1.0), 0.0)


if __name__ == "__main__":
    unittest.main()
