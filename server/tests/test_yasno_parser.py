from __future__ import annotations

import json
from datetime import date

import pytest
from helpers import FIXTURES, kyiv

from server.diff import describe_change
from server.ingest import ingest
from server.models import ScheduleStatus, covers_whole_day
from server.parsers import ALL_PARSERS, PARSERS_BY_ID, ParseError, dnipropetrovsk_yasno, kyiv_yasno
from server.regions import REGIONS_BY_ID
from server.storage import ChangeKind, Storage

KYIV_SCHEDULE = FIXTURES / "kyiv-city" / "kyiv_yasno_20261202_2342.json"
KYIV_EMERGENCY = FIXTURES / "kyiv-city" / "kyiv_yasno_20261202_2327_emergency_reconstructed.json"
DNEM = FIXTURES / "dnipropetrovsk" / "dnipropetrovsk_yasno_dnem_20261202_2342.json"
CEK = FIXTURES / "dnipropetrovsk" / "dnipropetrovsk_yasno_cek_20261202_2342.json"

FETCHED = kyiv(2026, 12, 2, 23, 42)


def _off(schedule) -> list[tuple[str, str]]:
    return [(slot.start, slot.end) for slot in schedule.slots if slot.state.value == "off"]


def _by_key(schedules) -> dict:
    return {(item.queue, item.date.isoformat()): item for item in schedules}


def test_registry_is_consistent() -> None:
    assert len(PARSERS_BY_ID) == len(ALL_PARSERS)
    for parser in ALL_PARSERS:
        assert parser.info.region in REGIONS_BY_ID
        assert parser.info.url.startswith("https://")
        assert parser.info.public_url.startswith("https://")
        assert 5 <= parser.info.poll_minutes <= 15


# ---- real captures --------------------------------------------------------


def test_kyiv_schedule_in_force() -> None:
    schedules = kyiv_yasno.parser.parse(KYIV_SCHEDULE.read_bytes(), FETCHED)
    assert len(schedules) == 120
    assert {item.region for item in schedules} == {"kyiv-city"}
    assert {item.provider for item in schedules} == {"dtek-kyiv"}
    assert {item.status for item in schedules} == {ScheduleStatus.schedule}
    assert {item.date for item in schedules} == {date(2026, 12, 2), date(2026, 12, 3)}
    assert len({item.queue for item in schedules}) == 60
    assert all(covers_whole_day(item.slots) for item in schedules)

    by_key = _by_key(schedules)
    today = by_key[("1.1", "2026-12-02")]
    assert _off(today) == [("00:00", "05:00"), ("07:30", "17:30"), ("19:00", "24:00")]
    tomorrow = by_key[("1.1", "2026-12-03")]
    assert _off(tomorrow) == [("00:00", "01:30"), ("07:00", "13:00"), ("15:30", "23:00")]
    assert today.fetched_at == FETCHED
    assert today.source_url == kyiv_yasno.INFO.url
    assert today.kind.value == "official"


def test_kyiv_slots_match_the_source_minute_for_minute() -> None:
    raw = json.loads(KYIV_SCHEDULE.read_bytes())
    by_key = _by_key(kyiv_yasno.parser.parse(KYIV_SCHEDULE.read_bytes(), FETCHED))
    for queue, group in raw.items():
        for day_key in ("today", "tomorrow"):
            day = group[day_key]
            expected_off = sum(s["end"] - s["start"] for s in day["slots"] if s["type"] == "Definite")
            schedule = by_key[(queue, day["date"][:10])]
            parsed_off = sum(s.end_min - s.start_min for s in schedule.slots if s.state.value == "off")
            assert parsed_off == expected_off, (queue, day_key)


def test_kyiv_emergency_has_no_slots() -> None:
    schedules = kyiv_yasno.parser.parse(KYIV_EMERGENCY.read_bytes(), kyiv(2026, 12, 2, 23, 27))
    assert len(schedules) == 120
    assert {item.status for item in schedules} == {ScheduleStatus.emergency}
    assert all(item.slots == [] for item in schedules)
    # The source says when it last changed the data: 07:44 UTC is 09:44 in Kyiv.
    assert schedules[0].source_updated_at == kyiv(2026, 12, 2, 9, 44).replace(second=15)


def test_kyiv_emergency_then_schedule_is_detected(storage: Storage) -> None:
    """What really happened on 2 December 2026 between 23:27 and 23:42."""
    parser = kyiv_yasno.parser
    count, first = ingest(parser, KYIV_EMERGENCY.read_bytes(), kyiv(2026, 12, 2, 23, 27), storage)
    assert count == 120 and len(first) == 120
    assert {event.kind for event in first} == {ChangeKind.published}

    _, same = ingest(parser, KYIV_EMERGENCY.read_bytes(), kyiv(2026, 12, 2, 23, 32), storage)
    assert same == []

    _, changes = ingest(parser, KYIV_SCHEDULE.read_bytes(), FETCHED, storage)
    assert len(changes) == 120
    assert {event.kind for event in changes} == {ChangeKind.changed}
    assert {event.old_status for event in changes} == {ScheduleStatus.emergency}

    event = next(e for e in changes if e.queue == "1.1" and e.date == date(2026, 12, 3))
    assert describe_change(event, date(2026, 12, 2), "uk").body == (
        "Графік на завтра для черги 1.1 знову діє: "
        "відключення 00:00\u201301:30, 07:00\u201313:00, 15:30\u201323:00."
    )
    history = storage.schedule_history("kyiv-city", "dtek-kyiv", "1.1", date(2026, 12, 2))
    assert [item.schedule.status.value for item in history] == ["emergency", "schedule"]


