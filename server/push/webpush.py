"""Web Push with VAPID for the installed web app (PWA).

The message is encrypted for the browser with the keys of the subscription, so the push
service (Google, Mozilla, Apple, Microsoft) relays it without being able to read it.
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import re
from collections.abc import Callable
from typing import Any

import requests
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from pywebpush import WebPushException, webpush

from server.push import PushMessage, SendReport
from server.push.targets import is_allowed_webpush_endpoint

logger = logging.getLogger(__name__)

# How long the push service keeps a message for a browser that is offline, in seconds.
# A schedule change is still useful a few hours later, not the next day.
TTL_SECONDS = 6 * 3600

SendOne = Callable[[dict[str, Any], str], None]


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def generate_vapid_keys() -> tuple[str, str]:
    """New key pair as (private, public) in the base64url form browsers and pywebpush expect."""
    key = ec.generate_private_key(ec.SECP256R1())
    private = key.private_numbers().private_value.to_bytes(32, "big")
    public = key.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    return _b64url(private), _b64url(public)


_SUBJECT_RE = re.compile(r"^(?:mailto:[^@\s]+@[\w-]+(?:\.[\w-]+)+|https://[\w-]+(?:\.[\w-]+)+)$")


def is_valid_vapid_subject(subject: str) -> bool:
    """Push services want a way to reach the sender: a mailto: address or the address of the
    site as `https://host`, without a path (the VAPID library refuses anything longer)."""
    return bool(_SUBJECT_RE.match(subject))


class WebPushSender:
    def __init__(self, private_key: str, subject: str, send_one: SendOne | None = None) -> None:
        if not is_valid_vapid_subject(subject):
            raise ValueError("VAPID subject must be mailto:<address> or https://<host> without a path")
        self._private_key = private_key
        self._subject = subject
        self._send_one = send_one or self._post
        self._session = requests.Session()
        # A push service never needs to redirect us; refusing redirects keeps requests on allowed hosts.
        self._session.max_redirects = 0

    def _post(self, subscription_info: dict[str, Any], payload: str) -> None:
        webpush(
            subscription_info=subscription_info,
            data=payload,
            vapid_private_key=self._private_key,
            vapid_claims={"sub": self._subject},
            ttl=TTL_SECONDS,
            timeout=15,
            requests_session=self._session,
        )

    async def send(self, messages: list[PushMessage]) -> SendReport:
        report = SendReport()
        for message in messages:
            subscription = message.subscription
            keys = subscription.keys or {}
            if not is_allowed_webpush_endpoint(subscription.token) or "p256dh" not in keys or "auth" not in keys:
                report.failed += 1
                report.gone.append(subscription.token)
                continue
            payload = json.dumps(
                {"title": message.title, "body": message.body, "data": message.data}, ensure_ascii=False
            )
            info = {"endpoint": subscription.token, "keys": {"p256dh": keys["p256dh"], "auth": keys["auth"]}}
            try:
                await asyncio.to_thread(self._send_one, info, payload)
                report.delivered += 1
            except WebPushException as exc:
                report.failed += 1
                status = getattr(exc.response, "status_code", None)
                if status in (404, 410):
                    report.gone.append(subscription.token)
                else:
                    logger.warning("push: web push failed with status %s", status)
            except (requests.RequestException, ValueError, TypeError) as exc:
                report.failed += 1
                logger.warning("push: web push failed: %s", type(exc).__name__)
        return report
