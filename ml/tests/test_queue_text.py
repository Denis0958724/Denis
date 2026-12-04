"""T-080: queue-label crops carry the queue name as the label, never the printed prefix.

The prefixes ("Очер. ", "Queue ", "Черга ") are distractors drawn in the image. When the label
was built from the prefixed string, every "Очер." cell got a leading separator (".4.2"), which
taught the model to emit a dot the text parser rejects, and which is not what a queue name is.
Run from ml/:
    .venv/Scripts/python.exe -m unittest tests.test_queue_text
"""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

import numpy as np

ML = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ML))

from synth import fonts as fontlib  # noqa: E402
from synth.queue_text import CHARSET, queue_text_sample  # noqa: E402

QUEUE_RE = re.compile(r"^(\d{1,2})[.\-/](\d)$|^\d$")  # same shape as schedparse.text.queue_of

# The queue cells are drawn with the same font pool as the display lines; without data/fonts
# (not in git) the generator raises instead of skipping, so the whole run errored (j2f6, T-090).
HAVE_FONTS = bool(fontlib.list_fonts("regular"))


@unittest.skipUnless(HAVE_FONTS, "fonts in data/fonts missing: python -m synth.fonts")
class QueueTextLabels(unittest.TestCase):
    def test_labels_are_queue_names(self):
        rng = np.random.default_rng(80)
        for _ in range(400):
            _, label = queue_text_sample(rng)
            self.assertTrue(label, "empty label")
            self.assertEqual(label[0] in ".-:/", False, f"label starts with a separator: {label!r}")
            self.assertTrue(all(c in CHARSET for c in label), f"bad character in {label!r}")
            self.assertRegex(label, QUEUE_RE, f"label is not a queue name: {label!r}")

    def test_same_seed_same_sample(self):
        r1, r2 = np.random.default_rng([80, 2]), np.random.default_rng([80, 2])
        for _ in range(10):
            (x1, l1), (x2, l2) = queue_text_sample(r1), queue_text_sample(r2)
            self.assertEqual(l1, l2)
            self.assertTrue(np.array_equal(x1, x2))


if __name__ == "__main__":
    unittest.main()
