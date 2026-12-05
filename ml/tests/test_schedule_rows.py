"""T-099: complete_rows brings a lost or padded queue-row run to the 12 sub-queue rows, and nothing else.

Run from ml/:  .venv/Scripts/python.exe -m unittest tests.test_schedule_rows
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ML = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ML))

from schedparse.grid import Grid, complete_rows  # noqa: E402

XS = [200.0 + 40 * i for i in range(25)]  # 24 hourly columns
LABEL_X0 = 100.0


def page(label_rows: list[tuple[float, float]], h: int = 900, w: int = 1300) -> np.ndarray:
    """White page; a dark 'label' blob in the label strip of every given row."""
    img = np.full((h, w, 3), 255, np.uint8)
    for y0, y1 in label_rows:
        ym = int((y0 + y1) / 2)
        img[ym - 6:ym + 6, 130:170] = 30
    return img


def grid(ys: list[float], line_ys: list[float]) -> Grid:
    return Grid(xs=XS, ys=ys, label_x0=LABEL_X0, polarity="any", line_ys=line_ys)


class CompleteRows(unittest.TestCase):
    def test_lost_top_rows_are_added_from_real_rules(self) -> None:
        ys = [300.0 + 50 * i for i in range(9)]                 # 8 rows found
        extra = [254.0, 205.0, 156.0, 96.0]                     # 4 rules above, uneven (last gap 60 = 1.2 step)
        g, note = complete_rows(page([]), grid(ys, sorted(extra + ys + [20.0])))
        self.assertEqual(note, "rows_completed=8->12")
        self.assertEqual(g.n_rows, 12)
        self.assertEqual(g.ys[0], 96.0)
        self.assertEqual(g.ys[-1], ys[-1])

    def test_twelve_rows_are_untouched(self) -> None:
        ys = [100.0 + 50 * i for i in range(13)]
        g0 = grid(ys, ys + [40.0, 760.0])
        g, note = complete_rows(page([]), g0)
        self.assertIsNone(note)
        self.assertIs(g, g0)

    def test_empty_band_above_the_rows_is_dropped(self) -> None:
        ys = [100.0 + 50 * i for i in range(14)]                # 13 rows, the first is an empty band
        rows = list(zip(ys[1:-1], ys[2:], strict=True))         # labels only in rows 2..13
        g, note = complete_rows(page(rows), grid(ys, ys))
        self.assertEqual(note, "rows_completed=13->12")
        self.assertEqual(g.ys, ys[1:])

    def test_thirteen_labelled_rows_are_not_guessed(self) -> None:
        ys = [100.0 + 50 * i for i in range(14)]
        rows = list(zip(ys[:-1], ys[1:], strict=True))          # every row has a label: nothing to drop
        g0 = grid(ys, ys)
        g, note = complete_rows(page(rows), g0)
        self.assertIsNone(note)
        self.assertIs(g, g0)

    def test_no_rules_beyond_the_run_leaves_it_alone(self) -> None:
        ys = [300.0 + 50 * i for i in range(9)]
        g0 = grid(ys, ys + [100.0])                             # the only other rule is too far away
        g, note = complete_rows(page([]), g0)
        self.assertIsNone(note)
        self.assertIs(g, g0)


if __name__ == "__main__":
    unittest.main()
