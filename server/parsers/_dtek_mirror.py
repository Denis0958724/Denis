"""Shared parser for DTEK schedule JSON mirrors (uapowerguardkit/outage-data-ua, MIT).

DISABLED BY DECISION D-013 (DECISIONS.md): do NOT register mirror parsers in server.parsers.ALL_PARSERS.
The mirror obtains data by bypassing bot protection / robots.txt on official DTEK sites; per project
rule 1.11 we do not rely on third-party bypasses. Kept in the repo for reference and fixture tests only.
Format:
  {
    "lastUpdated": "<iso-utc>",
    "fact": {
      "update": "02.12.2026 22:07",
      "today": 1796162400,
      "data": {
        "<unix_ts_kyiv_midnight>": {
          "GPV1.1": {"1": "yes|no|maybe|first|second|mfirst|msecond", ..., "24": "..."}
        }
      }
    }
  }
Hour key "h" (1..24) covers [(h - 1):00, h:00).
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any

from server.config import KYIV_TZ
from server.models import DaySchedule, ScheduleKind, ScheduleStatus, SlotState, normalize_slots
from server.parsers._text_utils import parse_kyiv_dmy_hm
from server.parsers.base import ParseError, SourceInfo, SourceParser

logger = logging.getLogger(__name__)


def _parse_updated(data: dict[str, Any], fact: dict[str, Any]) -> datetime | None:
    raw_update = fact.get("update")
    if isinstance(raw_update, str) and " " in raw_update.strip():
        parts = raw_update.strip().split()
        if len(parts) == 2:
            parsed = parse_kyiv_dmy_hm(parts[0], parts[1])
            if parsed is not None:
                return parsed

    raw_iso = data.get("lastUpdated")
    if isinstance(raw_iso, str) and raw_iso:
        try:
            dt = datetime.fromisoformat(raw_iso.replace("Z", "+00:00"))
        except ValueError:
            return None
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=KYIV_TZ)
        return dt.astimezone(KYIV_TZ).replace(microsecond=0)
    return None


def _hour_to_slots(hour_index: int, code: Any, source_id: str) -> list[tuple[int, int, SlotState]]:
    start = (hour_index - 1) * 60
    mid = start + 30
    end = hour_index * 60
    value = str(code).strip().lower()
    if value == "yes":
        return [(start, end, SlotState.on)]
    if value == "no":
        return [(start, end, SlotState.off)]
    if value == "maybe":
        return [(start, end, SlotState.maybe)]
    if value == "first":
        return [(start, mid, SlotState.off), (mid, end, SlotState.on)]
    if value == "second":
        return [(start, mid, SlotState.on), (mid, end, SlotState.off)]
    if value == "mfirst":
        return [(start, mid, SlotState.maybe), (mid, end, SlotState.on)]
    if value == "msecond":
        return [(start, mid, SlotState.on), (mid, end, SlotState.maybe)]
    # Never assume unknown code means power is on.
    logger.warning("%s: unknown DTEK cell value %r at hour %s, treating as maybe", source_id, code, hour_index)
    return [(start, end, SlotState.maybe)]


def _normalize_queue_name(raw_queue: str) -> str:
    cleaned = raw_queue.strip()
    if cleaned.upper().startswith("GPV"):
        cleaned = cleaned[3:]
    return cleaned.strip()


class DtekMirrorParser(SourceParser):
    def __init__(self, info: SourceInfo, kind: ScheduleKind = ScheduleKind.official) -> None:
        self.info = info
        self._kind = kind

    def parse(self, raw: bytes, fetched_at: datetime) -> list[DaySchedule]:
        try:
            data = json.loads(raw)
        except (ValueError, UnicodeDecodeError) as exc:
            raise ParseError(f"{self.info.source_id}: response is not JSON: {exc}") from exc

        if not isinstance(data, dict):
            raise ParseError(f"{self.info.source_id}: expected top-level JSON object")

        fact = data.get("fact")
        if not isinstance(fact, dict) or not isinstance(fact.get("data"), dict):
            raise ParseError(f"{self.info.source_id}: missing fact.data mapping")

        fact_data: dict[str, Any] = fact["data"]
        if not fact_data:
            raise ParseError(f"{self.info.source_id}: fact.data is empty")

        source_updated_at = _parse_updated(data, fact)
        schedules: list[DaySchedule] = []

        for raw_ts, queues in fact_data.items():
            if not isinstance(queues, dict):
                continue
            try:
                day = datetime.fromtimestamp(int(raw_ts), tz=KYIV_TZ).date()
            except (TypeError, ValueError, OSError) as exc:
                raise ParseError(f"{self.info.source_id}: bad day timestamp {raw_ts!r}: {exc}") from exc

            for raw_queue, hours in queues.items():
                if not isinstance(hours, dict):
                    continue
                queue = _normalize_queue_name(str(raw_queue))
                if not queue:
                    continue

                raw_slots: list[tuple[int, int, SlotState]] = []
                for hour_key, cell_value in hours.items():
                    try:
                        hour_index = int(hour_key)
                    except (TypeError, ValueError) as exc:
                        raise ParseError(f"{self.info.source_id}: bad hour key {hour_key!r}") from exc
                    if not 1 <= hour_index <= 24:
                        raise ParseError(f"{self.info.source_id}: hour key out of range: {hour_index}")
                    raw_slots.extend(_hour_to_slots(hour_index, cell_value, self.info.source_id))

                if not raw_slots:
                    continue

                try:
                    # Missing hours (if any) are marked maybe, never falsely marked on.
                    slots = normalize_slots(raw_slots, fill=SlotState.maybe)
                except ValueError as exc:
                    raise ParseError(f"{self.info.source_id}: bad slots for {queue} on {day}: {exc}") from exc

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
                        kind=self._kind,
                        source_updated_at=source_updated_at,
                    )
                )

        if not schedules:
            raise ParseError(f"{self.info.source_id}: no schedules extracted from fact.data")
        return schedules
