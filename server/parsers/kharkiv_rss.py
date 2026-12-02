"""Kharkiv Oblast: Kharkivoblenergo official public RSS feed.

Endpoint: https://oblenergo.kharkiv.ua/uk/rss.xml (allowed by robots.txt).
Schedule items list outage windows per subqueue, e.g.:
  1.1 09:30-12:00; 13:00-20:00; 21:00-24:00
"""

from __future__ import annotations

import email.utils
import re
import xml.etree.ElementTree as ET
from datetime import date as date_type
from datetime import datetime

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
    source_id="kharkiv_rss",
    region="kharkiv",
    provider="oblenergo-kharkiv",
    provider_name_uk="Харківобленерго",
    provider_name_en="Kharkivoblenergo",
    url="https://oblenergo.kharkiv.ua/uk/rss.xml",
    public_url="https://oblenergo.kharkiv.ua/",
    label_uk="Харківобленерго (RSS)",
    label_en="Kharkivoblenergo (RSS)",
    poll_minutes=15,
)

_QUEUE_LINE_RE = re.compile(r"^\s*(?:черга\s*)?([1-6]\.[12])\s*[:\-–—]?\s*(.*)$", re.IGNORECASE)
_SECOND_QUEUE_RE = re.compile(r"(?<!\d)[1-6]\.[12](?!\d)")
_NO_OUTAGE_HINTS = ("не вимикається", "без відключень", "відключень немає", "не планується", "світло є")


def _parse_pub_date(raw_pub: str | None) -> datetime | None:
    if not raw_pub:
        return None
    try:
        dt = email.utils.parsedate_to_datetime(raw_pub.strip())
    except (TypeError, ValueError):
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=KYIV_TZ)
    return dt.astimezone(KYIV_TZ).replace(microsecond=0)


def _extract_queues(lines: list[str], source_id: str) -> dict[str, list[tuple[int, int, SlotState]]]:
    queues: dict[str, list[tuple[int, int, SlotState]]] = {}
    for line in lines:
        match = _QUEUE_LINE_RE.match(line)
        if not match:
            continue
        queue = match.group(1)
        rest = match.group(2).strip()
        if not rest:
            continue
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


class KharkivRssParser(SourceParser):
    info = INFO

    def parse(self, raw: bytes, fetched_at: datetime) -> list[DaySchedule]:
        try:
            root = ET.fromstring(raw)
        except ET.ParseError as exc:
            raise ParseError(f"{self.info.source_id}: invalid RSS XML: {exc}") from exc

        items = root.findall(".//item")
        if not items:
            raise ParseError(f"{self.info.source_id}: RSS feed has no items")

        # Keep the newest item (by pubDate) for each calendar date.
        best_by_day: dict[date_type, tuple[datetime | None, list[DaySchedule]]] = {}

        for item in items:
            title = (item.findtext("title") or "").strip()
            description = item.findtext("description") or ""
            lines = html_to_lines(description)
            pub_dt = _parse_pub_date(item.findtext("pubDate"))
            ref_date = (pub_dt or fetched_at).astimezone(KYIV_TZ).date()

            queues = _extract_queues(lines, self.info.source_id)
            if len(queues) >= 3:
                combined_hint = f"{title} {description[:500]}".lower()
                if "графік" not in combined_hint and "гпв" not in combined_hint:
                    continue
                day = parse_uk_date(title, ref_date)
                if day is None:
                    body_lead = " ".join(
                        line for line in lines if "у харківській" in line.lower() or "гпв" in line.lower()
                    )
                    day = parse_uk_date(body_lead, ref_date)
                if day is None:
                    continue
                prev = best_by_day.get(day)
                if prev is not None:
                    prev_dt = prev[0]
                    if prev_dt is not None and (pub_dt is None or pub_dt <= prev_dt):
                        continue

                day_schedules: list[DaySchedule] = []
                for queue, raw_slots in queues.items():
                    try:
                        slots = normalize_slots(raw_slots, fill=SlotState.on)
                    except ValueError as exc:
                        raise ParseError(
                            f"{self.info.source_id}: overlapping slots in {queue} on {day}: {exc}"
                        ) from exc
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
                            source_updated_at=pub_dt,
                        )
                    )
                best_by_day[day] = (pub_dt, day_schedules)
                continue

            # Operational emergency (GAV) or GPV-cancelled notice without queue hours.
            notice_text = f"{title}\n" + "\n".join(lines)
            notice = detect_special_day_notice(notice_text)
            if notice is None:
                continue
            day = parse_uk_date(title, ref_date)
            if day is None:
                body_lead = " ".join(
                    line for line in lines if "у харківській" in line.lower() or "відключ" in line.lower()
                )
                day = parse_uk_date(body_lead, ref_date) or (pub_dt.date() if pub_dt else None)
            if day is None:
                continue
            prev = best_by_day.get(day)
            if prev is not None:
                prev_dt = prev[0]
                if prev_dt is not None and (pub_dt is None or pub_dt <= prev_dt):
                    continue
            if notice == "emergency":
                special_schedules = [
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
                        source_updated_at=pub_dt,
                    )
                    for queue in STANDARD_12_QUEUES
                ]
            else:
                full_on = normalize_slots([], fill=SlotState.on)
                special_schedules = [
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
                        source_updated_at=pub_dt,
                    )
                    for queue in STANDARD_12_QUEUES
                ]
            best_by_day[day] = (pub_dt, special_schedules)

        if not best_by_day:
            raise ParseError(f"{self.info.source_id}: no GPV schedule items found in RSS")

        out: list[DaySchedule] = []
        for day in sorted(best_by_day):
            out.extend(best_by_day[day][1])
        return out


parser = KharkivRssParser()
