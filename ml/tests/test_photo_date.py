"""T-115: the schedule date Model 3 reads from a photo.

Three rules: a row table looks for its date above the first queue row (the title that carries the
date is itself the first text row); a date whose day/month dot the reader dropped ("2511.2026", two-digit day only)
still counts when the year has four digits; the server drops a date whose year is more than one
year away from the request, because a wrong year is saved silently while an empty date is not.
Run from ml/:  .venv/Scripts/python.exe -m unittest tests.test_photo_date
"""
from __future__ import annotations

import datetime as dt
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ML = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ML))

from schedparse import rows  # noqa: E402
from schedparse.text import TextLine, date_parts, photo_date_plausible  # noqa: E402


def line(x: int, y: int, text: str, conf: float = 0.9) -> TextLine:
    return TextLine(x=x, y=y, w=60, h=20, text=text, conf=conf)


class DroppedDot(unittest.TestCase):
    def test_day_and_month_run_together_with_a_four_digit_year(self) -> None:
        self.assertEqual(date_parts("2511.2026"), (25, 11, 2026))
        self.assertEqual(date_parts("3011.2026"), (30, 11, 2026))
        self.assertEqual(date_parts("0711.2026"), (7, 11, 2026))

    def test_without_a_four_digit_year_it_is_not_a_date(self) -> None:
        self.assertIsNone(date_parts("2511.26"))
        self.assertIsNone(date_parts("2511"))

    def test_three_digits_before_the_year_are_a_lost_digit_not_a_date(self) -> None:
        """D3 test: "15.11.2026" read as "111.2026" was taken for 01.11 and saved silently."""
        self.assertIsNone(date_parts("111.2026"))
        self.assertIsNone(date_parts("711.2026"))  # right only by luck (07.11 lost its zero)

    def test_one_digit_day_before_a_four_digit_year_is_a_lost_digit(self) -> None:
        """T-130: Lviv "22.11.2026" read as "2.11.2026" was saved as 02.11 without a warning."""
        self.assertIsNone(date_parts("2.11.2026"))
        self.assertIsNone(date_parts("9.11.2026"))
        self.assertEqual(date_parts("09.11.2026"), (9, 11, 2026))
        self.assertEqual(date_parts("5.12"), (5, 12, None))  # no year: unchanged, the caller decides

    def test_a_two_digit_year_is_not_a_complete_date(self) -> None:
        """T-136: "3.12.25" must not be silently expanded and saved as 25 December 2025."""
        self.assertIsNone(date_parts("3.12.25"))
        self.assertIsNone(date_parts("05.12.26"))

    def test_impossible_parts_stay_rejected(self) -> None:
        self.assertIsNone(date_parts("0011.2026"))  # day 0
        self.assertIsNone(date_parts("2513.2026"))  # month 13

    def test_dotted_dates_and_queue_labels_are_unchanged(self) -> None:
        self.assertEqual(date_parts("25.11.2026"), (25, 11, 2026))
        self.assertEqual(date_parts("05.12"), (5, 12, None))
        self.assertIsNone(date_parts("1.1"))
        self.assertIsNone(date_parts("12.2"))


class PlausibleYear(unittest.TestCase):
    TODAY = dt.date(2026, 12, 5)

    def test_this_and_the_neighbouring_years_pass(self) -> None:
        for iso in ("2026-12-03", "2026-11-06", "2025-10-30", "2027-01-02"):
            self.assertTrue(photo_date_plausible(iso, self.TODAY), iso)

    def test_a_misread_year_is_dropped(self) -> None:
        for iso in ("2023-12-03", "2020-11-11", "2029-12-05"):
            self.assertFalse(photo_date_plausible(iso, self.TODAY), iso)

    def test_a_day_the_calendar_does_not_have_is_dropped(self) -> None:
        self.assertFalse(photo_date_plausible("2026-11-31", self.TODAY))
        self.assertFalse(photo_date_plausible("not a date", self.TODAY))


class RowTableDate(unittest.TestCase):
    @staticmethod
    def _table_under(title: TextLine | list[TextLine]):
        titles = [title] if isinstance(title, TextLine) else list(title)
        page = list(titles)
        for i in range(5):
            y = 120 + i * 40
            page += [line(30, y, f"{i + 1}.1"), line(200, y, "00:00 - 04:00")]

        def fake_read_lines(img, detected, reader):
            if img.shape[0] < 300:  # the strip above the table: only what fits in it is read
                return [t for t in titles if t.y + t.h <= img.shape[0]]
            return list(page)

        with mock.patch.object(rows, "read_lines", fake_read_lines), \
                mock.patch.object(rows, "detect_lines", lambda img: []):
            return rows.read_row_table(np.full((600, 1000, 3), 255, np.uint8), lambda crops: [])

    def test_date_in_the_title_above_the_table_is_found(self) -> None:
        """The title is read with the page; before T-115 it counted as the first row and hid itself."""
        res = self._table_under(line(100, 40, "ГПВ на 04.11.2026"))
        self.assertIsNotNone(res)
        assert res is not None
        self.assertEqual(res.date, "2026-11-04")
        self.assertIn("date_from_text=04.11.2026", res.notes)
        self.assertNotIn("date_year_missing", res.notes)

    def test_date_without_a_year_says_so(self) -> None:
        """h7w2: "05.12" alone kept date_from_text but not date_year_missing, so the app showed
        "date from the photo: 05.12" next to "no date on the photo"."""
        res = self._table_under(line(100, 40, "ГПВ на 05.12"))
        assert res is not None
        self.assertIsNone(res.date)
        self.assertIn("date_from_text=05.12", res.notes)
        self.assertIn("date_year_missing", res.notes)

    def test_a_two_digit_year_in_the_title_is_not_saved_as_a_date(self) -> None:
        res = self._table_under(line(100, 40, "ГПВ на 03.12.25"))
        assert res is not None
        self.assertIsNone(res.date)
        self.assertNotIn("date_from_text=03.12.25", res.notes)

    def test_a_yearless_date_does_not_hide_a_later_full_date_in_the_title(self) -> None:
        res = self._table_under(line(100, 40, "ГПВ 05.12 та 04.11.2026"))
        assert res is not None
        self.assertEqual(res.date, "2026-11-04")
        self.assertIn("date_from_text=04.11.2026", res.notes)
        self.assertNotIn("date_from_text=05.12", res.notes)
        self.assertNotIn("date_year_missing", res.notes)

    def test_a_yearless_date_does_not_hide_a_later_full_date_in_the_header(self) -> None:
        res = self._table_under([
            line(100, 20, "ГПВ 05.12"),
            line(100, 50, "на 04.11.2026"),
        ])
        assert res is not None
        self.assertEqual(res.date, "2026-11-04")
        self.assertIn("date_from_text=04.11.2026", res.notes)
        self.assertNotIn("date_from_text=05.12", res.notes)
        self.assertNotIn("date_year_missing", res.notes)

    def test_date_with_a_dropped_dot_inside_a_title(self) -> None:
        self.assertEqual(rows.DATE_IN_TEXT.search("ГПВ на 1211.2026").group(0), "1211.2026")
        self.assertEqual(rows.DATE_IN_TEXT.search("ГПВ на 04.11.2026").group(0), "04.11.2026")
        self.assertEqual(rows.DATE_IN_TEXT.search("на 04.11").group(0), "04.11")
        self.assertIsNone(rows.DATE_IN_TEXT.search("ГПВ на 111.2026"))


if __name__ == "__main__":
    unittest.main()
