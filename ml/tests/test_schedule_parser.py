"""Deterministic tests for schedule-image parsing and its real-label evaluation."""
from __future__ import annotations

import unittest
import unittest.mock
from itertools import pairwise

import numpy as np

from eval_schedule_parser import normalize_gt_cells
from schedparse.grid import _quantize_cols, find_grids
from schedparse.parse import (
    ParseResult,
    _day_layout,
    compress,
    default_queue_names,
    parse_text_image,
    to_contract,
    to_schedule_days,
)
from schedparse.text import (
    TextLine,
    date_parts,
    intervals_to_slots,
    iso_date,
    parse_list_layout,
    queue_of,
    times_in,
)


class GroundTruthTests(unittest.TestCase):
    def test_real_labels_normalize_to_48_half_hours(self) -> None:
        hourly = ["off"] + ["on"] * 23
        normalized = normalize_gt_cells({"slot_minutes": 60, "cells": {"1.1": hourly}})
        self.assertIsNotNone(normalized)
        self.assertEqual(len(normalized["1.1"]), 48)
        self.assertEqual(normalized["1.1"][:4], ["off", "off", "on", "on"])

        half_hours = ["maybe"] + ["on"] * 47
        normalized = normalize_gt_cells({"slot_minutes": 30, "cells": {"2.2": half_hours}})
        self.assertEqual(normalized["2.2"], half_hours)

    def test_invalid_real_labels_are_not_guessed(self) -> None:
        self.assertIsNone(normalize_gt_cells({"slot_minutes": 15, "cells": {"1.1": ["on"] * 96}}))
        self.assertIsNone(normalize_gt_cells({"slot_minutes": 60, "cells": {"1.1": ["on"] * 48}}))
        self.assertIsNone(normalize_gt_cells({"slot_minutes": 30, "cells": {}}))


class ScheduleContractTests(unittest.TestCase):
    def test_compress_and_schedule_day_are_deterministic(self) -> None:
        states = ["on"] * 4 + ["off"] * 2 + ["maybe"] + ["on"] * 41
        self.assertEqual(
            compress(states),
            [
                {"start": "00:00", "end": "02:00", "state": "on"},
                {"start": "02:00", "end": "03:00", "state": "off"},
                {"start": "03:00", "end": "03:30", "state": "maybe"},
                {"start": "03:30", "end": "24:00", "state": "on"},
            ],
        )
        result = type("Result", (), {"queues": {"1.1": states}})()
        kwargs = {
            "region": "volyn",
            "provider": "volyn-oblenergo",
            "date": "2026-12-03",
            "fetched_at": "2026-12-03T12:00:00+02:00",
            "source_url": "https://example.test/schedule.png",
        }
        first = to_schedule_days(result, **kwargs)
        second = to_schedule_days(result, **kwargs)
        self.assertEqual(first, second)
        self.assertEqual(first[0]["kind"], "photo")
        self.assertEqual(first[0]["queue"], "1.1")
        self.assertTrue(first[0]["version_hash"].startswith("sha256:"))

    def test_default_queue_names_cover_common_layouts(self) -> None:
        self.assertEqual(default_queue_names(6), ["1", "2", "3", "4", "5", "6"])
        self.assertEqual(default_queue_names(12)[0], "1.1")
        self.assertEqual(default_queue_names(12)[-1], "6.2")


