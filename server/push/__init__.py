"""Push delivery for schedule changes (docs/CONTRACTS.md, section 2).

Two kinds of subscription: "expo" (Expo push token, Android and iOS) and "webpush"
(browser subscription, sent with VAPID). The payload carries data only; the visible
text is built on the server in the language of the subscription from server/i18n.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date as date_type
from datetime import datetime
from typing import Protocol

import httpx

from server.config import KYIV_TZ
from server.diff import describe_change
from server.models import ScheduleStatus
from server.storage import ChangeEvent, ChangeKind, Storage, Subscription

logger = logging.getLogger(__name__)

EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"
EXPO_BATCH = 100

PUSH_SCHEDULE_CHANGED = "schedule_changed"


@dataclass(frozen=True)
class PushMessage:
    subscription: Subscription
    title: str
    body: str
    data: dict[str, str]


class PushSender(Protocol):
    async def send(self, messages: list[PushMessage]) -> int: ...


class RecordingSender:
    """Sends nothing and keeps the messages. For tests and for local runs without push."""

    def __init__(self) -> None:
        self.sent: list[PushMessage] = []

    async def send(self, messages: list[PushMessage]) -> int:
        self.sent.extend(messages)
        return len(messages)


class ExpoPushSender:
    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client or httpx.AsyncClient(timeout=20)

    async def send(self, messages: list[PushMessage]) -> int:
        expo = [message for message in messages if message.subscription.kind == "expo"]
        skipped = len(messages) - len(expo)
        if skipped:
            logger.info("push: %s web subscriptions skipped, Web Push sender is not configured", skipped)
        delivered = 0
        for offset in range(0, len(expo), EXPO_BATCH):
            batch = expo[offset : offset + EXPO_BATCH]
            payload = [
                {
                    "to": message.subscription.token,
                    "title": message.title,
                    "body": message.body,
                    "data": message.data,
                    "channelId": "schedule",
                    "priority": "high",
                }
                for message in batch
            ]
            try:
                response = await self._client.post(EXPO_PUSH_URL, json=payload)
                response.raise_for_status()
                delivered += len(batch)
            except httpx.HTTPError as exc:
                logger.warning("push: Expo request failed: %s", type(exc).__name__)
        return delivered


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
) -> int:
    today = (now or datetime.now(KYIV_TZ)).astimezone(KYIV_TZ).date()
    messages = build_messages(events, storage, today)
    if not messages:
        return 0
    return await sender.send(messages)
