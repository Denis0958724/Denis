"""Row-table layouts (Sumy): the queue label sits in the left column, intervals in cells of its row.

The classic grid detector needs the cell borders; on Sumy's dark blue page with pale interval cards
it finds no grid, and the text fallback then guesses which interval belongs to which queue. Here
the row itself is the unit: lines whose vertical centres line up form one queue row, the leftmost
readable queue label is the queue, and every time pair in that row is one of its intervals.

The detector is deliberately conservative. It claims a picture only when at least four rows carry
both a label and at least one interval, and all labels sit in one narrow left column. A grid table
carries colours instead of interval text, so such rows are skipped and a grid page is never turned
into all-on.
"""
from __future__ import annotations

import re

import numpy as np

from schedparse.cards import _slots_from_times, time_pairs
from schedparse.parse import SLOTS, ParseResult
from schedparse.text import TextLine, date_parts, detect_lines, iso_date, queue_of, read_lines

# A date may sit inside a title ("ГПВ на 04.11.2026"), unlike the plain date line of the text
# fallback: the month must have two digits, so a queue label ("1.1") can never match. With a
# four-digit year the dot between a two-digit day and the month may be missing: the reader drops
# it (T-115); three digits there mean a lost digit of the day, not a date.
DATE_IN_TEXT = re.compile(r"(?<!\d)(?:\d{4}\.\d{4}|\d{1,2}\.\d{2}(?:\.\d{2,4})?)")

LABEL_COLUMN_SPREAD = 0.12  # labels share one left column, as a fraction of the image width
MIN_ROWS = 4


def group_rows(lines: list[TextLine], tol_ratio: float = 0.6) -> list[list[TextLine]]:
    """Lines grouped into rows by vertical centre; rows top to bottom, lines left to right."""
    if not lines:
        return []
    heights = sorted(ln.h for ln in lines)
    tol = max(6.0, heights[len(heights) // 2] * tol_ratio)
    rows: list[list[TextLine]] = []
    for ln in sorted(lines, key=lambda line: line.y + line.h / 2):
        cy = ln.y + ln.h / 2
        if rows:
            top = rows[-1][0]
            if abs((top.y + top.h / 2) - cy) <= tol:
                rows[-1].append(ln)
                continue
        rows.append([ln])
    for row in rows:
        row.sort(key=lambda line: line.x)
    return rows


def _date_from_top(img_rgb: np.ndarray, text_reader, first_row_y: float) -> tuple[str | None, str | None]:
    if first_row_y < 30:
        return None, None
    top = img_rgb[: max(30, int(first_row_y) - 5)]
    fallback: tuple[str | None, str | None] | None = None
    for line in read_lines(top, detect_lines(top), text_reader):
        if line.conf < 0.5:
            continue
        for match in DATE_IN_TEXT.finditer(line.text or ""):
            parts = date_parts(match.group(0))
            if parts is None:
                continue
            day, month, year = parts
            note = f"date_from_text={match.group(0)}"
            if year is not None:
                # A complete date is more specific than a date without a year. Keep looking
                # after a yearless candidate so a full date later in the title is not hidden.
                return iso_date(day, month, year), note
            if fallback is None:
                fallback = (None, note)
    return fallback if fallback is not None else (None, None)


def read_row_table(img_rgb: np.ndarray, text_reader) -> ParseResult | None:
    """Parse a row table, or None when the picture is not one."""
    if text_reader is None:
        return None
    lines = read_lines(img_rgb, detect_lines(img_rgb), text_reader)
    if not lines:
        return None
    rows = group_rows(lines)
    queues: dict[str, list[str]] = {}
    confs: dict[str, float] = {}
    label_xs: list[float] = []
    label_ys: list[float] = []
    for row in rows:
        label, label_line = None, None
        for line in row:
            q = queue_of((line.text or "").strip())
            if q is not None:
                label, label_line = q, line
                break
        if label is None:
            continue
        times: list[int] = []
        line_confs: list[float] = []
        for line in row:
            got = time_pairs(line.text or "")
            if got:
                times.extend(got)
                line_confs.append(line.conf)
        if len(times) < 2:
            continue  # a grid row has colours, not interval text: never claim it all-on
        queues[label] = _slots_from_times(times)
        confs[label] = min([label_line.conf, *line_confs])
        label_xs.append(label_line.x)
        label_ys.append(label_line.y)
    if len(queues) < MIN_ROWS or len(label_xs) < MIN_ROWS:
        return None
    width = img_rgb.shape[1]
    if (max(label_xs) - min(label_xs)) > LABEL_COLUMN_SPREAD * width:
        return None  # card layouts scatter the labels across the page
    res = ParseResult()
    res.layout = "row_table"
    res.queues = queues
    res.confidence = {q: [round(confs[q], 3)] * SLOTS for q in queues}
    # The date sits above the first QUEUE row. The first text row is the title that carries the
    # date itself ("ГПВ на 04.11.2026"), so cutting above it never found one (T-115).
    date, note = _date_from_top(img_rgb, text_reader, min(label_ys))
    res.date = date
    if note:
        res.notes.append(note)
        if date is None:  # read without a year: say so, as the text path does (T-115)
            res.notes.append("date_year_missing")
    res.notes.append(f"rows={len(queues)}")
    return res
