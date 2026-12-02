"""Normalized schedule format (docs/CONTRACTS.md, section 1).

One DaySchedule describes one queue (group) of one provider for one local
calendar day in Europe/Kyiv. Slot times are local wall-clock "HH:MM"; the end
of the day is written as "24:00".
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date as date_type
from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field, field_validator, model_validator

from server.config import KYIV_TZ

_TIME_RE = re.compile(r"^(?:([01]\d|2[0-3]):([0-5]\d)|24:00)$")

MINUTES_IN_DAY = 24 * 60


def time_to_minutes(value: str) -> int:
    if not _TIME_RE.match(value):
        raise ValueError(f"invalid time {value!r}, expected HH:MM or 24:00")
    hours, minutes = value.split(":")
    return int(hours) * 60 + int(minutes)


def minutes_to_time(minutes: int) -> str:
    if not 0 <= minutes <= MINUTES_IN_DAY:
        raise ValueError(f"minutes out of range: {minutes}")
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


class SlotState(StrEnum):
    on = "on"
    off = "off"
    maybe = "maybe"


class ScheduleStatus(StrEnum):
    """schedule  - the published schedule is in force, slots cover the whole day
    waiting   - the schedule for this date is not published or not confirmed yet, slots are empty
    emergency - emergency shutdowns are in force, the schedule is not applied, slots are empty
    """

    schedule = "schedule"
    waiting = "waiting"
    emergency = "emergency"


class ScheduleKind(StrEnum):
    official = "official"
    forecast = "forecast"
    photo = "photo"


class Slot(BaseModel):
    start: str
    end: str
    state: SlotState

    @field_validator("start", "end")
    @classmethod
    def _check_time(cls, value: str) -> str:
        time_to_minutes(value)
        return value

    @model_validator(mode="after")
    def _check_order(self) -> Slot:
        if time_to_minutes(self.start) >= time_to_minutes(self.end):
            raise ValueError(f"slot start {self.start} must be before end {self.end}")
        return self

    @property
    def start_min(self) -> int:
        return time_to_minutes(self.start)

    @property
    def end_min(self) -> int:
        return time_to_minutes(self.end)


def normalize_slots(
    raw: list[tuple[int, int, SlotState]],
    fill: SlotState | None = None,
) -> list[Slot]:
    """Sort, clamp to the day, drop empty intervals and merge neighbours with the same state.

    `fill` is the state for intervals the source did not mention. Use `on` only when the
    source lists outages and everything else is power by definition; use `maybe` when a gap
    means "unknown". With `fill=None` gaps are left as they are.
    Overlapping intervals are an error in the source and raise ValueError.
    """
    cleaned: list[tuple[int, int, SlotState]] = []
    for start, end, state in raw:
        start = max(0, min(MINUTES_IN_DAY, int(start)))
        end = max(0, min(MINUTES_IN_DAY, int(end)))
        if end > start:
            cleaned.append((start, end, SlotState(state)))
    cleaned.sort(key=lambda item: (item[0], item[1]))

    for (_, prev_end, _), (start, end, _) in zip(cleaned, cleaned[1:], strict=False):
        if start < prev_end:
            raise ValueError(
                f"overlapping slots: one ends at {minutes_to_time(prev_end)}, "
                f"next is {minutes_to_time(start)}-{minutes_to_time(end)}"
            )

    if fill is not None:
        filled: list[tuple[int, int, SlotState]] = []
        cursor = 0
        for start, end, state in cleaned:
            if start > cursor:
                filled.append((cursor, start, fill))
            filled.append((start, end, state))
            cursor = end
        if cursor < MINUTES_IN_DAY:
            filled.append((cursor, MINUTES_IN_DAY, fill))
        cleaned = filled

    merged: list[tuple[int, int, SlotState]] = []
    for start, end, state in cleaned:
        if merged and merged[-1][1] == start and merged[-1][2] == state:
            merged[-1] = (merged[-1][0], end, state)
        else:
            merged.append((start, end, state))

    return [Slot(start=minutes_to_time(s), end=minutes_to_time(e), state=st) for s, e, st in merged]


def covers_whole_day(slots: list[Slot]) -> bool:
    cursor = 0
    for slot in slots:
        if slot.start_min != cursor:
            return False
        cursor = slot.end_min
    return cursor == MINUTES_IN_DAY


def compute_version_hash(
    region: str,
    provider: str,
    queue: str,
    day: date_type,
    status: ScheduleStatus,
    slots: list[Slot],
) -> str:
    """Hash of the meaning of a schedule. Fetch time and source URL are not part of it.

    `status` is part of the hash: a day that goes from `waiting` to `emergency` has empty
    slots in both versions, and that change must not be missed.
    """
    payload = {
        "region": region,
        "provider": provider,
        "queue": queue,
        "date": day.isoformat(),
        "status": status.value,
        "slots": [[slot.start, slot.end, slot.state.value] for slot in slots],
    }
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class DaySchedule(BaseModel):
    region: str
    provider: str
    queue: str
    date: date_type
    status: ScheduleStatus = ScheduleStatus.schedule
    slots: list[Slot]
    source_url: str
    fetched_at: datetime
    version_hash: str = Field(default="")
    kind: ScheduleKind = ScheduleKind.official
    # When the source itself says the data was last changed, if it says so.
    source_updated_at: datetime | None = None

    @field_validator("fetched_at", "source_updated_at")
    @classmethod
    def _to_kyiv(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("datetime must be timezone-aware")
        return value.astimezone(KYIV_TZ).replace(microsecond=0)

    @model_validator(mode="after")
    def _check_content(self) -> DaySchedule:
        if self.status == ScheduleStatus.schedule:
            if not covers_whole_day(self.slots):
                raise ValueError("slots must cover 00:00-24:00 without gaps when status is schedule")
        elif self.slots:
            raise ValueError(f"slots must be empty when status is {self.status.value}")
        expected = compute_version_hash(self.region, self.provider, self.queue, self.date, self.status, self.slots)
        if self.version_hash and self.version_hash != expected:
            raise ValueError("version_hash does not match schedule content")
        self.version_hash = expected
        return self
