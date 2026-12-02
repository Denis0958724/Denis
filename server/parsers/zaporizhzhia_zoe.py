"""Zaporizhzhia Oblast: Zaporizhzhiaoblenergo official public outage page.

Endpoint: https://www.zoe.com.ua/outage/ (allowed by robots.txt).
The page is a reverse-chronological list of WordPress <article> entries. A single day is often
updated several times; we keep the newest (topmost) article for each of the latest dates.
"""

from __future__ import annotations

import re
from datetime import date as date_type
from datetime import datetime, timedelta

from server.config import KYIV_TZ
from server.models import DaySchedule, ScheduleKind, ScheduleStatus, SlotState, normalize_slots
from server.parsers._text_utils import (
    STANDARD_12_QUEUES,
    detect_special_day_notice,
    extract_intervals,
    html_to_lines,
    parse_uk_date,
)
from server.parsers.base import ParseError, SourceInfo, SourceParser

INFO = SourceInfo(
    source_id="zaporizhzhia_zoe",
    region="zaporizhzhia",
    provider="oblenergo-zaporizhzhia",
    provider_name_uk="Запоріжжяобленерго",
    provider_name_en="Zaporizhzhiaoblenergo",
    url="https://www.zoe.com.ua/outage/",
    public_url="https://www.zoe.com.ua/outage/",
    label_uk="Запоріжжяобленерго",
    label_en="Zaporizhzhiaoblenergo",
    poll_minutes=10,
)

_ARTICLE_RE = re.compile(r"<article\b[^>]*>(.*?)</article>", re.IGNORECASE | re.DOTALL)
_QUEUE_LINE_RE = re.compile(r"^\s*([1-6]\.[12])\s*[:\-–—]\s*(.+)$")
_SECOND_QUEUE_RE = re.compile(r"(?<!\d)[1-6]\.[12](?!\d)")
_UPDATED_TIME_RE = re.compile(r"оновлено(?:\s+о)?\s+(\d{1,2}):(\d{2})", re.IGNORECASE)
_NO_OUTAGE_HINTS = ("не вимикається", "без відключень", "відключень немає", "не планується", "світло є")
_MAX_DATES = 3


def _parse_updated_time(heading: str, day: date_type, fetched_at: datetime) -> datetime | None:
    match = _UPDATED_TIME_RE.search(heading)
    if not match:
        return None
    hour, minute = int(match.group(1)), int(match.group(2))
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    candidate = datetime(day.year, day.month, day.day, hour, minute, tzinfo=KYIV_TZ)
    fetched_kyiv = fetched_at.astimezone(KYIV_TZ)
    # Updates for tomorrow are often posted late in the previous evening (e.g. 23:22).
    if candidate > fetched_kyiv + timedelta(minutes=10):
        candidate -= timedelta(days=1)
    return candidate


def _extract_queues(lines: list[str], source_id: str) -> dict[str, list[tuple[int, int, SlotState]]]:
    queues: dict[str, list[tuple[int, int, SlotState]]] = {}
    for line in lines:
        match = _QUEUE_LINE_RE.match(line)
        if not match:
            continue
        queue = match.group(1)
        rest = match.group(2).strip()
        if _SECOND_QUEUE_RE.search(rest):
            raise ParseError(f"{source_id}: merged line with multiple queues starting at {queue}: {line!r}")
        lower = rest.lower()
        if any(hint in lower for hint in _NO_OUTAGE_HINTS):
            queues[queue] = []
            continue
        if ":" not in rest:
            continue
        try:
            intervals = extract_intervals(rest)
        except ValueError as exc:
            raise ParseError(f"{source_id}: bad time interval for queue {queue}: {exc}") from exc
        if intervals:
            queues[queue] = [(start, end, SlotState.off) for start, end in intervals]
    return queues


class ZaporizhzhiaZoeParser(SourceParser):
    info = INFO

    def parse(self, raw: bytes, fetched_at: datetime) -> list[DaySchedule]:
        html_text = raw.decode("utf-8", errors="replace")
        articles = _ARTICLE_RE.findall(html_text)
        if not articles:
            raise ParseError(f"{self.info.source_id}: no <article> blocks found")

        ref_date = fetched_at.astimezone(KYIV_TZ).date()
        by_day: dict[date_type, list[DaySchedule]] = {}
        seen_past_day = False

        for article_html in articles:
            lines = html_to_lines(article_html)
            if not lines:
                continue
            heading = lines[0]
            queues = _extract_queues(lines, self.info.source_id)

            if len(queues) < 3:
                notice = detect_special_day_notice("\n".join(lines))
                if notice is None:
                    continue
                day = parse_uk_date(heading, ref_date) or parse_uk_date(" ".join(lines[:3]), ref_date)
                if day is None:
                    # Undated emergency/cancel banner applies to today only when at the top of the feed
                    # (before any older archive date or today's GPV has been seen).
                    if seen_past_day or ref_date in by_day:
                        continue
                    day = ref_date
                if day in by_day:
                    continue
                updated_at = _parse_updated_time(heading, day, fetched_at)
                if notice == "emergency":
                    by_day[day] = [
                        DaySchedule(
                            region=self.info.region,
                            provider=self.info.provider,
                            queue=queue,
                            date=day,
                            status=ScheduleStatus.emergency,
                            slots=[],
                            source_url=self.info.url,
                            fetched_at=fetched_at,
                            kind=ScheduleKind.official,
                            source_updated_at=updated_at,
                        )
                        for queue in STANDARD_12_QUEUES
                    ]
                else:
                    full_on = normalize_slots([], fill=SlotState.on)
                    by_day[day] = [
                        DaySchedule(
                            region=self.info.region,
                            provider=self.info.provider,
                            queue=queue,
                            date=day,
                            status=ScheduleStatus.schedule,
                            slots=full_on,
                            source_url=self.info.url,
                            fetched_at=fetched_at,
                            kind=ScheduleKind.official,
                            source_updated_at=updated_at,
                        )
                        for queue in STANDARD_12_QUEUES
                    ]
                if day < ref_date:
                    seen_past_day = True
                if len(by_day) >= _MAX_DATES:
                    break
                continue

            day = parse_uk_date(heading, ref_date)
            if day is None:
                day = parse_uk_date(" ".join(lines[:3]), ref_date)
            if day is None:
                continue
            if day < ref_date:
                seen_past_day = True
            if day in by_day:
                continue

            updated_at = _parse_updated_time(heading, day, fetched_at)
            day_schedules: list[DaySchedule] = []
            for queue, raw_slots in queues.items():
                try:
                    slots = normalize_slots(raw_slots, fill=SlotState.on)
                except ValueError as exc:
                    raise ParseError(f"{self.info.source_id}: overlapping slots in {queue} on {day}: {exc}") from exc
                day_schedules.append(
                    DaySchedule(
                        region=self.info.region,
                        provider=self.info.provider,
                        queue=queue,
                        date=day,
                        status=ScheduleStatus.schedule,
                        slots=slots,
                        source_url=self.info.url,
                        fetched_at=fetched_at,
                        kind=ScheduleKind.official,
                        source_updated_at=updated_at,
                    )
                )
            by_day[day] = day_schedules
            if len(by_day) >= _MAX_DATES:
                break

        if not by_day:
            raise ParseError(f"{self.info.source_id}: no GPV schedules extracted from articles")

        out: list[DaySchedule] = []
        for day in sorted(by_day):
            out.extend(by_day[day])
        return out


parser = ZaporizhzhiaZoeParser()
