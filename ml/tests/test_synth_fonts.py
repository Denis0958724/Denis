"""T-081: every text line of the digit synthetic data is drawn with a font that has all its glyphs.

Before the fix, ShareTechMono and VT323 (no Cyrillic) drew words such as 'Відключення', 'Черга', 'ГПВ' as
.notdef boxes that look like '0' and are not in the label (about 5 % of lines). Run from ml/:
    .venv/Scripts/python.exe -m unittest tests.test_synth_fonts
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ML = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ML))

from synth import display as D  # noqa: E402
from synth import fonts as fontlib  # noqa: E402

try:
    from fontTools.ttLib import TTFont
except ImportError:  # fontTools comes with matplotlib in ml/.venv; without it the coverage tests are skipped
    TTFont = None

HAVE_FONTS = bool(fontlib.list_fonts("regular")) and bool(fontlib.list_fonts("lcd"))


def cmap(path: Path) -> set[int]:
    return set(TTFont(str(path)).getBestCmap())


@unittest.skipUnless(HAVE_FONTS and TTFont is not None, "fonts in data/fonts or fontTools missing")
class FontCoverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.maps = {p: cmap(p) for p in fontlib.list_fonts("regular") + fontlib.list_fonts("lcd")}

    def missing(self, text: str, path: Path) -> str:
        return "".join(c for c in text if not c.isspace() and ord(c) not in self.maps[path])

    def test_regular_fonts_cover_all_words(self):
        words = " ".join(D.WORDS) + " Відключення з по до від ГПВ на Графік станом Черга Підчерга Група год. хв."
        for p in fontlib.list_fonts("regular"):
            self.assertEqual(self.missing(words, p), "", p.name)

    def test_lcd_fonts_only_for_ascii(self):
        lcd = set(fontlib.list_fonts("lcd"))
        self.assertTrue(lcd & set(D.line_fonts("12:00 - 15:00")))
        self.assertFalse(lcd & set(D.line_fonts("Черга 2.1")))
        self.assertFalse(lcd & set(D.line_fonts("з 01:00 до 02:00")))

    def test_sampled_lines_have_every_glyph(self):
        rng = np.random.default_rng(81)
        bad = []
        for _ in range(3000):
            s, _ = D._line_text(rng)
            for p in D.line_fonts(s):
                m = self.missing(s, p)
                if m:
                    bad.append((s, p.name, m))
        self.assertEqual(bad[:5], [])


@unittest.skipUnless(HAVE_FONTS, "fonts in data/fonts missing")
class LineSampleReproducible(unittest.TestCase):
    def test_same_seed_same_lines(self):
        r1, r2 = np.random.default_rng([81, 1]), np.random.default_rng([81, 1])
        for _ in range(40):
            (x1, l1), (x2, l2) = D.line_sample(r1), D.line_sample(r2)
            self.assertEqual(l1, l2)
            self.assertTrue(np.array_equal(x1, x2))


if __name__ == "__main__":
    unittest.main()
