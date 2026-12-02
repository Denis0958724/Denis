from __future__ import annotations

from datetime import datetime
from pathlib import Path

from server.config import KYIV_TZ
from server.models import DaySchedule, ScheduleStatus, SlotState, normalize_slots

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def kyiv(year: int, month: int, day: int, hour: int = 0, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=KYIV_TZ)


def _minutes(value: str) -> int:
    hours, mins = value.split(":")
    return int(hours) * 60 + int(mins)


def make_schedule(
    off: list[tuple[str, str]] | None = None,
    maybe: list[tuple[str, str]] | None = None,
    *,
    status: ScheduleStatus = ScheduleStatus.schedule,
    queue: str = "3.1",
    day: str = "2026-12-05",
    region: str = "kyiv-city",
    provider: str = "dtek-kyiv",
    fetched_at: datetime | None = None,
) -> DaySchedule:
    """A schedule with the given outage intervals; the rest of the day is power on."""
    slots = []
    if status == ScheduleStatus.schedule:
        raw = [(_minutes(a), _minutes(b), SlotState.off) for a, b in off or []]
        raw += [(_minutes(a), _minutes(b), SlotState.maybe) for a, b in maybe or []]
        slots = normalize_slots(raw, fill=SlotState.on)
    return DaySchedule(
        region=region,
        provider=provider,
        queue=queue,
        date=day,
        status=status,
        slots=slots,
        source_url="https://example.org/schedule",
        fetched_at=fetched_at or kyiv(2026, 12, 5, 13, 2),
    )
