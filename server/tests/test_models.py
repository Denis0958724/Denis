from __future__ import annotations

from datetime import UTC, date, datetime

import pytest
from helpers import kyiv, make_schedule
from pydantic import ValidationError

from server.models import (
    DaySchedule,
    ScheduleStatus,
    Slot,
    SlotState,
    compute_version_hash,
    minutes_to_time,
    normalize_slots,
    time_to_minutes,
)


def test_time_conversion_round_trip() -> None:
    assert time_to_minutes("00:00") == 0
    assert time_to_minutes("07:30") == 450
    assert time_to_minutes("24:00") == 1440
    assert minutes_to_time(0) == "00:00"
    assert minutes_to_time(1440) == "24:00"
    assert minutes_to_time(time_to_minutes("23:45")) == "23:45"


@pytest.mark.parametrize("bad", ["24:30", "7:00", "12:60", "25:00", "", "12-00"])
def test_time_rejects_bad_values(bad: str) -> None:
    with pytest.raises(ValueError):
        time_to_minutes(bad)


def test_slot_must_have_positive_length() -> None:
    with pytest.raises(ValidationError):
        Slot(start="10:00", end="10:00", state=SlotState.off)
    with pytest.raises(ValidationError):
        Slot(start="12:00", end="10:00", state=SlotState.off)


def test_normalize_sorts_and_merges_neighbours() -> None:
    slots = normalize_slots(
        [
            (600, 720, SlotState.off),
            (0, 300, SlotState.on),
            (300, 600, SlotState.on),
            (720, 1440, SlotState.on),
        ]
    )
    assert [(s.start, s.end, s.state.value) for s in slots] == [
        ("00:00", "10:00", "on"),
        ("10:00", "12:00", "off"),
        ("12:00", "24:00", "on"),
    ]


def test_normalize_fills_gaps_with_given_state() -> None:
    slots = normalize_slots([(960, 1200, SlotState.off)], fill=SlotState.on)
    assert [(s.start, s.end, s.state.value) for s in slots] == [
        ("00:00", "16:00", "on"),
        ("16:00", "20:00", "off"),
        ("20:00", "24:00", "on"),
    ]


def test_normalize_keeps_gaps_without_fill() -> None:
    slots = normalize_slots([(960, 1200, SlotState.off)])
    assert [(s.start, s.end) for s in slots] == [("16:00", "20:00")]


def test_normalize_clamps_and_drops_empty() -> None:
    slots = normalize_slots([(-30, 60, SlotState.off), (100, 100, SlotState.off), (1400, 1500, SlotState.off)])
    assert [(s.start, s.end) for s in slots] == [("00:00", "01:00"), ("23:20", "24:00")]


def test_normalize_rejects_overlap() -> None:
    with pytest.raises(ValueError, match="overlapping"):
        normalize_slots([(0, 600, SlotState.on), (500, 700, SlotState.off)])


def test_schedule_requires_full_day_coverage() -> None:
    with pytest.raises(ValidationError, match="cover"):
        DaySchedule(
            region="kyiv-city",
            provider="dtek-kyiv",
            queue="3.1",
            date=date(2026, 12, 5),
            slots=[Slot(start="16:00", end="20:00", state=SlotState.off)],
            source_url="https://example.org",
            fetched_at=kyiv(2026, 12, 5, 13),
        )


@pytest.mark.parametrize("status", [ScheduleStatus.waiting, ScheduleStatus.emergency])
def test_slots_must_be_empty_when_schedule_not_in_force(status: ScheduleStatus) -> None:
    assert make_schedule(status=status).slots == []
    with pytest.raises(ValidationError, match="empty"):
        DaySchedule(
            region="kyiv-city",
            provider="dtek-kyiv",
            queue="3.1",
            date=date(2026, 12, 5),
            status=status,
            slots=[Slot(start="00:00", end="24:00", state=SlotState.on)],
            source_url="https://example.org",
            fetched_at=kyiv(2026, 12, 5, 13),
        )


def test_version_hash_ignores_fetch_time_and_url() -> None:
    first = make_schedule([("16:00", "20:00")], fetched_at=kyiv(2026, 12, 5, 9))
    second = make_schedule([("16:00", "20:00")], fetched_at=kyiv(2026, 12, 5, 15))
    assert first.version_hash == second.version_hash
    assert first.version_hash.startswith("sha256:")
    assert len(first.version_hash) == len("sha256:") + 64


def test_version_hash_changes_with_content() -> None:
    base = make_schedule([("16:00", "20:00")])
    assert base.version_hash != make_schedule([("18:00", "22:00")]).version_hash
    assert base.version_hash != make_schedule([("16:00", "20:00")], queue="3.2").version_hash
    assert base.version_hash != make_schedule([("16:00", "20:00")], day="2026-12-06").version_hash


def test_version_hash_distinguishes_waiting_from_emergency() -> None:
    waiting = make_schedule(status=ScheduleStatus.waiting)
    emergency = make_schedule(status=ScheduleStatus.emergency)
    assert waiting.slots == emergency.slots == []
    assert waiting.version_hash != emergency.version_hash


def test_version_hash_is_stable() -> None:
    """The exact value is part of the contract with the client; a change here must be a decision."""
    slots = normalize_slots([(960, 1200, SlotState.off)], fill=SlotState.on)
    value = compute_version_hash("kyiv-city", "dtek-kyiv", "3.1", date(2026, 12, 5), ScheduleStatus.schedule, slots)
    assert value == make_schedule([("16:00", "20:00")]).version_hash


def test_wrong_version_hash_is_rejected() -> None:
    good = make_schedule([("16:00", "20:00")])
    data = good.model_dump()
    data["version_hash"] = "sha256:" + "0" * 64
    with pytest.raises(ValidationError, match="version_hash"):
        DaySchedule(**data)


def test_fetched_at_is_stored_in_kyiv_time() -> None:
    schedule = make_schedule(fetched_at=datetime(2026, 12, 5, 11, 2, 11, 500, tzinfo=UTC))
    assert schedule.fetched_at.isoformat() == "2026-12-05T13:02:11+02:00"
    summer = make_schedule(day="2026-07-01", fetched_at=datetime(2026, 7, 1, 11, 0, tzinfo=UTC))
    assert summer.fetched_at.isoformat() == "2026-07-01T14:00:00+03:00"


def test_naive_datetime_is_rejected() -> None:
    with pytest.raises(ValidationError, match="timezone-aware"):
        make_schedule(fetched_at=datetime(2026, 12, 5, 13, 0))


def test_json_shape_matches_contract() -> None:
    data = make_schedule([("04:00", "08:00")], maybe=[("08:00", "24:00")]).model_dump(mode="json")
    assert data["region"] == "kyiv-city"
    assert data["date"] == "2026-12-05"
    assert data["status"] == "schedule"
    assert data["kind"] == "official"
    assert data["slots"] == [
        {"start": "00:00", "end": "04:00", "state": "on"},
        {"start": "04:00", "end": "08:00", "state": "off"},
        {"start": "08:00", "end": "24:00", "state": "maybe"},
    ]
    assert data["fetched_at"] == "2026-12-05T13:02:00+02:00"
