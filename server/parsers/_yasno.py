"""Shared parser for the public YASNO planned outages JSON.

Endpoint: https://app.yasno.ua/api/blackout-service/public/shutdowns/regions/{region}/dsos/{dso}/planned-outages
Response: {"<group>": {"today": {...}, "tomorrow": {...}, "updatedOn": "<iso>"}, ...}
A day is {"slots": [{"start": <minutes>, "end": <minutes>, "type": "<type>"}], "date": "<iso>", "status": "<status>"}.

Mapping to docs/CONTRACTS.md:
- ScheduleApplies    -> status "schedule", slots as given (Definite = off, NotPlanned = on)
- WaitingForSchedule -> status "waiting", slots dropped (the source marks them as not confirmed)
- EmergencyShutdowns -> status "emergency", slots dropped (the schedule is not applied)
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any

from server.config import KYIV_TZ
from server.models import DaySchedule, ScheduleStatus, SlotState, normalize_slots
from server.parsers.base import ParseError, SourceInfo, SourceParser

logger = logging.getLogger(__name__)

YASNO_URL = (
    "https://app.yasno.ua/api/blackout-service/public/shutdowns/regions/{region}/dsos/{dso}/planned-outages"
)

_SLOT_TYPES = {
    "definite": SlotState.off,
    "notplanned": SlotState.on,
    "possible": SlotState.maybe,
    "probable": SlotState.maybe,
    "maybe": SlotState.maybe,
}

_DAY_STATUSES = {
    "scheduleapplies": ScheduleStatus.schedule,
    "waitingforschedule": ScheduleStatus.waiting,
    "emergencyshutdowns": ScheduleStatus.emergency,
}


def _parse_iso(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=KYIV_TZ)
    return parsed


class YasnoPlannedParser(SourceParser):
    def __init__(self, info: SourceInfo) -> None:
        self.info = info

    def _slot_state(self, raw_type: Any) -> SlotState:
        state = _SLOT_TYPES.get(str(raw_type).strip().lower())
        if state is None:
            # An unknown type must never be shown as "power is on": treat it as uncertain.
            logger.warning("%s: unknown slot type %r, treating as maybe", self.info.source_id, raw_type)
            return SlotState.maybe
        return state

    def _status(self, raw_status: Any) -> ScheduleStatus:
        status = _DAY_STATUSES.get(str(raw_status).strip().lower())
        if status is None:
            # An unknown status means we cannot promise the slots are in force.
            logger.warning("%s: unknown day status %r, treating as waiting", self.info.source_id, raw_status)
            return ScheduleStatus.waiting
        return status

    def parse(self, raw: bytes, fetched_at: datetime) -> list[DaySchedule]:
        try:
            data = json.loads(raw)
        except (ValueError, UnicodeDecodeError) as exc:
            raise ParseError(f"{self.info.source_id}: response is not JSON: {exc}") from exc
        if not isinstance(data, dict) or not data:
            raise ParseError(f"{self.info.source_id}: expected a non-empty JSON object of groups")

        schedules: list[DaySchedule] = []
        for queue, group in data.items():
            if not isinstance(group, dict):
                continue
            source_updated_at = _parse_iso(group.get("updatedOn"))
            for day_key in ("today", "tomorrow"):
                day = group.get(day_key)
                if not isinstance(day, dict):
                    continue
                day_start = _parse_iso(day.get("date"))
                if day_start is None:
                    continue
                status = self._status(day.get("status"))
                raw_slots = day.get("slots") or []
                if not isinstance(raw_slots, list):
                    raise ParseError(f"{self.info.source_id}: slots of group {queue} is not a list")

                slots = []
                if status == ScheduleStatus.schedule:
                    if not raw_slots:
                        # "Schedule applies" with no slots tells us nothing we can show as fact.
                        logger.warning("%s: group %s has status schedule and no slots", self.info.source_id, queue)
                        status = ScheduleStatus.waiting
                    else:
                        try:
                            slots = normalize_slots(
                                [
                                    (int(slot["start"]), int(slot["end"]), self._slot_state(slot.get("type")))
                                    for slot in raw_slots
                                ],
                                fill=SlotState.maybe,
                            )
                        except (KeyError, TypeError, ValueError) as exc:
                            raise ParseError(
                                f"{self.info.source_id}: bad slots in group {queue}: {exc}"
                            ) from exc

                schedules.append(
                    DaySchedule(
                        region=self.info.region,
                        provider=self.info.provider,
                        queue=str(queue),
                        date=day_start.astimezone(KYIV_TZ).date(),
                        status=status,
                        slots=slots,
                        source_url=self.info.url,
                        fetched_at=fetched_at,
                        source_updated_at=source_updated_at,
                    )
                )

        if not schedules:
            raise ParseError(f"{self.info.source_id}: no groups with dated days found")
        return schedules
