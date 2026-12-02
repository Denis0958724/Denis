"""Push delivery for schedule changes (docs/CONTRACTS.md, section 2).

Two kinds of subscription: "expo" (Expo push token, Android and iOS) and "webpush"
(browser subscription, sent with VAPID). The payload carries data only; the visible
text is built on the server in the language of the subscription from server/i18n.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date as date_type
from datetime import datetime
from typing import Protocol

from server.config import KYIV_TZ
from server.diff import describe_change
from server.models import ScheduleStatus
from server.storage import ChangeEvent, ChangeKind, Storage, Subscription

logger = logging.getLogger(__name__)

PUSH_SCHEDULE_CHANGED = "schedule_changed"


@dataclass(frozen=True)
class PushMessage:
    subscription: Subscription
    title: str
    body: str
    data: dict[str, str]


@dataclass
class SendReport:
    delivered: int = 0
    failed: int = 0
    # Addresses the push service reported as gone for good; they are removed from the database.
    gone: list[str] = field(default_factory=list)

    def merge(self, other: SendReport) -> None:
        self.delivered += other.delivered
        self.failed += other.failed
        self.gone.extend(other.gone)


class PushSender(Protocol):
    async def send(self, messages: list[PushMessage]) -> SendReport: ...


class RecordingSender:
    """Sends nothing and keeps the messages. For tests and for local runs without push."""

    def __init__(self) -> None:
        self.sent: list[PushMessage] = []

    async def send(self, messages: list[PushMessage]) -> SendReport:
        self.sent.extend(messages)
        return SendReport(delivered=len(messages))


class RoutingSender:
    """Gives every message to the sender of its subscription kind."""

    def __init__(self, senders: dict[str, PushSender]) -> None:
        self._senders = senders

    async def send(self, messages: list[PushMessage]) -> SendReport:
        report = SendReport()
        by_kind: dict[str, list[PushMessage]] = {}
        for message in messages:
            by_kind.setdefault(message.subscription.kind, []).append(message)
        for kind, batch in by_kind.items():
            sender = self._senders.get(kind)
            if sender is None:
                logger.info("push: %s messages of kind %s skipped, no sender configured", len(batch), kind)
                report.failed += len(batch)
                continue
            report.merge(await sender.send(batch))
        return report


def should_notify(event: ChangeEvent, today: date_type) -> bool:
    """Past days are never announced. The first time a day appears it is announced only if it
    is a future day with a real schedule: the first sight of today's data is usually a server
    start, and "no schedule yet" for tomorrow is not news."""
    if event.date < today:
        return False
    if event.kind == ChangeKind.published:
        return event.date > today and event.new_status != ScheduleStatus.waiting
    return True


def build_messages(events: list[ChangeEvent], storage: Storage, today: date_type) -> list[PushMessage]:
    messages: list[PushMessage] = []
    for event in events:
        if not should_notify(event, today):
            continue
        for subscription in storage.subscriptions_for(event.region, event.provider, event.queue):
            text = describe_change(event, today, subscription.lang)
            messages.append(
                PushMessage(
                    subscription=subscription,
                    title=text.title,
                    body=text.body,
                    data={
                        "type": PUSH_SCHEDULE_CHANGED,
                        "region": event.region,
                        "provider": event.provider,
                        "queue": event.queue,
                        "date": event.date.isoformat(),
                        "version_hash": event.new_hash,
                    },
                )
            )
    return messages


async def notify_changes(
    events: list[ChangeEvent],
    storage: Storage,
    sender: PushSender,
    now: datetime | None = None,
) -> SendReport:
    today = (now or datetime.now(KYIV_TZ)).astimezone(KYIV_TZ).date()
    messages = build_messages(events, storage, today)
    if not messages:
        return SendReport()
    report = await sender.send(messages)
    for address in report.gone:
        storage.delete_subscription(address)
    if report.gone:
        logger.info("push: %s expired subscriptions removed", len(report.gone))
    return report
