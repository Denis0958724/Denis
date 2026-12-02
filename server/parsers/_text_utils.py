"""Shared pure text/date/HTML helpers for Ukrainian regional schedule parsers."""

from __future__ import annotations

import html
import re
from datetime import date as date_type
from datetime import datetime
from html.parser import HTMLParser
from typing import Literal

from server.config import KYIV_TZ

STANDARD_12_QUEUES: tuple[str, ...] = (
    "1.1",
    "1.2",
    "2.1",
    "2.2",
    "3.1",
    "3.2",
    "4.1",
    "4.2",
    "5.1",
    "5.2",
    "6.1",
    "6.2",
)

# Operational emergency / GAV notices (require active passive-participle verb or explicit
# "schedules do not apply", rejecting infinitives/nouns like "запроваджувати"/"введення"
# and hypothetical/FAQ phrasing like "можуть бути застосовані", "чи діють", "під час...").
_FAQ_EXPLAINER_RE = re.compile(
    r"^\s*[«\"']?(?:чому\b|що\s+робити\b|нагадування\s+щодо\b|відповідаємо\s+на\s+запитання\b)",
    re.IGNORECASE,
)
_EMERGENCY_ACTIVE_RE = re.compile(
    r"(?:"
    r"(?<!можуть\sбути\s)(?<!може\sбути\s)(?<!чи\s)"
    r"(?:застосован[оіа]|запроваджен[оіа]|введен[оіа]|діють)\s+"
    r"(?:спеціальн\w*\s+)?(?:графік\w*\s+аварійн\w*\s+відключень|аварійн\w*\s+(?:відключ\w*|знеструмл\w*)"
    r"|екстрен\w*\s+(?:відключ\w*|знеструмл\w*)|(?<![\w])с?гав(?![\w]))"
    r"|(?:аварійн\w*\s+відключ\w*|екстрен\w*\s+відключ\w*)\s+(?:діють|застосован[оіа]|запроваджен[оіа])"
    r"|(?<!під\sчас\sаварійних\sвідключень\s)(?<!під\sчас\sекстрених\sвідключень\s)"
    r"графік\w*(?:\s+погодинних\s+відключень)?\s+(?:тимчасово\s+)?(?:не\s+діють|не\s+працюють)"
    r")",
    re.IGNORECASE,
)

# Emergency / GAV cancellation (restoration back to hourly schedules, NOT GPV cancellation).
# Excludes future tense ("аварійні відключення будуть скасовані після стабілізації"), which means
# emergency shutdowns are currently ACTIVE.
_EMERGENCY_CANCELLED_RE = re.compile(
    r"(?:"
    r"(?<!будуть\s)(?<!буде\s)(?:скасован[оіа]|відмінен[оіа]|відмін\w*\s+(?:дії\s+)?(?:графік\w*\s+)?)\s*"
    r"(?:спеціальн\w*\s+)?"
    r"(?:графік\w*\s+аварійн\w*|аварійн\w*\s+відключ\w*|екстрен\w*\s+відключ\w*|(?<![\w])с?гав(?![\w]))"
    r"|(?:графік\w*\s+аварійн\w*|аварійн\w*\s+відключ\w*|екстрен\w*\s+відключ\w*|(?<![\w])с?гав(?![\w]))"
    r"(?:\d\.\d|[^.\n]){0,60}(?<!будуть\s)(?<!буде\s)(?:скасован[оіа]|відмінен[оіа])"
    r")",
    re.IGNORECASE,
)

# Hourly GPV schedule explicitly cancelled / not planned for the day (no planned outages).
_GPV_CANCELLED_RE = re.compile(
    r"(?:"
    r"(?:скасован\w*|відмінен\w*)\s+(?:ді[юї]\s+)?(?:графік\w*\s+погодинних\s+відключень|(?<![\w])гпв(?![\w]))"
    r"|(?:графік\w*\s+погодинних\s+відключень|(?<![\w])гпв(?![\w]))"
    r"(?:\d\.\d|[^.\n]){0,60}(?:скасован\w*|відмінен\w*|не\s+застосову\w*|не\s+запланован\w*)"
    r")",
    re.IGNORECASE,
)


def detect_special_day_notice(text: str) -> Literal["emergency", "gpv_cancelled"] | None:
    """Detect whether an operational utility notice announces active emergency shutdowns or GPV cancellation.

    Safety rules:
    - FAQ/explainer posts ("Чому...?", "Що робити...?", "Нагадування щодо...") return None.
    - Emergency (GAV / екстрені відключення) is ALWAYS checked before GPV cancellation so a post like
      "ГПВ скасовано, діють аварійні відключення" never falsely reports power on.
    - "ГАВ скасовано" (emergency ended, back to GPV) returns None so the underlying GPV applies.
    - Non-operational mentions (e.g. chatbot promo posts) return None.
    """
    if _FAQ_EXPLAINER_RE.match(text):
        return None
    if _EMERGENCY_ACTIVE_RE.search(text) and not _EMERGENCY_CANCELLED_RE.search(text):
        return "emergency"
    if _GPV_CANCELLED_RE.search(text) and not _EMERGENCY_ACTIVE_RE.search(text):
        return "gpv_cancelled"
    return None

