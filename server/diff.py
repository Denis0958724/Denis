"""Compare two versions of a day schedule and describe the change in plain words.

Deterministic: fixed rules and strings from server/i18n, no network.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date as date_type
from datetime import timedelta

from server.i18n import t
from server.models import ScheduleStatus, Slot, SlotState, minutes_to_time
from server.storage import ChangeEvent, ChangeKind

Interval = tuple[int, int]


@dataclass(frozen=True)
class SlotDiff:
    old_off: list[Interval]
    new_off: list[Interval]
    old_maybe: list[Interval]
    new_maybe: list[Interval]

    @property
    def off_changed(self) -> bool:
        return self.old_off != self.new_off

    @property
    def maybe_changed(self) -> bool:
        return self.old_maybe != self.new_maybe


def _intervals(slots: list[Slot] | None, state: SlotState) -> list[Interval]:
    return [(slot.start_min, slot.end_min) for slot in (slots or []) if slot.state == state]


def diff_slots(old: list[Slot] | None, new: list[Slot]) -> SlotDiff:
    return SlotDiff(
        old_off=_intervals(old, SlotState.off),
        new_off=_intervals(new, SlotState.off),
        old_maybe=_intervals(old, SlotState.maybe),
        new_maybe=_intervals(new, SlotState.maybe),
    )


def format_intervals(intervals: list[Interval]) -> str:
    return ", ".join(f"{minutes_to_time(start)}\u2013{minutes_to_time(end)}" for start, end in intervals)


def day_label(day: date_type, today: date_type, lang: str) -> str:
    if day == today:
        return t(lang, "push.day.today")
    if day == today + timedelta(days=1):
        return t(lang, "push.day.tomorrow")
    return t(lang, "push.day.date", date=day.strftime("%d.%m"))


@dataclass(frozen=True)
class ChangeMessage:
    title: str
    body: str


def describe_change(event: ChangeEvent, today: date_type, lang: str = "uk") -> ChangeMessage:
    """Short notification text for one change event."""
    fmt = {"day": day_label(event.date, today, lang), "queue": event.queue}

    if event.new_status == ScheduleStatus.emergency:
        return ChangeMessage(t(lang, "push.title.emergency"), t(lang, "push.emergency", **fmt))
    if event.new_status == ScheduleStatus.waiting:
        return ChangeMessage(t(lang, "push.title.changed"), t(lang, "push.waiting", **fmt))

    diff = diff_slots(event.old_slots, event.new_slots)
    had_schedule = event.kind == ChangeKind.changed and event.old_status == ScheduleStatus.schedule

    if event.old_status == ScheduleStatus.emergency:
        title, head = t(lang, "push.title.changed"), t(lang, "push.head.restored", **fmt)
    elif had_schedule:
        title, head = t(lang, "push.title.changed"), t(lang, "push.head.changed", **fmt)
    else:
        title, head = t(lang, "push.title.published"), t(lang, "push.head.published", **fmt)

    parts: list[str] = []
    if diff.new_off:
        new = format_intervals(diff.new_off)
        if had_schedule and diff.old_off and diff.off_changed:
            parts.append(t(lang, "push.body.replaced", new=new, old=format_intervals(diff.old_off)))
        elif had_schedule and not diff.old_off:
            parts.append(t(lang, "push.body.added", new=new))
        else:
            parts.append(t(lang, "push.body.off", new=new))
    elif not diff.new_maybe:
        parts.append(t(lang, "push.body.none"))
    if diff.new_maybe:
        parts.append(t(lang, "push.body.maybe", maybe=format_intervals(diff.new_maybe)))

    return ChangeMessage(title, f"{head}: {'; '.join(parts)}.")
