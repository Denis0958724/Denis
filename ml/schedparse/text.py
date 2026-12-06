"""Text lines in schedule images: detection (classical) and reading (our digit CRNN).

Detection: morphological gradient -> Otsu -> characters as connected components -> characters
merged into lines by horizontal closing with a kernel scaled to the local character height.
Reading: the digit reader trained in train_digits.py (charset 0-9 % . : -), letters are ignored by
design, so "Черга 1.1" reads as "1.1" and "з 15:00 по 18:00" as "15:0018:00".
"""
from __future__ import annotations

import datetime as dt
import re
from collections.abc import Callable
from dataclasses import dataclass

import cv2
import numpy as np

TIME_RE = re.compile(r"([0-2]?\d):([0-5]\d)")
# 4-digit groups like "0230" or "2000" that the CRNN emits when it drops the colon
HHMM_RE = re.compile(r"(?<![\d:])(\d{2})(\d{2})(?![\d:])")
QUEUE_RE = re.compile(r"^(\d{1,2})[.\-/](\d)$")
# One outage interval as printed on a card line (T-111): two-digit hours, half-hour minutes
CLEAN_INTERVAL_RE = re.compile(r"([0-2]\d):([03]0)-([0-2]\d):([03]0)")
# A date like "05.12" or "05.12.2026": the month is written with two digits, which a queue
# label ("1.1", "12.2" - CONTRACTS section 1) never has, so the two never collide. A complete
# year has four digits; a two-digit year is never expanded to 20xx (T-136).
DATE_RE = re.compile(r"^(\d{1,2})\.(\d{2})(?:\.(\d{4}))?$")
# The same date with the dot between day and month dropped by the reader ("2511.2026", T-115).
# Only with a four-digit year: then neither a queue label nor a time can look like it. Only a
# two-digit day: "111.2026" means a lost digit of the day ("15.11" -> 01.11 on D3 test), and it is
# right only when the lost digit was a leading zero, so three digits are not a date.
DATE_NO_DOT_RE = re.compile(r"^(\d{2})(\d{2})\.(\d{4})$")


@dataclass
class TextLine:
    x: int
    y: int
    w: int
    h: int
    text: str = ""
    conf: float = 0.0

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.h / 2


def detect_lines(img_rgb: np.ndarray, min_h: int = 7) -> list[TextLine]:
    gray = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2GRAY)
    grad = cv2.morphologyEx(gray, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8))
    _, bw = cv2.threshold(grad, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    bw = (bw > 0).astype(np.uint8)
    _n, _, stats, _ = cv2.connectedComponentsWithStats(bw)
    H, W = gray.shape
    heights = [s[3] for s in stats[1:] if min_h <= s[3] <= H * 0.2 and s[2] <= s[3] * 3]
    if not heights:
        return []
    char_h = float(np.median(heights))
    # glue characters of a line: horizontal closing proportional to the character height
    k = max(3, int(char_h * 0.9))
    closed = cv2.morphologyEx(bw, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (k, 1)))
    _n, _, stats, _ = cv2.connectedComponentsWithStats(closed)
    lines = []
    for x, y, w, h, area in stats[1:]:
        if h < min_h or h > H * 0.25 or w < h * 0.8 or w > W * 0.95:
            continue
        if area < 0.15 * w * h:
            continue
        lines.append(TextLine(int(x), int(y), int(w), int(h)))
    lines.sort(key=lambda t: (t.y, t.x))
    return lines


def is_clean_interval(text: str) -> bool:
    """One interval "HH:MM-HH:MM" on the half-hour grid, start before end (00:00 as the end is 24:00)."""
    m = CLEAN_INTERVAL_RE.fullmatch(text.strip())
    if not m:
        return False
    a = int(m.group(1)) * 60 + int(m.group(2))
    b = int(m.group(3)) * 60 + int(m.group(4))
    return a < (b or 1440) <= 1440


