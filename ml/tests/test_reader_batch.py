"""T-146: the schedule digit reader runs in small batches, with the same answers in the same order.

Unfused (T-138) the reader computes in float; one batch of every crop of a photo took the hosted
server to ~900 MB and over its 512 MB limit. A fake session records the batch sizes, so no model
file is needed. Run from ml/:
    .venv/Scripts/python.exe -m unittest tests.test_reader_batch
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ML = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ML))

import schedparse.pipeline as P  # noqa: E402

CHARSET = "0123456789%.:-"


class FakeSession:
    """Reads one digit per crop from its mean brightness and records every batch size."""

    def __init__(self) -> None:
        self.batches: list[int] = []

    def run(self, _outputs, feeds):
        x = next(iter(feeds.values()))
        self.batches.append(x.shape[0])
        out = np.full((x.shape[0], 2, 1 + len(CHARSET)), -20.0, np.float32)
        for n in range(x.shape[0]):
            digit = int(round((float(x[n].mean()) + 1.0) * 4.5)) % 10
            out[n, 0, 1 + digit] = 0.0  # the digit at t=0
            out[n, 1, 0] = 0.0  # blank at t=1
        return [out]


class ReaderBatches(unittest.TestCase):
    def setUp(self) -> None:
        self.fake = FakeSession()
        entry = {"input": {"shape": [1, 1, 64, 192], "name": "x"}, "output": {"charset": CHARSET}}
        self._orig = (P._onnx_session, P._digits_entry_name)
        P._onnx_session = lambda models_dir, name: (self.fake, entry)
        P._digits_entry_name = lambda models_dir: "digits_tables"

    def tearDown(self) -> None:
        P._onnx_session, P._digits_entry_name = self._orig

    def test_many_crops_are_read_in_batches_of_at_most_reader_batch(self) -> None:
        crops = [np.full((20, 60, 3), 25 * (k % 10), np.uint8) for k in range(170)]
        got = P.make_digits_reader(Path("unused"))(crops)
        self.assertEqual(len(got), 170)
        self.assertTrue(all(b <= P.READER_BATCH for b in self.fake.batches), self.fake.batches)
        self.assertEqual(sum(self.fake.batches), 170)

        # the same answers, in the same order, as one call over every crop
        one = FakeSession()
        x = np.concatenate([self._prep(c) for c in crops], 0)
        expected = [P._decode_ctc(lp, CHARSET) for lp in one.run(None, {"x": x})[0]]
        self.assertEqual(got, expected)

    def test_no_crops_means_no_call(self) -> None:
        self.assertEqual(P.make_digits_reader(Path("unused"))([]), [])
        self.assertEqual(self.fake.batches, [])

    @staticmethod
    def _prep(c: np.ndarray) -> np.ndarray:
        """The reader's own preprocessing for a uniform crop: letterbox fill equals the crop."""
        g = np.full((64, 192), int(c[0, 0, 0] * 0.299 + c[0, 0, 1] * 0.587 + c[0, 0, 2] * 0.114 + 0.5), np.uint8)
        return ((g.astype(np.float32) / 255.0 - 0.5) / 0.5)[None, None]


if __name__ == "__main__":
    unittest.main()