class TextFallbackTests(unittest.TestCase):
    def test_times_queues_and_intervals(self) -> None:
        self.assertEqual(times_in("0230 18:45 2400 1260"), [150, 1125, 1440])
        self.assertEqual(queue_of("02.1"), "2.1")
        self.assertIsNone(queue_of("queue 2.1"))
        self.assertEqual(intervals_to_slots([(60, 150)])[:6], ["on", "on", "off", "off", "off", "on"])
        self.assertEqual(len(intervals_to_slots([], slot=60)), 24)

    def test_interval_is_assigned_to_queue_label_on_the_left(self) -> None:
        lines = [
            TextLine(x=0, y=0, w=30, h=10, text="1.1", conf=0.9),
            TextLine(x=50, y=0, w=150, h=10, text="02:0018:30", conf=0.8),
        ]
        queues, conf, notes = parse_list_layout(lines)
        self.assertEqual(queues, {"1.1": [(120, 1110)]})
        self.assertEqual(conf, {(120, 1110): 0.8})
        self.assertEqual(notes, [])

    def test_interval_is_assigned_to_the_card_label_above_it(self) -> None:
        # Card layout: "2.1" is a heading, the interval line sits under it, slightly off-centre.
        lines = [
            TextLine(x=100, y=0, w=30, h=10, text="2.1", conf=0.9),
            TextLine(x=140, y=20, w=150, h=10, text="09:0013:00", conf=0.75),
        ]
        queues, _conf, notes = parse_list_layout(lines)
        self.assertEqual(queues, {"2.1": [(540, 780)]})
        self.assertEqual(notes, [])

    def test_interval_without_a_label_is_reported_not_guessed(self) -> None:
        lines = [TextLine(x=50, y=0, w=150, h=10, text="09:0013:00", conf=0.8)]
        queues, conf, notes = parse_list_layout(lines)
        self.assertEqual(queues, {})
        self.assertEqual(conf, {})
        self.assertEqual(notes, ["orphan_interval 540-780"])

    def test_dates_are_read_only_when_unambiguous(self) -> None:
        self.assertEqual(date_parts("05.12"), (5, 12, None))
        self.assertIsNone(date_parts("5.12.2026"))  # T-130: a one-digit day here is a lost digit
        self.assertEqual(date_parts("05.12.2026"), (5, 12, 2026))
        self.assertEqual(date_parts("05.12.26"), (5, 12, 2026))  # two-digit year is this century
        self.assertIsNone(date_parts("1.1"))  # a queue label, not a date
        self.assertIsNone(date_parts("13.13"))  # month 13 does not exist
        self.assertIsNone(date_parts("0.12"))  # day 0 does not exist
        self.assertIsNone(date_parts("графік"))  # letters are not in the charset anyway
        # no year printed -> None, and no year is invented
        self.assertIsNone(iso_date(5, 12, None))
        self.assertEqual(iso_date(5, 12, 2026), "2026-12-05")
        self.assertEqual(iso_date(5, 12, None, 2026), "2026-12-05")  # caller supplies the year

    def test_parse_text_image_takes_date_and_honest_confidence(self) -> None:
        img = np.zeros((60, 400, 3), np.uint8)
        lines = [
            TextLine(x=0, y=0, w=60, h=10, text="05.12", conf=0.95),
            TextLine(x=0, y=20, w=30, h=10, text="1.1", conf=0.9),
            TextLine(x=40, y=20, w=150, h=10, text="15:0018:00", conf=0.6),
            TextLine(x=40, y=40, w=150, h=10, text="18:0021:00", conf=0.99),
        ]

        def reader(crops):
            return [(t.text, t.conf) for t in lines]

        with unittest.mock.patch("schedparse.text.detect_lines", return_value=lines):
            res = parse_text_image(img, reader)
        self.assertEqual(res.layout, "text_list")
        # "05.12" has no year: the date stays unresolved, the raw read is kept in notes,
        # no year is invented
        self.assertIsNone(res.date)
        self.assertIn("date_from_text=05.12", res.notes)
        self.assertIn("date_year_missing", res.notes)
        self.assertEqual(res.queues["1.1"], intervals_to_slots([(900, 1080), (1080, 1260)]))
        # the confidence of each slot is the confidence of the line it was read from
        self.assertEqual(res.confidence["1.1"][30], 0.6)   # 15:00-15:30 came from the 0.6 line
        self.assertEqual(res.confidence["1.1"][36], 0.99)  # 18:00-18:30 came from the 0.99 line
        # a slot outside the intervals is "on" because the read lines said so, so it carries the
        # weakest line of the queue instead of 0.0 (that zero made cell_confidence_min always 0)
        self.assertEqual(res.confidence["1.1"][0], 0.6)
        self.assertGreater(res.cell_confidence_min, 0.0)
        self.assertTrue(all(0.0 <= v <= 1.0 for v in res.confidence["1.1"]))

    def test_parse_text_image_prefers_a_full_date_over_an_earlier_yearless_one(self) -> None:
        img = np.zeros((60, 400, 3), np.uint8)
        lines = [
            TextLine(x=0, y=0, w=60, h=10, text="05.12", conf=0.95),
            TextLine(x=0, y=20, w=80, h=10, text="04.11.2026", conf=0.95),
        ]

        def reader(crops):
            return [(t.text, t.conf) for t in lines]

        with unittest.mock.patch("schedparse.text.detect_lines", return_value=lines):
            res = parse_text_image(img, reader)
        self.assertEqual(res.date, "2026-11-04")
        self.assertIn("date_from_text=04.11.2026", res.notes)
        self.assertNotIn("date_from_text=05.12", res.notes)
        self.assertNotIn("date_year_missing", res.notes)

    def test_parse_text_image_keeps_only_the_first_full_date(self) -> None:
        img = np.zeros((60, 400, 3), np.uint8)
        lines = [
            TextLine(x=0, y=0, w=80, h=10, text="04.11.2026", conf=0.95),
            TextLine(x=0, y=20, w=60, h=10, text="05.12", conf=0.95),
        ]

        def reader(crops):
            return [(t.text, t.conf) for t in lines]

        with unittest.mock.patch("schedparse.text.detect_lines", return_value=lines):
            res = parse_text_image(img, reader)
        self.assertEqual(res.date, "2026-11-04")
        self.assertIn("date_from_text=04.11.2026", res.notes)
        self.assertNotIn("date_from_text=05.12", res.notes)
        self.assertNotIn("date_year_missing", res.notes)

    def test_parse_text_image_without_lines_is_honest(self) -> None:
        img = np.zeros((60, 400, 3), np.uint8)
        with unittest.mock.patch("schedparse.text.detect_lines", return_value=[]):
            res = parse_text_image(img, lambda crops: [])
        self.assertEqual(res.queues, {})
        self.assertIn("no_text_lines", res.notes)


