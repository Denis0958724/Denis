"""Ivano-Frankivsk Oblast: Prykarpattiaoblenergo official JSON API.

Endpoints:
- https://be-svitlo.oe.if.ua/schedule-by-queue?queue=1.1 .. 6.2 (12 subqueues, one GET each).
- Public page: https://svitlo.oe.if.ua/ (robots.txt Allow: /; API host returns 403 on robots.txt,
  which RFC 9309 treats as no crawl restrictions).

Response format (verified live 2026-12-02/03):
[
  {
    "eventDate": "03.12.2026",
    "queues": {
      "1.1": [
        {"shutdownHours": "08:00-11:00", "from": "08:00", "to": "11:00", "status": 1}
      ]
    },
    "createdAt": "02.12.2026 21:40",
    "scheduleApprovedSince": "02.12.2026 22:50"
  }
]

Semantics verified from the official SPA bundle (svitlo.oe.if.ua):
- Non-empty list in queues[q] -> SCHEDULE_PLANNED (unlisted hours have power on).
- Empty list [] in queues[q] with valid eventDate -> NO_SCHEDULE_PLANNED ("Не застосовується", power on 24h).
- status == 1 -> definite outage (SlotState.off). Any other status code is unverified
  and fails closed to SlotState.maybe.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import date as date_type
from datetime import datetime
from typing import Any
from urllib.parse import parse_qs, urlparse

from server.config import KYIV_TZ
from server.models import (
    MINUTES_IN_DAY,
    DaySchedule,
    ScheduleKind,
    ScheduleStatus,
    SlotState,
    normalize_slots,
    time_to_minutes,
)
from server.parsers._text_utils import STANDARD_12_QUEUES
from server.parsers.base import ParseError, SourceInfo, SourceParser

logger = logging.getLogger(__name__)

BASE_URL = "https://be-svitlo.oe.if.ua/schedule-by-queue?queue={queue}"

INFO = SourceInfo(
    source_id="ivano_frankivsk_oe",
    region="ivano-frankivsk",
    provider="oblenergo-ivano-frankivsk",
    provider_name_uk="Прикарпаттяобленерго",
    provider_name_en="Prykarpattiaoblenergo",
    url=BASE_URL.format(queue=STANDARD_12_QUEUES[0]),
    public_url="https://svitlo.oe.if.ua/",
    label_uk="Прикарпаттяобленерго",
    label_en="Prykarpattiaoblenergo",
    poll_minutes=15,
)

_QUEUE_RE = re.compile(r"^[1-9]\d?(?:\.[12])?$")


def _parse_event_date(value: Any, source_id: str) -> date_type:
    if not isinstance(value, str) or not value.strip():
        raise ParseError(f"{source_id}: missing eventDate")
    try:
        return datetime.strptime(value.strip(), "%d.%m.%Y").date()
    except ValueError as exc:
        raise ParseError(f"{source_id}: invalid eventDate {value!r}") from exc


def _parse_kyiv_dt(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    for fmt in ("%d.%m.%Y %H:%M", "%d.%m.%Y %H:%M:%S"):
        try:
            return datetime.strptime(text, fmt).replace(tzinfo=KYIV_TZ)
        except ValueError:
            continue
    return None


def _parse_time_bounds(item: dict[str, Any], source_id: str, queue: str) -> tuple[int, int]:
    raw_from = item.get("from")
    raw_to = item.get("to")
    if not isinstance(raw_from, str) or not isinstance(raw_to, str):
        raise ParseError(f"{source_id}: queue {queue} interval missing 'from'/'to': {item!r}")
    from_str = raw_from.strip()
    to_str = raw_to.strip()
    if re.match(r"^\d:\d\d$", from_str):
        from_str = "0" + from_str
    if re.match(r"^\d:\d\d$", to_str):
        to_str = "0" + to_str
    try:
        start_min = time_to_minutes(from_str)
        end_min = time_to_minutes(to_str)
    except ValueError as exc:
        raise ParseError(f"{source_id}: queue {queue} bad time bounds {from_str!r}-{to_str!r}: {exc}") from exc

    # Utilities sometimes encode end-of-day midnight as "00:00" instead of "24:00".
    if end_min == 0 and start_min > 0:
        end_min = MINUTES_IN_DAY
    if end_min <= start_min:
        raise ParseError(f"{source_id}: queue {queue} non-increasing interval {from_str!r}-{to_str!r}")
    return start_min, end_min


def _queue_from_url(url: str) -> str | None:
    params = parse_qs(urlparse(url).query)
    values = params.get("queue")
    if values and values[0]:
        return values[0].strip()
    return None


class IvanoFrankivskOeParser(SourceParser):
    info = INFO

    def urls(self) -> list[str]:
        return [BASE_URL.format(queue=queue) for queue in STANDARD_12_QUEUES]

    def _map_status(self, raw_status: Any) -> SlotState:
        # Only status=1 ("definite outage") is verified from live API responses.
        # Fail closed on any other status value: never mark an unknown code as power on.
        if raw_status == 1 and not isinstance(raw_status, bool):
            return SlotState.off
        logger.warning("%s: unknown interval status %r, treating as maybe", self.info.source_id, raw_status)
        return SlotState.maybe

    def _parse_one(
        self,
        raw: bytes,
        fetched_at: datetime,
        *,
        source_url: str,
        expected_queue: str | None = None,
    ) -> list[DaySchedule]:
        try:
            data = json.loads(raw)
        except (ValueError, UnicodeDecodeError) as exc:
            raise ParseError(f"{self.info.source_id}: response is not JSON: {exc}") from exc

        if not isinstance(data, list) or not data:
            raise ParseError(f"{self.info.source_id}: expected non-empty JSON list of daily schedules")

        schedules: list[DaySchedule] = []
        seen: set[tuple[date_type, str]] = set()
        for entry in data:
            if not isinstance(entry, dict):
                raise ParseError(f"{self.info.source_id}: expected JSON object entry, got {type(entry).__name__}")
            day = _parse_event_date(entry.get("eventDate"), self.info.source_id)
            queues = entry.get("queues")
            if not isinstance(queues, dict) or not queues:
                raise ParseError(f"{self.info.source_id}: missing or empty 'queues' map for {day}")

            if expected_queue is not None and expected_queue not in queues:
                raise ParseError(
                    f"{self.info.source_id}: expected queue {expected_queue!r} not in response keys {list(queues)}"
                )

            source_updated_at = _parse_kyiv_dt(entry.get("scheduleApprovedSince")) or _parse_kyiv_dt(
                entry.get("createdAt")
            )

            for queue_key, items in queues.items():
                queue = str(queue_key).strip()
                if not _QUEUE_RE.match(queue):
                    raise ParseError(f"{self.info.source_id}: invalid queue key {queue_key!r}")
                if not isinstance(items, list):
                    raise ParseError(f"{self.info.source_id}: queue {queue} intervals must be a list")

                key = (day, queue)
                if key in seen:
                    raise ParseError(f"{self.info.source_id}: duplicate schedule for {day} queue {queue}")
                seen.add(key)

                raw_slots: list[tuple[int, int, SlotState]] = []
                for item in items:
                    if not isinstance(item, dict):
                        raise ParseError(f"{self.info.source_id}: queue {queue} interval must be an object")
                    start_min, end_min = _parse_time_bounds(item, self.info.source_id, queue)
                    state = self._map_status(item.get("status"))
                    raw_slots.append((start_min, end_min, state))

                try:
                    slots = normalize_slots(raw_slots, fill=SlotState.on)
                except ValueError as exc:
                    raise ParseError(f"{self.info.source_id}: invalid slots for {day} queue {queue}: {exc}") from exc

                schedules.append(
                    DaySchedule(
                        region=self.info.region,
                        provider=self.info.provider,
                        queue=queue,
                        date=day,
                        status=ScheduleStatus.schedule,
                        slots=slots,
                        source_url=source_url,
                        fetched_at=fetched_at,
                        kind=ScheduleKind.official,
                        source_updated_at=source_updated_at,
                    )
                )

        if not schedules:
            raise ParseError(f"{self.info.source_id}: no valid schedules parsed")
        return schedules

    def parse(self, raw: bytes, fetched_at: datetime) -> list[DaySchedule]:
        return self._parse_one(raw, fetched_at, source_url=self.info.url)

    def parse_many(self, responses: list[tuple[str, bytes]], fetched_at: datetime) -> list[DaySchedule]:
        if not responses:
            raise ParseError(f"{self.info.source_id}: empty responses list")
        schedules: list[DaySchedule] = []
        seen: set[tuple[date_type, str]] = set()
        for url, raw in responses:
            expected_queue = _queue_from_url(url)
            parsed = self._parse_one(raw, fetched_at, source_url=url, expected_queue=expected_queue)
            for sched in parsed:
                key = (sched.date, sched.queue)
                if key in seen:
                    raise ParseError(f"{self.info.source_id}: duplicate schedule across responses for {key}")
                seen.add(key)
                schedules.append(sched)
        return schedules


parser = IvanoFrankivskOeParser()
