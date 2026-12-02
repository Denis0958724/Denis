from __future__ import annotations

from datetime import date

import pytest
from helpers import kyiv, make_schedule

from server.models import ScheduleStatus
from server.push import RecordingSender, build_messages, notify_changes, should_notify
from server.storage import Storage

TODAY = date(2026, 12, 5)
NOW = kyiv(2026, 12, 5, 13, 40)


def _subscribe(storage: Storage, token: str, queue: str = "3.1", lang: str = "uk", kind: str = "expo") -> None:
    storage.upsert_subscription(kind, token, "kyiv-city", "dtek-kyiv", queue, lang)


def _changed(storage: Storage, **kwargs):
    storage.save_schedule(make_schedule([("18:00", "22:00")], **kwargs), now=kyiv(2026, 12, 5, 9))
    event = storage.save_schedule(make_schedule([("16:00", "20:00")], **kwargs), now=NOW)
    assert event is not None
    return event


@pytest.mark.anyio
async def test_change_goes_only_to_subscribers_of_that_queue(storage: Storage) -> None:
    _subscribe(storage, "ExponentPushToken[aaaaaaaa]", queue="3.1")
    _subscribe(storage, "ExponentPushToken[bbbbbbbb]", queue="3.2")
    sender = RecordingSender()

    report = await notify_changes([_changed(storage)], storage, sender, now=NOW)

    assert report.delivered == 1 and report.failed == 0
    message = sender.sent[0]
    assert message.subscription.token == "ExponentPushToken[aaaaaaaa]"
    assert message.title == "Графік змінено"
    assert "16:00\u201320:00 замість 18:00\u201322:00" in message.body
    assert message.data == {
        "type": "schedule_changed",
        "region": "kyiv-city",
        "provider": "dtek-kyiv",
        "queue": "3.1",
        "date": "2026-12-05",
        "version_hash": message.data["version_hash"],
    }
    assert message.data["version_hash"].startswith("sha256:")


@pytest.mark.anyio
async def test_text_is_in_the_language_of_the_subscription(storage: Storage) -> None:
    _subscribe(storage, "ExponentPushToken[ukukukuk]", lang="uk")
    _subscribe(storage, "ExponentPushToken[enenenen]", lang="en")
    sender = RecordingSender()
    await notify_changes([_changed(storage)], storage, sender, now=NOW)
    titles = {message.subscription.lang: message.title for message in sender.sent}
    assert titles == {"uk": "Графік змінено", "en": "Schedule changed"}


def test_first_sight_of_today_is_not_announced(storage: Storage) -> None:
    _subscribe(storage, "ExponentPushToken[aaaaaaaa]")
    event = storage.save_schedule(make_schedule([("18:00", "22:00")]), now=NOW)
    assert event is not None
    assert not should_notify(event, TODAY)
    assert build_messages([event], storage, TODAY) == []


def test_published_tomorrow_is_announced_but_waiting_is_not(storage: Storage) -> None:
    waiting = storage.save_schedule(make_schedule(status=ScheduleStatus.waiting, day="2026-12-06"), now=NOW)
    assert waiting is not None and not should_notify(waiting, TODAY)
    published = storage.save_schedule(make_schedule([("08:00", "12:00")], day="2026-12-06"), now=NOW)
    assert published is not None and should_notify(published, TODAY)


def test_past_days_are_never_announced(storage: Storage) -> None:
    event = _changed(storage, day="2026-12-04")
    assert not should_notify(event, TODAY)


def test_emergency_for_today_is_announced(storage: Storage) -> None:
    _subscribe(storage, "ExponentPushToken[aaaaaaaa]")
    storage.save_schedule(make_schedule([("18:00", "22:00")]), now=kyiv(2026, 12, 5, 9))
    event = storage.save_schedule(make_schedule(status=ScheduleStatus.emergency), now=NOW)
    assert event is not None
    messages = build_messages([event], storage, TODAY)
    assert [message.title for message in messages] == ["Екстрені відключення"]


def test_resubscribe_moves_the_device_to_another_queue(storage: Storage) -> None:
    _subscribe(storage, "ExponentPushToken[aaaaaaaa]", queue="3.1")
    _subscribe(storage, "ExponentPushToken[aaaaaaaa]", queue="5.2", lang="en")
    assert storage.subscriptions_for("kyiv-city", "dtek-kyiv", "3.1") == []
    moved = storage.subscriptions_for("kyiv-city", "dtek-kyiv", "5.2")
    assert len(moved) == 1 and moved[0].lang == "en"
    assert storage.delete_subscription("ExponentPushToken[aaaaaaaa]") is True
    assert storage.delete_subscription("ExponentPushToken[aaaaaaaa]") is False