def trim_leading_icon(crop: np.ndarray) -> np.ndarray | None:
    """The crop without a separate blob at its left edge (an icon), or None when there is none.

    A blob counts when it is at most 0.9 of the crop height wide and a gap of at least 0.12 of
    the height follows it; the cut keeps 0.15 of the height before the next ink. Characters of a
    line sit closer than that, so a plain line comes back as None (T-111).
    """
    gray = cv2.cvtColor(crop, cv2.COLOR_RGB2GRAY)
    _, bw = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    ink = bw > 0
    if ink.mean() > 0.5:  # light text on a dark background
        ink = ~ink
    cols = ink.any(0)
    xs = np.flatnonzero(cols)
    if xs.size == 0:
        return None
    h, n = crop.shape[0], len(cols)
    x = int(xs[0])
    while x < n and cols[x]:
        x += 1
    first_w, gap_start = x - int(xs[0]), x
    while x < n and not cols[x]:
        x += 1
    if x >= n or first_w > 0.9 * h or x - gap_start < 0.12 * h:
        return None
    return crop[:, max(0, x - int(0.15 * h)):]


def read_lines(
    img_rgb: np.ndarray,
    lines: list[TextLine],
    reader: Callable[[list[np.ndarray]], list[tuple[str, float]]],
    pad: float = 0.25,
) -> list[TextLine]:
    """Read every line crop; a crop with an icon in front is read again without it (T-111).

    Chernihiv prints a lightning icon before each interval and the reader took it for a digit
    (06:00 -> "0:00", 16:30 -> "10:30"). The second reading replaces the first only when it is a
    clean interval: trimming a real first character leaves a one-digit hour, which is not clean,
    so lines without an icon (Lviv, Sumy) keep their reading.
    """
    crops = []
    H, W = img_rgb.shape[:2]
    for t in lines:
        p = int(t.h * pad)
        crops.append(img_rgb[max(0, t.y - p):min(H, t.y + t.h + p), max(0, t.x - p):min(W, t.x + t.w + p)])
    if not crops:
        return lines
    trimmed = [(i, cut) for i, crop in enumerate(crops) if (cut := trim_leading_icon(crop)) is not None]
    reads = reader(crops + [c for _, c in trimmed])
    first = list(reads[:len(crops)])
    for (i, _), second in zip(trimmed, reads[len(crops):], strict=True):
        if is_clean_interval(second[0]):
            first[i] = second
    for t, (txt, conf) in zip(lines, first, strict=True):
        t.text, t.conf = txt, conf
    return lines


def times_in(text: str) -> list[int]:
    """Minutes since midnight for every time in the text, left to right; 24:00 allowed as day end.

    Recovers bare 4-digit HHMM groups (CRNN often drops the colon: "0230" -> 02:30),
    skipping groups that overlap an explicit HH:MM match.
    """
    found: list[tuple[int, int]] = []  # (position, minutes)
    spans: list[tuple[int, int]] = []
    for m in TIME_RE.finditer(text):
        h, mi = int(m.group(1)), int(m.group(2))
        spans.append((m.start(), m.end()))
        if h > 24 or (h == 24 and mi):
            continue
        found.append((m.start(), h * 60 + mi))
    for m in HHMM_RE.finditer(text):
        if any(m.start() >= s and m.start() < e for s, e in spans):
            continue
        h, mi = int(m.group(1)), int(m.group(2))
        if h > 24 or mi > 59:
            continue
        found.append((m.start(), h * 60 + mi))
    found.sort()
    return [v for _, v in found]


def queue_of(text: str) -> str | None:
    m = QUEUE_RE.match(text.strip())
    if not m:
        return None
    return f"{int(m.group(1))}.{m.group(2)}"