UK_MONTHS: dict[str, int] = {
    "січня": 1,
    "січень": 1,
    "лютого": 2,
    "лютий": 2,
    "березня": 3,
    "березень": 3,
    "квітня": 4,
    "квітень": 4,
    "травня": 5,
    "травень": 5,
    "червня": 6,
    "червень": 6,
    "липня": 7,
    "липень": 7,
    "серпня": 8,
    "серпень": 8,
    "вересня": 9,
    "вересень": 9,
    "жовтня": 10,
    "жовтень": 10,
    "листопада": 11,
    "листопад": 11,
    "грудня": 12,
    "грудень": 12,
}

_MONTH_ALT = "|".join(sorted(UK_MONTHS, key=len, reverse=True))
UK_DATE_RE = re.compile(rf"\b(?P<day>[0-3]?\d)\s+(?P<month>{_MONTH_ALT})(?:\s+(?P<year>20\d{{2}}))?\b", re.IGNORECASE)
DMY_DATE_RE = re.compile(r"\b(?P<day>[0-3]?\d)\.(?P<month>[01]?\d)\.(?P<year>20\d{2})\b")

# Matches either "з HH:MM до HH:MM" or "HH:MM - HH:MM" (hyphen, en-dash, em-dash).
_INTERVAL_RE = re.compile(
    r"(?:з\s*)?(?P<s_h>[01]?\d|2[0-4]):(?P<s_m>[0-5]\d)"
    r"\s*(?:[-–—]|до)\s*"
    r"(?P<e_h>[01]?\d|2[0-4]):(?P<e_m>[0-5]\d)",
    re.IGNORECASE,
)

_BLOCK_TAGS = frozenset({"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "article", "section"})
_SKIP_TAGS = frozenset({"script", "style", "noscript"})


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._chunks: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lower = tag.lower()
        if lower in _SKIP_TAGS:
            self._skip_depth += 1
        elif self._skip_depth == 0 and lower in _BLOCK_TAGS:
            self._chunks.append("\n")

    def handle_endtag(self, tag: str) -> None:
        lower = tag.lower()
        if lower in _SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
        elif self._skip_depth == 0 and lower in _BLOCK_TAGS:
            self._chunks.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self._chunks.append(data)

    def lines(self) -> list[str]:
        raw = "".join(self._chunks).replace("\xa0", " ")
        out: list[str] = []
        for line in raw.splitlines():
            cleaned = re.sub(r"\s+", " ", line).strip()
            if cleaned:
                out.append(cleaned)
        return out


def html_to_lines(raw_html: str) -> list[str]:
    """Strip HTML safely into clean non-empty text lines (treats HTML strictly as untrusted data)."""
    extractor = _TextExtractor()
    extractor.feed(raw_html)
    extractor.close()
    return extractor.lines()


def clean_inline_html(raw_html: str) -> str:
    return " ".join(html_to_lines(raw_html))


def infer_year(month: int, day: int, reference: date_type) -> date_type:
    """Pick the calendar year nearest to `reference` for a day/month without explicit year."""
    candidates: list[date_type] = []
    for year in (reference.year - 1, reference.year, reference.year + 1):
        try:
            candidates.append(date_type(year, month, day))
        except ValueError:
            continue
    if not candidates:
        raise ValueError(f"invalid calendar day {day}.{month}")
    return min(candidates, key=lambda d: abs((d - reference).days))


def parse_uk_date(text: str, reference: date_type) -> date_type | None:
    """Find either DD.MM.YYYY or '<day> <Ukrainian month> [YYYY]' in `text`."""
    dmy = DMY_DATE_RE.search(text)
    if dmy:
        try:
            return date_type(int(dmy.group("year")), int(dmy.group("month")), int(dmy.group("day")))
        except ValueError:
            pass

    uk = UK_DATE_RE.search(html.unescape(text))
    if uk:
        day = int(uk.group("day"))
        month = UK_MONTHS[uk.group("month").lower()]
        year_raw = uk.group("year")
        if year_raw:
            try:
                return date_type(int(year_raw), month, day)
            except ValueError:
                return None
        try:
            return infer_year(month, day, reference)
        except ValueError:
            return None
    return None


def hhmm_to_minutes(hours: int, minutes: int) -> int:
    total = hours * 60 + minutes
    if not 0 <= total <= 24 * 60:
        raise ValueError(f"time out of range: {hours:02d}:{minutes:02d}")
    return total


def extract_intervals(text: str) -> list[tuple[int, int]]:
    """Extract all (start_min, end_min) intervals from a Ukrainian schedule line.

    An end time of "00:00" after a non-zero start (e.g. "21:00 - 00:00") is normalized to 24:00.
    Overnight intervals that cross midnight into the next day (e.g. "22:00 - 02:00") raise
    ValueError so parsers fail loudly with ParseError instead of silently truncating an outage.
    """
    normalized = html.unescape(text).replace("\xa0", " ")
    intervals: list[tuple[int, int]] = []
    for match in _INTERVAL_RE.finditer(normalized):
        start = hhmm_to_minutes(int(match.group("s_h")), int(match.group("s_m")))
        end = hhmm_to_minutes(int(match.group("e_h")), int(match.group("e_m")))
        # Some providers write "21:00 - 00:00" to mean until midnight (24:00).
        if end == 0 and start > 0:
            end = 24 * 60
        if start >= end:
            raise ValueError(f"invalid interval {match.group(0)!r}")
        intervals.append((start, end))
    return intervals


def parse_kyiv_dmy_hm(date_str: str, time_str: str) -> datetime | None:
    try:
        dt = datetime.strptime(f"{date_str.strip()} {time_str.strip()}", "%d.%m.%Y %H:%M")
    except ValueError:
        return None
    return dt.replace(tzinfo=KYIV_TZ)
