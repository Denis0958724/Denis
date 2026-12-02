"""Mykolaiv Oblast: Mykolaivoblenergo official JSON API.

Endpoint: https://off.energy.mk.ua/api/v2/schedule/active (allowed by robots.txt).
Queue IDs (verified live from /api/outage-queue/by-type/3) and 48 half-hour time_series_id slots
(verified live from /api/schedule/time-series, 1 = 00:00-00:30 ... 48 = 23:30-24:00) map directly
to normalized DaySchedule entries.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any

from server.config import KYIV_TZ
from server.models import DaySchedule, ScheduleKind, ScheduleStatus, SlotState, normalize_slots
from server.parsers.base import ParseError, SourceInfo, SourceParser

logger = logging.getLogger(__name__)

INFO = SourceInfo(
    source_id="mykolaiv_mk",
    region="mykolaiv",
    provider="oblenergo-mykolaiv",
    provider_name_uk="Миколаївобленерго",
    provider_name_en="Mykolaivoblenergo",
    url="https://off.energy.mk.ua/api/v2/schedule/active",
    public_url="https://off.energy.mk.ua/",
    label_uk="Миколаївобленерго",
    label_en="Mykolaivoblenergo",
    poll_minutes=10,
)

# Official GPV subqueue IDs from https://off.energy.mk.ua/api/outage-queue/by-type/3
QUEUE_ID_MAP: dict[int, str] = {
    14: "1.1",
    15: "1.2",
    16: "2.1",
    17: "2.2",
    19: "3.1",
    20: "3.2",
    21: "4.1",
    22: "4.2",
    24: "5.1",
    25: "5.2",
    26: "6.1",
    27: "6.2",
}

_TYPE_MAP: dict[str, SlotState] = {
    "off": SlotState.off,
    "sure_off": SlotState.off,
    "probably_off": SlotState.maybe,
    "maybe": SlotState.maybe,
    "on": SlotState.on,
    "enable": SlotState.on,
}

# Precedence when resolving duplicate entries for the same 30-minute cell.
_SEVERITY: dict[SlotState, int] = {
    SlotState.on: 0,
    SlotState.maybe: 1,
    SlotState.off: 2,
}


def _parse_iso(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=KYIV_TZ)
    return dt.astimezone(KYIV_TZ).replace(microsecond=0)


class MykolaivMkParser(SourceParser):
    info = INFO

    def _map_type(self, raw_type: Any) -> SlotState:
        state = _TYPE_MAP.get(str(raw_type).strip().lower())
        if state is None:
            logger.warning("%s: unknown slot type %r, treating as maybe", self.info.source_id, raw_type)
            return SlotState.maybe
        return state

    def parse(self, raw: bytes, fetched_at: datetime) -> list[DaySchedule]:
        try:
            data = json.loads(raw)
        except (ValueError, UnicodeDecodeError) as exc:
            raise ParseError(f"{self.info.source_id}: response is not JSON: {exc}") from exc

        if not isinstance(data, list) or not data:
            raise ParseError(f"{self.info.source_id}: expected non-empty JSON list of active schedules")

        schedules: list[DaySchedule] = []
        for entry in data:
            if not isinstance(entry, dict):
                continue
            start_dt = _parse_iso(entry.get("from"))
            if start_dt is None:
                continue
            day = start_dt.date()
            series = entry.get("series")
            if not isinstance(series, list):
                raise ParseError(f"{self.info.source_id}: schedule {entry.get('id')} has non-list series")

            # Map queue -> {time_series_id (1..48): SlotState}
            per_queue: dict[str, dict[int, SlotState]] = {q: {} for q in QUEUE_ID_MAP.values()}
            latest_updated: datetime | None = None

            for cell in series:
                if not isinstance(cell, dict):
                    continue
                queue_id = cell.get("outage_queue_id")
                ts_id = cell.get("time_series_id")
                if not isinstance(queue_id, int) or not isinstance(ts_id, int):
                    continue
                queue = QUEUE_ID_MAP.get(queue_id)
                if queue is None:
                    # Unknown ID may mean renumbering; skipping would falsely mark all queues as power on.
                    raise ParseError(f"{self.info.source_id}: unknown outage_queue_id {queue_id}")
                if not 1 <= ts_id <= 48:
                    raise ParseError(f"{self.info.source_id}: time_series_id out of range: {ts_id}")

                state = self._map_type(cell.get("type"))
                existing = per_queue[queue].get(ts_id)
                if existing is None or _SEVERITY[state] > _SEVERITY[existing]:
                    per_queue[queue][ts_id] = state

                updated = _parse_iso(cell.get("updated_at") or cell.get("created_at"))
                if updated and (latest_updated is None or updated > latest_updated):
                    latest_updated = updated

            for queue in QUEUE_ID_MAP.values():
                cells = per_queue[queue]
                raw_slots = [((ts_id - 1) * 30, ts_id * 30, state) for ts_id, state in cells.items()]
                # Active API lists only OFF / PROBABLY_OFF half-hours; unlisted slots have power on.
                slots = normalize_slots(raw_slots, fill=SlotState.on)
                schedules.append(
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
                        source_updated_at=latest_updated,
                    )
                )

        if not schedules:
            raise ParseError(f"{self.info.source_id}: no valid active schedules found")
        return schedules


parser = MykolaivMkParser()