def date_parts(text: str) -> tuple[int, int, int | None] | None:
    """A date line as (day, month, year or None). Unread or impossible dates stay None.

    A queue label ("1.1") is never a date here: its second component is one digit, a date's
    month is two. Day 0 and month 13+ do not exist, so they are rejected, not guessed.
    A date printed without a year keeps year=None: the caller decides what the year is,
    a missing year is never invented. A complete printed date has a four-digit year; a
    two-digit year is not guessed as 20xx ("3.12.25" is not a date, T-136). "2511.2026" is
    25.11.2026: the reader drops the first dot
    (T-115); without a four-digit year, or with three digits before it ("111.2026", a lost digit
    of the day), such a run of digits is not taken for a date. For the same reason a one-digit day
    before a four-digit year is not a date (T-130): the providers print "05.12.2026", and on D3
    train + val every such reading was a lost digit ("22.11.2026" read as "2.11.2026").
    """
    m = DATE_RE.match(text.strip()) or DATE_NO_DOT_RE.match(text.strip())
    if not m:
        return None
    if len(m.group(1)) == 1 and m.group(3) and len(m.group(3)) == 4:
        return None
    day, month = int(m.group(1)), int(m.group(2))
    if not 1 <= day <= 31 or not 1 <= month <= 12:
        return None
    if not m.group(3):
        return day, month, None
    year = int(m.group(3))
    if not 2020 <= year <= 2100:
        return None
    return day, month, year


def photo_date_plausible(iso: str, today: dt.date) -> bool:
    """Whether a date read from a photo can be believed: the calendar has it and its year is at
    most one year away from the request (T-115).

    A misread year ("03.12.2026" read as "3.12.23" -> 2023-12-03) would be saved without a word,
    while a dropped date makes the server use the request date and say so. Old pictures of the
    previous year still pass, so the 2025-2026 sets keep their dates.
    """
    try:
        day = dt.date.fromisoformat(iso)
    except (TypeError, ValueError):
        return False
    return abs(day.year - today.year) <= 1


def iso_date(day: int, month: int, year: int | None, default_year: int | None = None) -> str | None:
    """ISO date for parsed parts; None when the year is unknown and no context supplies it."""
    y = year or default_year
    if y is None:
        return None
    return f"{y:04d}-{month:02d}-{day:02d}"


def parse_list_layout(
    lines: list[TextLine],
) -> tuple[dict[str, list[tuple[int, int]]], dict[tuple[int, int], float], list[str]]:
    """Queue labels and outage intervals laid out as rows or cards.

    Returns (queue -> [(start, end)], (start, end) -> OCR confidence of the line it was read
    from, notes). The confidence travels with the interval so that downstream slots inherit
    the honesty of the reading instead of a made-up constant.
    """
    notes: list[str] = []
    labels = [(t, queue_of(t.text)) for t in lines]
    labels = [(t, q) for t, q in labels if q]
    intervals = []
    for t in lines:
        ts = times_in(t.text)
        if len(ts) >= 2 and queue_of(t.text) is None:
            for a, b in zip(ts[0::2], ts[1::2], strict=False):
                if b == 0:
                    b = 1440
                if b > a:
                    intervals.append((t, a, b))
    out: dict[str, list[tuple[int, int]]] = {q: [] for _, q in labels}
    conf: dict[tuple[int, int], float] = {}
    for t, a, b in intervals:
        best, best_d = None, 1e9
        for lt, q in labels:
            v_overlap = min(t.y + t.h, lt.y + lt.h) - max(t.y, lt.y)
            if v_overlap > 0.3 * min(t.h, lt.h) and lt.cx < t.cx:      # same row, label on the left
                d = t.x - (lt.x + lt.w)
            elif lt.cy < t.cy:
                # card: label above; prefer the same column (x-centre within half a card width)
                col_penalty = abs(lt.cx - t.cx) / max(1.0, lt.w)
                d = (t.y - (lt.y + lt.h)) * 1.5 + col_penalty * lt.h
            else:
                continue
            if d >= -lt.h and d < best_d:
                best, best_d = q, d
        if best is None:
            notes.append(f"orphan_interval {a}-{b}")
            continue
        out[best].append((a, b))
        conf[(a, b)] = max(conf.get((a, b), 0.0), t.conf)
    return out, conf, notes


def intervals_to_slots(iv: list[tuple[int, int]], slot: int = 30) -> list[str]:
    states = ["on"] * (1440 // slot)
    for a, b in iv:
        for i in range(len(states)):
            s0, s1 = i * slot, (i + 1) * slot
            if min(s1, b) - max(s0, a) >= slot / 2:
                states[i] = "off"
    return states
