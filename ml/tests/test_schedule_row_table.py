"""T-093: row-table layouts (Sumy) - grouping, gate and slot building without the real model.

A row table is a queue label in the left column and interval cells in the same row. These tests
replace line detection and OCR with stubs, so they run without onnxruntime and without images of
the operators. Run from ml/:
    .venv/Scripts/python.exe -m unittest tests.test_schedule_row_table

Restored as its own file after b9d7088 (T-099) replaced test_schedule_rows.py with the
Khmelnytskyi row tests (found on review by opencode-q7d2); the test bodies are unchanged.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ML = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ML))

from schedparse import rows  # noqa: E402
from schedparse.text import TextLine  # noqa: E402


def line(x: int, y: int, text: str, conf: float = 0.9, w: int = 60, h: int = 20) -> TextLine:
    return TextLine(x=x, y=y, w=w, h=h, text=text, conf=conf)


class GroupRows(unittest.TestCase):
    def test_lines_of_one_row_are_grouped(self):
        lines = [line(10, 10, "1.1"), line(200, 12, "00:00 - 04:00"), line(10, 60, "1.2"),
                 line(200, 62, "06:00 - 10:00")]
        got = rows.group_rows(lines)
        self.assertEqual(len(got), 2)
        self.assertEqual([ln.text for ln in got[0]], ["1.1", "00:00 - 04:00"])
        self.assertEqual([ln.text for ln in got[1]], ["1.2", "06:00 - 10:00"])

    def test_lines_are_sorted_left_to_right(self):
        lines = [line(300, 10, "12:00 - 16:00"), line(30, 12, "1.1"), line(160, 11, "06:00 - 10:00")]
        got = rows.group_rows(lines)
        self.assertEqual([ln.text for ln in got[0]], ["1.1", "06:00 - 10:00", "12:00 - 16:00"])

    def test_empty(self):
        self.assertEqual(rows.group_rows([]), [])


class ReadRowTable(unittest.TestCase):
    def _fake(self, lines, top_lines=None):
        def fake_read_lines(img, detected, reader):
            return list(top_lines or []) if img.shape[0] < 300 else list(lines)

        return mock.patch.object(rows, "read_lines", fake_read_lines), \
            mock.patch.object(rows, "detect_lines", lambda img: [])

    def _run(self, lines, top_lines=None, width=1000, height=600):
        p1, p2 = self._fake(lines, top_lines)
        with p1, p2:
            img = np.full((height, width, 3), 255, np.uint8)
            return rows.read_row_table(img, lambda crops: [])

    def test_table_is_parsed(self):
        lines = []
        for i in range(6):
            y = 120 + i * 40
            lines.append(line(30, y, f"{i + 1}.1", conf=0.95))
            lines.append(line(200, y, "00:00 - 04:00", conf=0.8))
            lines.append(line(400, y, "06:00 - 10:00", conf=0.7))
        res = self._run(lines)
        self.assertIsNotNone(res)
        self.assertEqual(res.layout, "row_table")
        self.assertEqual(len(res.queues), 6)
        slots = res.queues["1.1"]
        self.assertEqual(slots[:8], ["off"] * 8)  # 00:00-04:00
        self.assertEqual(slots[8:12], ["on"] * 4)  # 04:00-06:00
        self.assertEqual(slots[12:20], ["off"] * 8)  # 06:00-10:00
        self.assertAlmostEqual(res.confidence["1.1"][0], 0.7)  # weakest line of the row

    def test_scattered_labels_are_not_a_table(self):
        lines = []
        for i in range(6):
            y = 120 + i * 40
            lines.append(line(30 + i * 150, y, f"{i + 1}.1"))
            lines.append(line(200 + i * 150, y, "00:00 - 04:00"))
        self.assertIsNone(self._run(lines))

    def test_rows_without_times_are_skipped_not_all_on(self):
        lines = []
        for i in range(6):
            y = 120 + i * 40
            lines.append(line(30, y, f"{i + 1}.1"))
        self.assertIsNone(self._run(lines))

    def test_fewer_than_four_rows_is_not_a_table(self):
        lines = [line(30, 120 + i * 40, f"{i + 1}.1") for i in range(3)]
        for i in range(3):
            lines.append(line(200, 120 + i * 40, "00:00 - 04:00"))
        self.assertIsNone(self._run(lines))

    def test_date_from_the_top_strip(self):
        lines = []
        for i in range(5):
            y = 120 + i * 40
            lines.append(line(30, y, f"{i + 1}.1"))
            lines.append(line(200, y, "00:00 - 04:00"))
        res = self._run(lines, top_lines=[line(100, 20, "ГПВ на 04.11.2026", conf=0.9)])
        self.assertIsNotNone(res)
        self.assertEqual(res.date, "2026-11-04")


if __name__ == "__main__":
    unittest.main()
