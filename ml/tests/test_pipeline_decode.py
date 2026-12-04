"""T-087 review fix: the CTC decoder of schedparse.pipeline must report an honest confidence.

The old code collapsed the symbols and then indexed the probability matrix with those collapsed
positions, so a clean read of "1.1" came back with confidence ~4e-13 and every card parse had
cell_confidence_min = 0. These tests pin the decode on synthetic log-probabilities, no model
needed. Run from ml/:
    .venv/Scripts/python.exe -m unittest tests.test_pipeline_decode
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ML = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ML))

from schedparse.pipeline import _decode_ctc  # noqa: E402

CHARSET = "0123456789%.:-"


def logits(rows: list[tuple[int, float]], n_classes: int = 1 + len(CHARSET)) -> np.ndarray:
    """Build [T, C] log-probs: each row is (class, probability), the rest of the mass is spread."""
    out = np.zeros((len(rows), n_classes), np.float64)
    for t, (cls, p) in enumerate(rows):
        out[t, :] = (1.0 - p) / (n_classes - 1)
        out[t, cls] = p
    out = out / out.sum(1, keepdims=True)
    return np.log(out)


def class_of(char: str) -> int:
    return 1 + CHARSET.index(char)


class DecodeConfidence(unittest.TestCase):
    def test_clean_read_has_high_confidence(self):
        # blank, "1", blank, "1" (repeat, must collapse), ".", "1", blank
        rows = [(0, 0.99), (class_of("1"), 0.95), (class_of("1"), 0.90), (0, 0.99),
                (class_of("."), 0.97), (class_of("1"), 0.92), (0, 0.99)]
        text, conf = _decode_ctc(logits(rows), CHARSET)
        self.assertEqual(text, "1.1")
        self.assertAlmostEqual(conf, 0.92, places=6)  # the weakest emitted character
        self.assertGreater(conf, 0.5)  # the old implementation returned ~0 here

    def test_repeats_collapse_without_blank(self):
        rows = [(class_of("2"), 0.9), (class_of("2"), 0.8), (0, 0.99)]
        text, conf = _decode_ctc(logits(rows), CHARSET)
        self.assertEqual(text, "2")
        self.assertAlmostEqual(conf, 0.9, places=6)

    def test_blank_only_gives_empty_text_and_zero(self):
        rows = [(0, 0.99)] * 5
        text, conf = _decode_ctc(logits(rows), CHARSET)
        self.assertEqual(text, "")
        self.assertEqual(conf, 0.0)


if __name__ == "__main__":
    unittest.main()
