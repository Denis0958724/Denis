"""Deterministic tests for schedule-image parsing and its real-label evaluation."""
from __future__ import annotations

import unittest

from eval_schedule_parser import normalize_gt_cells
from schedparse.parse import compress, default_queue_names, to_schedule_days
from schedparse.text import TextLine, intervals_to_slots, parse_list_layout, queue_of, times_in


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
            TextLine(x=0, y=0, w=30, h=10, text="1.1"),
            TextLine(x=50, y=0, w=150, h=10, text="02:0018:30"),
        ]
        queues, notes = parse_list_layout(lines)
        self.assertEqual(queues, {"1.1": [(120, 1110)]})
        self.assertEqual(notes, [])


if __name__ == "__main__":
    unittest.main()