class ColumnSnapTests(unittest.TestCase):
    def test_run_with_one_extra_boundary_is_rebuilt_at_the_target(self) -> None:
        cols = [float(i) for i in range(26)]  # 25 detected columns for a 24-column day
        snapped = _quantize_cols(cols, 24)
        self.assertEqual(len(snapped), 25)
        self.assertAlmostEqual(snapped[0], 0.0)
        self.assertAlmostEqual(snapped[-1], 25.0)
        steps = {round(b - a, 6) for a, b in pairwise(snapped)}
        self.assertEqual(steps, {round(25.0 / 24, 6)})

    def test_exact_run_is_returned_unchanged(self) -> None:
        cols = [float(i) * 2 for i in range(49)]
        self.assertEqual(_quantize_cols(cols, 48), cols)

    def test_one_missing_boundary_is_rebuilt_too(self) -> None:
        cols = [float(i) for i in range(23)] + [24.5]  # 23 columns with a stretched last gap
        snapped = _quantize_cols(cols, 24)
        steps = {round(b - a, 6) for a, b in pairwise(snapped)}
        self.assertEqual(steps, {round(24.5 / 24, 6)})


class LightLineGridTests(unittest.TestCase):
    """khmelnytskyi tables: white rules between coloured cells (light-line grids)."""

    def _synthetic_light_grid(self) -> np.ndarray:
        img = np.full((900, 1600, 3), 255, np.uint8)
        x0, y0, cols, rows, cw, rh, gap = 120, 200, 24, 6, 55, 70, 2
        for r in range(rows):
            for c in range(cols):
                v = 110 if (c + r) % 3 == 0 else 205
                x = x0 + c * (cw + gap)
                y = y0 + r * (rh + gap)
                img[y:y + rh, x:x + cw] = (v, v, v)
        return img

    def test_light_line_table_is_found_as_24_columns(self) -> None:
        grids = find_grids(self._synthetic_light_grid())
        col_counts = sorted(g.n_cols for g in grids)
        self.assertIn(24, col_counts)
        self.assertNotIn(25, col_counts)  # a stray extra rule must not kill the grid

    def test_day_layout_accepts_the_snapped_grid(self) -> None:
        grids = find_grids(self._synthetic_light_grid())
        g = max(grids, key=lambda x: x.score)
        parts, layout = _day_layout([g])
        self.assertTrue(parts)
        self.assertIn(layout, ("single_hourly", "single_30min"))

    def test_contract_shape_matches_contracts_section_5(self) -> None:
        """CONTRACTS 5: schedule_image_parser answers {days (kind photo), cell_confidence_min, notes}."""
        res = ParseResult()
        res.queues["1.1"] = ["on"] * 48
        res.confidence["1.1"] = [0.9] * 48
        res.notes.append("clusters=2")
        out = to_contract(res, "volyn", "volyn-oblenergo", "2026-12-05",
                          "2026-12-05T13:00:00+02:00", "https://example.test/t.png")
        self.assertEqual(set(out), {"days", "region", "provider", "date", "cell_confidence_min", "notes"})
        self.assertEqual(out["cell_confidence_min"], 0.9)
        self.assertEqual(out["region"], "volyn")
        self.assertEqual(out["notes"], ["clusters=2"])
        self.assertEqual(len(out["days"]), 1)
        day = out["days"][0]
        self.assertEqual(day["kind"], "photo")
        self.assertEqual(day["date"], "2026-12-05")
        self.assertEqual(day["queue"], "1.1")
        self.assertEqual(day["region"], "volyn")
        self.assertEqual(day["slots"], [{"start": "00:00", "end": "24:00", "state": "on"}])

        # no region/provider known (a bare photo): they stay None, nothing is invented
        out2 = to_contract(res)
        self.assertIsNone(out2["region"])
        self.assertIsNone(out2["provider"])
        self.assertNotIn("region", out2["days"][0])
        self.assertNotIn("provider", out2["days"][0])

if __name__ == "__main__":
    unittest.main()
