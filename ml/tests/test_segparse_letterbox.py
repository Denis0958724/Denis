"""The server-side letterbox must equal the one that built the TableUNet training data (T-034b).

ml/schedparse/segparse.py carries its own copy of letterbox_pair so the server image needs only
ml/schedparse. A drifted copy either crashes (2-channel boundary masks written into 3 channels,
694f807) or feeds the network borders it never saw in training (edge replicate instead of the
median colour). Both copies are compared byte for byte here, and SegParser.predict is run end to
end with a stand-in network so the path the server takes is exercised.
"""
from __future__ import annotations

import unittest

import numpy as np

from schedparse.segparse import SegParser
from schedparse.segparse import letterbox_pair as server_letterbox
from synth.make_shards import letterbox_pair as train_letterbox


class _ZeroNet:
    """Stands in for TableUNet: six zero logits per pixel (2 boundary maps, 4 cell states)."""

    def parameters(self):
        import torch

        yield torch.zeros(1)

    def __call__(self, x):
        import torch

        return torch.zeros((x.shape[0], 6, x.shape[2], x.shape[3]))


class LetterboxParity(unittest.TestCase):
    def test_same_as_training_letterbox(self) -> None:
        rng = np.random.default_rng(20261204)
        for h, w, out_h, out_w in [(451, 1200, 512, 768), (900, 600, 512, 768), (300, 400, 512, 768)]:
            img = rng.integers(0, 256, (h, w, 3), dtype=np.uint8)
            masks = (rng.random((h, w, 3)) > 0.97).astype(np.uint8)
            masks[..., 2] = rng.integers(0, 4, (h, w), dtype=np.uint8)
            a_im, a_m = server_letterbox(img, masks, out_h, out_w)
            b_im, b_m = train_letterbox(img, masks, out_h, out_w)
            self.assertEqual(a_im.shape, (out_h, out_w, 3))
            self.assertEqual(a_m.shape, (out_h, out_w, 3))
            np.testing.assert_array_equal(a_im, b_im)
            np.testing.assert_array_equal(a_m, b_m)

    def test_predict_runs_on_a_photo_shaped_input(self) -> None:
        try:
            import torch  # noqa: F401
        except ImportError:
            self.skipTest("torch is not installed")
        img = np.full((451, 1200, 3), 200, np.uint8)
        parser = SegParser(torch_model=_ZeroNet())
        v, _hz, states = parser.predict(img)
        self.assertEqual(v.shape, (512, 768))
        self.assertEqual(states.shape, (4, 512, 768))
        parser(img)  # the whole server step: predict, then parse_from_maps


if __name__ == "__main__":
    unittest.main()
