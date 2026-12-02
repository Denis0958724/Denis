from __future__ import annotations

from datetime import date

from helpers import kyiv, make_schedule

from server.diff import describe_change, diff_slots, format_intervals
from server.models import ScheduleStatus
from server.storage import ChangeKind, Storage, queue_sort_key

TODAY = date(2026, 12, 5)


def test_first_version_is_published(storage: Storage) -> None:
    event = storage.save_schedule(make_schedule([("18:00", "22:00")]), now=kyiv(2026, 12, 5, 9))
    assert event is not None
    assert event.kind == ChangeKind.published
    assert event.old_hash is None and event.old_slots is None
    assert [s.queue for s in storage.current_schedules("kyiv-city")] == ["3.1"]


def test_same_content_is_not_a_change(storage: Storage) -> None:
    storage.save_schedule(make_schedule([("18:00", "22:00")]), now=kyiv(2026, 12, 5, 9))
    again = make_schedule([("18:00", "22:00")], fetched_at=kyiv(2026, 12, 5, 9, 10))
    assert storage.save_schedule(again, now=kyiv(2026, 12, 5, 9, 10)) is None

    history = storage.schedule_history("kyiv-city", "dtek-kyiv", "3.1", TODAY)
    assert len(history) == 1
    # The row remembers when the unchanged schedule was last confirmed by the source.
    assert history[0].schedule.fetched_at == kyiv(2026, 12, 5, 9, 10)
    assert history[0].last_seen_at == kyiv(2026, 12, 5, 9, 10)


def test_change_keeps_history_and_marks_current(storage: Storage) -> None:
    storage.save_schedule(make_schedule([("18:00", "22:00")]), now=kyiv(2026, 12, 5, 9))
    event = storage.save_schedule(make_schedule([("16:00", "20:00")]), now=kyiv(2026, 12, 5, 13, 40))
    assert event is not None and event.kind == ChangeKind.changed
    assert event.old_hash != event.new_hash

    history = storage.schedule_history("kyiv-city", "dtek-kyiv", "3.1", TODAY)
    assert [item.is_current for item in history] == [False, True]
    current = storage.current_schedules("kyiv-city", "dtek-kyiv", "3.1")
    assert len(current) == 1
    assert current[0].version_hash == event.new_hash
    assert storage.changes_count("kyiv-city", "dtek-kyiv", "3.1", TODAY) == 1


def test_return_to_an_earlier_version_is_recorded_again(storage: Storage) -> None:
    """A -> B -> A must give three history rows: the demo shows every turn of the schedule."""
    first = make_schedule([("18:00", "22:00")])
    storage.save_schedule(first, now=kyiv(2026, 12, 5, 9))
    storage.save_schedule(make_schedule([("16:00", "20:00")]), now=kyiv(2026, 12, 5, 11))
    event = storage.save_schedule(make_schedule([("18:00", "22:00")]), now=kyiv(2026, 12, 5, 14))

    assert event is not None and event.new_hash == first.version_hash
    history = storage.schedule_history("kyiv-city", "dtek-kyiv", "3.1", TODAY)
    assert len(history) == 3
    assert [item.is_current for item in history] == [False, False, True]
    assert storage.changes_count("kyiv-city", "dtek-kyiv", "3.1", TODAY) == 2


def test_queues_and_days_do_not_mix(storage: Storage) -> None:
    storage.save_schedule(make_schedule([("18:00", "22:00")], queue="3.1"))
    storage.save_schedule(make_schedule([("10:00", "14:00")], queue="3.2"))
    storage.save_schedule(make_schedule([("08:00", "12:00")], queue="3.1", day="2026-12-06"))
    storage.save_schedule(make_schedule([("08:00", "12:00")], region="dnipropetrovsk", provider="cek-dnipropetrovsk"))

    assert len(storage.current_schedules("kyiv-city")) == 3
    assert len(storage.current_schedules("kyiv-city", queue="3.1")) == 2
    assert len(storage.current_schedules("kyiv-city", queue="3.1", date_from=TODAY, date_to=TODAY)) == 1
    assert storage.known_queues("kyiv-city", "dtek-kyiv") == ["3.1", "3.2"]
    assert storage.known_queues("dnipropetrovsk", "cek-dnipropetrovsk") == ["3.1"]


def test_last_change_ignores_first_publication(storage: Storage) -> None:
    storage.save_schedule(make_schedule([("18:00", "22:00")]))
    assert storage.last_change("kyiv-city", "dtek-kyiv", "3.1", TODAY) is None
    storage.save_schedule(make_schedule([("16:00", "20:00")]), now=kyiv(2026, 12, 5, 13, 40))
    change = storage.last_change("kyiv-city", "dtek-kyiv", "3.1", TODAY)
    assert change is not None
    assert change.created_at == kyiv(2026, 12, 5, 13, 40)
    assert [(s.start, s.end) for s in change.old_slots or [] if s.state.value == "off"] == [("18:00", "22:00")]


def test_queue_sort_is_numeric() -> None:
    queues = ["10.1", "2.1", "1.2", "1.1", "3", "A"]
    assert sorted(queues, key=queue_sort_key) == ["1.1", "1.2", "2.1", "3", "10.1", "A"]


