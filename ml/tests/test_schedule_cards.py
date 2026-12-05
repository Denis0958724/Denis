"""T-087: card-grid layouts (LOE Lviv) - geometry and slot building without the real model.

The card reader is positional: a card with an interval is an outage, a card without any readable
time is all-on. These tests draw the grid themselves, hand the reader a fake OCR for the labels
and replace the line reader with a stub, so they run without onnxruntime and model files.
Run from ml/:
    .venv/Scripts/python.exe -m unittest tests.test_schedule_cards
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ML = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ML))

from schedparse import cards  # noqa: E402
from schedparse.cards import time_pairs  # noqa: E402
from schedparse.text import TextLine  # noqa: E402


def draw_grid(rows: int = 2, cols: int = 2) -> np.ndarray:
    """White page with orange label boxes, one per card, like the operator's grid."""
    w, h = 120 * cols, 160 * rows
    img = np.full((h, w, 3), 255, np.uint8)
    for r in range(rows):
        for c in range(cols):
            x, y = c * 120 + 20, r * 160 + 30
            img[y:y + 40, x:x + 60] = (247, 164, 22)  # RGB orange
            img[y + 70:y + 90, x:x + 80] = 200  # body text stand-in
    return img


class TimePairs(unittest.TestCase):
    def test_colon_dropped_between_two_times(self):
        # the reader loses the colon on small bold text: both times must survive
        self.assertEqual(time_pairs("15:0018:00"), [900, 1080])
        self.assertEqual(time_pairs("00:0002:30"), [0, 150])
        self.assertEqual(time_pairs("070013:00"), [420, 780])

    def test_words_are_ignored(self):
        self.assertEqual(time_pairs("з 20:00 по 22:00"), [1200, 1320])

    def test_impossible_time_rejected(self):
        self.assertEqual(time_pairs("99:9999:99"), [])


class LabelGeometry(unittest.TestCase):
    def test_boxes_found_row_major(self):
        boxes = cards.label_boxes(draw_grid(2, 3))
        self.assertEqual(len(boxes), 6)
        self.assertEqual([b[1] for b in boxes], [30, 30, 30, 190, 190, 190])

    def test_white_page_has_no_boxes(self):
        self.assertEqual(cards.label_boxes(np.full((200, 200, 3), 255, np.uint8)), [])


class SlotBuilding(unittest.TestCase):
    def test_intervals_become_off_slots(self):
        slots = cards._slots_from_times([600, 720])  # 10:00-12:00
        self.assertEqual(slots[20:24], ["off"] * 4)
        self.assertEqual(slots[:20], ["on"] * 20)
        self.assertEqual(len(slots), 48)

    def test_late_interval_to_midnight_stays_inside_the_day(self):
        slots = cards._slots_from_times([1200, 0])  # 20:00-00:00
        self.assertEqual(slots[40:], ["off"] * 8)
        self.assertEqual(slots[:40], ["on"] * 40)


class ReadCardGrid(unittest.TestCase):
    def setUp(self):
        self.labels = ["1.1", "1.2", "2.1", "2.2"]
        self.body_texts = ["10:0012:00", "", "", "18:0022:00"]
        self.label_calls = 0
        self.body_calls = 0

        def fake_reader(crops):
            out = []
            for crop in crops:
                if crop.shape[1] / crop.shape[0] < 2.5:  # label box, not a text line
                    out.append((self.labels[self.label_calls % len(self.labels)], 0.9))
                    self.label_calls += 1
                else:
                    out.append(("", 0.0))
            return out

        def fake_read_lines(body, lines, reader):
            text = self.body_texts[self.body_calls % len(self.body_texts)]
            self.body_calls += 1
            return [TextLine(x=0, y=0, w=10, h=10, text=text, conf=0.8)] if text else []

        self.fake_reader = fake_reader
        self.patches = [
            mock.patch.object(cards, "read_lines", fake_read_lines),
            mock.patch.object(cards, "detect_lines", lambda img: []),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def test_queues_and_all_on_cards(self):
        res = cards.read_card_grid(draw_grid(2, 2), self.fake_reader)
        self.assertIsNotNone(res)
        self.assertEqual(res.layout, "card_grid")
        self.assertEqual(sorted(res.queues), ["1.1", "1.2", "2.1", "2.2"])
        self.assertEqual(res.queues["1.1"][20:24], ["off"] * 4)
        self.assertEqual(set(res.queues["1.2"]), {"on"})  # no interval: light all day
        self.assertEqual(set(res.queues["2.2"][36:44]), {"off"})
        self.assertAlmostEqual(res.confidence["1.1"][0], 0.8)

    def test_all_on_card_keeps_label_confidence(self):
        res = cards.read_card_grid(draw_grid(2, 2), self.fake_reader)
        self.assertAlmostEqual(res.confidence["1.2"][0], 0.9)

    def test_date_without_a_year_says_so(self):
        """T-115 (h7w2): "05.12" alone kept date_from_text but not date_year_missing, so the app
        showed "date from the photo: 05.12" next to "no date on the photo"."""
        with mock.patch.object(cards, "_date_from_top", lambda img, reader, y: (None, "date_from_text=05.12")):
            res = cards.read_card_grid(draw_grid(2, 2), self.fake_reader)
        self.assertIsNone(res.date)
        self.assertIn("date_from_text=05.12", res.notes)
        self.assertIn("date_year_missing", res.notes)

    def test_a_yearless_date_does_not_hide_a_later_full_date(self):
        lines = [
            TextLine(x=0, y=0, w=60, h=10, text="05.12", conf=0.9),
            TextLine(x=0, y=20, w=80, h=10, text="04.11.2026", conf=0.9),
        ]
        with mock.patch.object(cards, "read_lines", return_value=lines):
            date, note = cards._date_from_top(
                np.zeros((100, 100, 3), np.uint8), lambda crops: [], 80
            )
        self.assertEqual(date, "2026-11-04")
        self.assertEqual(note, "date_from_text=04.11.2026")

    def test_no_cards_no_result(self):
        self.assertIsNone(cards.read_card_grid(np.full((200, 200, 3), 255, np.uint8), self.fake_reader))

    def test_unread_labels_are_not_invented(self):
        def blank_reader(crops):
            return [("", 0.0) for _ in crops]

        self.assertIsNone(cards.read_card_grid(draw_grid(2, 2), blank_reader))


if __name__ == "__main__":
    unittest.main()
