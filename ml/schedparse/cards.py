"""Card-grid schedule layouts (LOE Lviv and alike): rounded cards, one queue per card.

The operator publishes a grid of cards: a colored box with the queue number, then either
"Електроенергії немає" plus an interval, or "Електроенергія є" for a queue without outages.
The digit reader cannot read Cyrillic, so the rule is positional, not lexical: an interval read
inside the card means an outage, no readable time at all means the queue has light all day.
That is honest only because the card exists: an absent queue is never invented, only a card that
is visibly there and has no interval becomes all-on.

Confidence: a slot inherits the OCR confidence of the interval line it was read from, capped by
the confidence of the card label. An all-on card carries the label confidence.

Used from `parse_image` only when the classic grid was not found.
"""
from __future__ import annotations

import re

import cv2
import numpy as np

from schedparse.parse import SLOTS, ParseResult
from schedparse.text import date_parts, detect_lines, iso_date, queue_of, read_lines

# The reader drops characters on small bold text: a missing colon ("15:0018:00" instead of
# "15:00 - 18:00") and a missing leading zero ("0:00" instead of "00:00"). Both must still be
# two times, so a time with a colon is read first (one or two digit hours), then bare HHMM groups
# are read from what is left.
TIME_COLON = re.compile(r"(\d{1,2}):(\d{2})")
TIME_BARE = re.compile(r"(?<!\d)(\d{2})(\d{2})(?!\d)")
LABEL_AREA = 1200  # px^2, ignores dots and the operator logo
LABEL_ASPECT = 3.2  # a queue label box is tall-ish, the logo is wide


def time_pairs(text: str) -> list[int]:
    """All times in a line as minutes from midnight, in reading order."""
    found: list[tuple[int, int]] = []
    for m in TIME_COLON.finditer(text):
        h, mi = int(m.group(1)), int(m.group(2))
        if h <= 24 and mi <= 59:
            found.append((m.start(), h * 60 + mi))
    rest = TIME_COLON.sub(lambda m: " " * len(m.group(0)), text)
    for m in TIME_BARE.finditer(rest):
        h, mi = int(m.group(1)), int(m.group(2))
        if h <= 24 and mi <= 59:
            found.append((m.start(), h * 60 + mi))
    return [v for _, v in sorted(found)]


def label_boxes(img_rgb: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Colored queue-label boxes, row-major. Empty when the picture is not a card grid."""
    hsv = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2HSV)
    mask = cv2.inRange(hsv, (5, 120, 150), (30, 255, 255))
    cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    for c in cnts:
        x, y, w, h = cv2.boundingRect(c)
        if w * h < LABEL_AREA or w > h * LABEL_ASPECT:
            continue
        boxes.append((x, y, w, h))
    if len(boxes) < 4:
        return []
    heights = sorted(b[3] for b in boxes)
    box_h = heights[len(heights) // 2]
    boxes = [b for b in boxes if 0.5 * box_h <= b[3] <= 2.0 * box_h]
    return sorted(boxes, key=lambda b: (round(b[1] / 200), b[0]))


def _row_starts(boxes: list[tuple[int, int, int, int]]) -> list[int]:
    rows: list[int] = []
    for _, y, _, _ in boxes:
        if not rows or y - rows[-1] > 120:
            rows.append(y)
    return rows


def _slots_from_times(times: list[int]) -> list[str]:
    slots = ["on"] * SLOTS
    for a, b in zip(times[0::2], times[1::2], strict=False):
        if b <= a:
            b = 1440
        for i in range(a // 30, min(SLOTS, (b + 29) // 30)):
            slots[i] = "off"
    return slots


def _date_from_top(img_rgb: np.ndarray, text_reader, first_row_y: int) -> tuple[str | None, str | None]:
    if first_row_y < 40:
        return None, None
    top = img_rgb[: max(40, first_row_y - 10)]
    lines = read_lines(top, detect_lines(top), text_reader)
    fallback: tuple[str | None, str | None] | None = None
    for line in lines:
        parts = date_parts(line.text)
        if parts is None:
            continue
        day, month, year = parts
        iso = iso_date(day, month, year)
        note = f"date_from_text={line.text.strip()}"
        if year is not None:
            # A complete date is more specific than a date without a year. Keep looking
            # after a yearless candidate so a full date later in the title is not hidden.
            return iso, note
        if fallback is None:
            fallback = (None, note)
    return fallback if fallback is not None else (None, None)


def read_card_grid(img_rgb: np.ndarray, text_reader) -> ParseResult | None:
    """Parse a card grid, or None when the picture does not look like one."""
    if text_reader is None:
        return None
    boxes = label_boxes(img_rgb)
    if len(boxes) < 4:
        return None
    rows = _row_starts(boxes)
    row_step = (rows[1] - rows[0]) if len(rows) > 1 else 320
    first_row = [b for b in boxes if abs(b[1] - rows[0]) < 60]
    xs = sorted(b[0] for b in first_row)
    col_step = int(np.median(np.diff(xs))) if len(xs) > 1 else 420
    box_h = int(np.median([b[3] for b in boxes]))
    card_h = max(int(row_step - box_h * 0.45), int(box_h * 3.0))
    card_w = max(200, int(col_step - box_h * 0.45))

    res = ParseResult()
    res.layout = "card_grid"
    labels = []
    for x, y, w, h in boxes:
        label = cv2.cvtColor(img_rgb[y:y + h, x:x + w], cv2.COLOR_RGB2GRAY)
        (text, conf), = text_reader([np.dstack([255 - label] * 3)])
        labels.append((x, y, w, h, queue_of((text or "").strip()), float(conf)))
        if not text:
            res.notes.append("label_unread")
    unread = sum(1 for lab in labels if lab[4] is None)
    if unread > max(1, len(labels) // 4):
        return None  # more than a quarter of labels unread: not a card grid we can trust

    for x, y, _w, _h, q, label_conf in labels:
        if q is None:
            continue
        body = img_rgb[max(0, y - 25):y + card_h, max(0, x - 20):x + card_w]
        lines = read_lines(body, detect_lines(body), text_reader)
        times = time_pairs(" ".join(line.text for line in lines))
        iv_conf = min((line.conf for line in lines if time_pairs(line.text)), default=0.0)
        slots = _slots_from_times(times)
        res.queues[q] = slots
        conf = min(label_conf, iv_conf) if times else label_conf
        res.confidence[q] = [round(conf, 3)] * SLOTS
    if not res.queues:
        return None
    date, date_note = _date_from_top(img_rgb, text_reader, rows[0])
    if date:
        res.date = date
    if date_note:
        res.notes.append(date_note)
        if not date:  # read without a year: say so, as the text path does (T-115)
            res.notes.append("date_year_missing")
    res.notes.append(f"cards={len(res.queues)}")
    return res