def test_dnipro_dnem_today_applies_tomorrow_waits() -> None:
    schedules = dnipropetrovsk_yasno.dnem_parser.parse(DNEM.read_bytes(), FETCHED)
    assert len(schedules) == 36
    assert {item.provider for item in schedules} == {"dtek-dnipropetrovsk"}
    by_key = _by_key(schedules)
    today = by_key[("1.1", "2026-12-02")]
    assert today.status == ScheduleStatus.schedule
    assert _off(today) == [("07:00", "10:30"), ("16:00", "22:00")]
    tomorrow = by_key[("1.1", "2026-12-03")]
    assert tomorrow.status == ScheduleStatus.waiting
    assert tomorrow.slots == []


def test_dnipro_cek_has_its_own_queues() -> None:
    schedules = dnipropetrovsk_yasno.cek_parser.parse(CEK.read_bytes(), FETCHED)
    assert len(schedules) == 24
    assert {item.provider for item in schedules} == {"cek-dnipropetrovsk"}
    assert sorted({item.queue for item in schedules}) == [
        "1.1", "1.2", "2.1", "2.2", "3.1", "3.2", "4.1", "4.2", "5.1", "5.2", "6.1", "6.2",
    ]
    today = _by_key(schedules)[("1.1", "2026-12-02")]
    assert _off(today) == [("00:00", "01:30"), ("12:00", "19:00"), ("22:30", "24:00")]


# ---- edge cases built by hand ---------------------------------------------


def _payload(slots: list[dict], status: str = "ScheduleApplies") -> bytes:
    day = {"slots": slots, "date": "2026-12-05T00:00:00+02:00", "status": status}
    return json.dumps({"3.1": {"today": day, "updatedOn": "2026-12-05T08:00:00+00:00"}}).encode()


def _parse_one(raw: bytes):
    schedules = kyiv_yasno.parser.parse(raw, kyiv(2026, 12, 5, 13))
    assert len(schedules) == 1
    return schedules[0]


def test_unknown_slot_type_is_never_shown_as_power_on() -> None:
    schedule = _parse_one(
        _payload([{"start": 0, "end": 600, "type": "NotPlanned"}, {"start": 600, "end": 1440, "type": "Surprise"}])
    )
    assert [(s.start, s.end, s.state.value) for s in schedule.slots] == [
        ("00:00", "10:00", "on"),
        ("10:00", "24:00", "maybe"),
    ]


def test_gap_in_source_becomes_maybe() -> None:
    schedule = _parse_one(_payload([{"start": 960, "end": 1200, "type": "Definite"}]))
    assert [(s.start, s.end, s.state.value) for s in schedule.slots] == [
        ("00:00", "16:00", "maybe"),
        ("16:00", "20:00", "off"),
        ("20:00", "24:00", "maybe"),
    ]


def test_unknown_day_status_is_waiting_without_slots() -> None:
    schedule = _parse_one(_payload([{"start": 0, "end": 1440, "type": "NotPlanned"}], status="SomethingNew"))
    assert schedule.status == ScheduleStatus.waiting
    assert schedule.slots == []


def test_waiting_drops_preliminary_slots() -> None:
    schedule = _parse_one(_payload([{"start": 0, "end": 1440, "type": "Definite"}], status="WaitingForSchedule"))
    assert schedule.status == ScheduleStatus.waiting
    assert schedule.slots == []


def test_schedule_applies_without_slots_is_waiting() -> None:
    assert _parse_one(_payload([])).status == ScheduleStatus.waiting


@pytest.mark.parametrize(
    "raw",
    [
        b"<html>Service unavailable</html>",
        b"{}",
        b"[]",
        b'{"3.1": "oops"}',
        b'{"3.1": {"today": {"slots": [], "status": "ScheduleApplies"}}}',
        _payload([{"start": 0, "end": 700, "type": "Definite"}, {"start": 600, "end": 1440, "type": "NotPlanned"}]),
        _payload([{"start": "a", "end": 700, "type": "Definite"}]),
        _payload([{"end": 700, "type": "Definite"}]),
    ],
)
def test_broken_content_raises_parse_error(raw: bytes) -> None:
    with pytest.raises(ParseError):
        kyiv_yasno.parser.parse(raw, kyiv(2026, 12, 5, 13))


def test_day_is_taken_in_kyiv_time_even_if_source_uses_utc() -> None:
    day = {
        "slots": [{"start": 0, "end": 1440, "type": "NotPlanned"}],
        "date": "2026-12-04T22:00:00+00:00",
        "status": "ScheduleApplies",
    }
    raw = json.dumps({"3.1": {"today": day}}).encode()
    assert _parse_one(raw).date == date(2026, 12, 5)
