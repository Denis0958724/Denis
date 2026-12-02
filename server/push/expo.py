"""Expo Push: Android and iOS builds made with Expo."""

from __future__ import annotations

import logging

import httpx

from server.push import PushMessage, SendReport

logger = logging.getLogger(__name__)

EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"
EXPO_BATCH = 100


class ExpoPushSender:
    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client or httpx.AsyncClient(timeout=20)

    async def send(self, messages: list[PushMessage]) -> SendReport:
        report = SendReport()
        for offset in range(0, len(messages), EXPO_BATCH):
            batch = messages[offset : offset + EXPO_BATCH]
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
                tickets = response.json().get("data", [])
            except (httpx.HTTPError, ValueError, AttributeError) as exc:
                logger.warning("push: Expo request failed: %s", type(exc).__name__)
                report.failed += len(batch)
                continue

            if not isinstance(tickets, list) or len(tickets) != len(batch):
                # Without a ticket per message we cannot tell which ones were accepted.
                logger.warning("push: Expo did not return one ticket per message (%s sent)", len(batch))
                report.failed += len(batch)
                continue
            for message, ticket in zip(batch, tickets, strict=True):
                if isinstance(ticket, dict) and ticket.get("status") == "ok":
                    report.delivered += 1
                    continue
                report.failed += 1
                details = ticket.get("details") if isinstance(ticket, dict) else None
                if isinstance(details, dict) and details.get("error") == "DeviceNotRegistered":
                    report.gone.append(message.subscription.token)
        return report
