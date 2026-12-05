"""T-111: an icon in front of an interval line is read away only when that gives a clean interval.

Chernihiv prints a lightning icon before every outage interval; inside the same line crop the
reader took it for a digit (06:00 -> "0:00", 16:30 -> "10:30"). read_lines now reads such a crop a
second time without the leading blob and keeps that reading only when it is a clean HH:MM-HH:MM.
Run from ml/:  .venv/Scripts/python.exe -m unittest tests.test_line_icon
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ML = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ML))

from schedparse.text import TextLine, is_clean_interval, read_lines, trim_leading_icon  # noqa: E402

H = 30  # crop height in px


def strip(blobs: list[tuple[int, int]], w: int = 200) -> np.ndarray:
    """White crop with dark full-height blobs at the given (x0, x1) column ranges."""
    img = np.full((H, w, 3), 255, np.uint8)
    for x0, x1 in blobs:
        img[6:24, x0:x1] = 20
    return img


CHARS = [(40 + 11 * i, 49 + 11 * i) for i in range(10)]  # characters 2 px apart
ICON = [(8, 22)]                                           # icon, then an 18 px gap


class TrimLeadingIcon(unittest.TestCase):
    def test_icon_with_a_clear_gap_is_cut_off(self) -> None:
        crop = strip(ICON + CHARS)
        out = trim_leading_icon(crop)
        self.assertIsNotNone(out)
        assert out is not None
        self.assertLess(out.shape[1], crop.shape[1])
        self.assertTrue((out[:, :2] == 255).all())          # the cut lands in the gap, not on a character
        self.assertEqual(out.shape[1], crop.shape[1] - (40 - int(0.15 * H)))

    def test_text_without_an_icon_is_left_alone(self) -> None:
        self.assertIsNone(trim_leading_icon(strip(CHARS)))

    def test_light_text_on_dark_background(self) -> None:
        self.assertIsNotNone(trim_leading_icon(255 - strip(ICON + CHARS)))

    def test_wide_first_blob_is_not_an_icon(self) -> None:
        self.assertIsNone(trim_leading_icon(strip([(5, 45)] + [(x0 + 20, x1 + 20) for x0, x1 in CHARS])))


class CleanInterval(unittest.TestCase):
    def test_shapes(self) -> None:
        for text in ("06:00-13:00", "20:00-00:00", "23:30-24:00"):
            self.assertTrue(is_clean_interval(text), text)
        for text in ("0:00-13:00", "06:00-0:30", "13:00-06:00", "06:15-13:00", "1.1", "06:00-13:00-20:00", ""):
            self.assertFalse(is_clean_interval(text), text)


class ReadLines(unittest.TestCase):
    def page(self) -> np.ndarray:
        img = np.full((100, 300, 3), 255, np.uint8)
        for x0, x1 in ICON + CHARS:
            img[40:58, 20 + x0:20 + x1] = 20
        return img

    def line(self) -> TextLine:
        return TextLine(x=28, y=40, w=140, h=18)  # icon at 28, characters 60..168

    def test_trimmed_reading_wins_when_it_is_a_clean_interval(self) -> None:
        def reader(crops):
            return [("0:00-13:00", 0.9) if c.shape[1] > 130 else ("06:00-13:00", 0.7) for c in crops]

        (t,) = read_lines(self.page(), [self.line()], reader)
        self.assertEqual((t.text, t.conf), ("06:00-13:00", 0.7))

    def test_original_reading_stays_when_the_trimmed_one_is_not_clean(self) -> None:
        def reader(crops):
            return [("06:00-13:00", 0.9) if c.shape[1] > 130 else ("6:00-13:00", 0.95) for c in crops]

        (t,) = read_lines(self.page(), [self.line()], reader)
        self.assertEqual((t.text, t.conf), ("06:00-13:00", 0.9))

    def test_lines_without_an_icon_are_read_once(self) -> None:
        calls: list[int] = []

        def reader(crops):
            calls.append(len(crops))
            return [("1.1", 1.0)] * len(crops)

        img = np.full((100, 300, 3), 255, np.uint8)
        for x0, x1 in CHARS:
            img[40:58, 20 + x0:20 + x1] = 20
        read_lines(img, [TextLine(x=60, y=40, w=108, h=18)], reader)
        self.assertEqual(calls, [1])


if __name__ == "__main__":
    unittest.main()