def test_source_status_tracks_last_success(storage: Storage) -> None:
    assert storage.source_status("kyiv_yasno")["last_attempt_at"] is None
    storage.log_fetch("kyiv_yasno", kyiv(2026, 12, 5, 9), ok=True, http_status=200, schedules=120)
    storage.log_fetch("kyiv_yasno", kyiv(2026, 12, 5, 9, 10), ok=False, error="network: ConnectTimeout")
    status = storage.source_status("kyiv_yasno")
    assert status["last_attempt_ok"] is False
    assert status["last_error"] == "network: ConnectTimeout"
    assert status["last_success_at"] == kyiv(2026, 12, 5, 9).isoformat()


def test_storage_survives_reopen(tmp_path) -> None:
    path = tmp_path / "svitlo.db"
    first = Storage(path)
    first.save_schedule(make_schedule([("18:00", "22:00")]))
    first.close()
    second = Storage(path)
    assert len(second.current_schedules("kyiv-city")) == 1
    second.close()


# ---- diff and texts -------------------------------------------------------


def test_diff_slots_reports_intervals() -> None:
    old = make_schedule([("18:00", "22:00")])
    new = make_schedule([("16:00", "20:00")], maybe=[("20:00", "22:00")])
    diff = diff_slots(old.slots, new.slots)
    assert diff.old_off == [(1080, 1320)]
    assert diff.new_off == [(960, 1200)]
    assert diff.new_maybe == [(1200, 1320)]
    assert diff.off_changed and diff.maybe_changed
    assert format_intervals(diff.new_off) == "16:00\u201320:00"


def _change(storage: Storage, old, new):
    storage.save_schedule(old, now=kyiv(2026, 12, 5, 9))
    event = storage.save_schedule(new, now=kyiv(2026, 12, 5, 13, 40))
    assert event is not None
    return event


def test_text_for_moved_outage_matches_the_brief(storage: Storage) -> None:
    event = _change(storage, make_schedule([("18:00", "22:00")]), make_schedule([("16:00", "20:00")]))
    message = describe_change(event, TODAY, "uk")
    assert message.title == "Графік змінено"
    assert message.body == (
        "Графік на сьогодні для черги 3.1 змінено: відключення 16:00\u201320:00 замість 18:00\u201322:00."
    )
    english = describe_change(event, TODAY, "en")
    assert english.title == "Schedule changed"
    assert english.body == (
        "The schedule for today for queue 3.1 has changed: outage 16:00\u201320:00 instead of 18:00\u201322:00."
    )


def test_text_for_added_and_removed_outage(storage: Storage) -> None:
    added = _change(storage, make_schedule([]), make_schedule([("16:00", "20:00"), ("22:00", "24:00")]))
    assert describe_change(added, TODAY, "uk").body == (
        "Графік на сьогодні для черги 3.1 змінено: додано відключення 16:00\u201320:00, 22:00\u201324:00."
    )
    removed = storage.save_schedule(make_schedule([]), now=kyiv(2026, 12, 5, 15))
    assert removed is not None
    assert describe_change(removed, TODAY, "uk").body == (
        "Графік на сьогодні для черги 3.1 змінено: відключень не заплановано."
    )


def test_text_for_emergency_and_return(storage: Storage) -> None:
    emergency = _change(
        storage, make_schedule([("18:00", "22:00")]), make_schedule(status=ScheduleStatus.emergency)
    )
    message = describe_change(emergency, TODAY, "uk")
    assert message.title == "Екстрені відключення"
    assert message.body == "Діють екстрені відключення. Графік на сьогодні для черги 3.1 не застосовується."

    back = storage.save_schedule(make_schedule([("20:00", "23:00")]), now=kyiv(2026, 12, 5, 16))
    assert back is not None
    assert describe_change(back, TODAY, "uk").body == (
        "Графік на сьогодні для черги 3.1 знову діє: відключення 20:00\u201323:00."
    )


def test_text_for_published_tomorrow_with_maybe(storage: Storage) -> None:
    storage.save_schedule(make_schedule(status=ScheduleStatus.waiting, day="2026-12-06"), now=kyiv(2026, 12, 5, 9))
    event = storage.save_schedule(
        make_schedule([("08:00", "12:00")], maybe=[("12:00", "14:00")], day="2026-12-06"),
        now=kyiv(2026, 12, 5, 20),
    )
    assert event is not None
    message = describe_change(event, TODAY, "uk")
    assert message.title == "Графік опубліковано"
    assert message.body == (
        "Опубліковано графік на завтра для черги 3.1: відключення 08:00\u201312:00; "
        "можливі відключення 12:00\u201314:00."
    )


def test_text_uses_date_for_later_days(storage: Storage) -> None:
    event = storage.save_schedule(make_schedule([("08:00", "12:00")], day="2026-12-09"))
    assert event is not None
    assert describe_change(event, TODAY, "uk").body.startswith("Опубліковано графік на 09.12 для черги 3.1")
    assert describe_change(event, TODAY, "en").body.startswith("The schedule for 09.12 for queue 3.1 is published")


def test_unknown_language_falls_back_to_ukrainian(storage: Storage) -> None:
    event = _change(storage, make_schedule([("18:00", "22:00")]), make_schedule([("16:00", "20:00")]))
    assert describe_change(event, TODAY, "de").title == "Графік змінено"
