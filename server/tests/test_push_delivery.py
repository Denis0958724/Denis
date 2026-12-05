from __future__ import annotations

import base64
import json
import os
from collections.abc import Iterator
from datetime import date
from typing import Any

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient
from helpers import kyiv, make_schedule
from pywebpush import WebPushException

from server.cli import vapid_init
from server.config import Settings, read_env_file
from server.main import create_app
from server.push import PushMessage, RecordingSender, RoutingSender, notify_changes
from server.push.expo import EXPO_PUSH_URL, ExpoPushSender
from server.push.targets import is_allowed_webpush_endpoint, is_expo_token
from server.push.webpush import TTL_SECONDS, WebPushSender, generate_vapid_keys, is_valid_vapid_subject
from server.ratelimit import SlidingWindowLimiter
from server.storage import Storage, Subscription

TODAY = date(2026, 12, 5)
NOW = kyiv(2026, 12, 5, 13, 40)
FCM = "https://fcm.googleapis.com/fcm/send/abcdef0123456789"


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _browser_keys() -> dict[str, str]:
    """Keys a real browser would generate for a push subscription."""
    key = ec.generate_private_key(ec.SECP256R1())
    point = key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return {"p256dh": _b64url(point), "auth": _b64url(os.urandom(16))}


def _subscription(kind: str, token: str, keys: dict[str, str] | None = None, number: int = 1) -> Subscription:
    return Subscription(number, kind, token, keys, "kyiv-city", "dtek-kyiv", "3.1", "uk")


def _message(subscription: Subscription) -> PushMessage:
    data = {"type": "schedule_changed", "region": "kyiv-city", "queue": "3.1", "date": "2026-12-05"}
    return PushMessage(subscription, "Графік змінено", "Графік на сьогодні для черги 3.1 змінено.", data)


# ---- addresses ------------------------------------------------------------


@pytest.mark.parametrize(
    "endpoint",
    [
        FCM,
        "https://updates.push.services.mozilla.com/wpush/v2/gAAAAAB",
        "https://web.push.apple.com/QOtG1p",
        "https://wns2-par02p.notify.windows.com/w/?token=AwYAAAC",
        "https://api.push.apple.com/3/device/abc",
    ],
)
def test_known_push_services_are_accepted(endpoint: str) -> None:
    assert is_allowed_webpush_endpoint(endpoint)


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://fcm.googleapis.com/fcm/send/abc",
        "https://127.0.0.1/fcm/send/abc",
        "https://localhost/hook",
        "https://169.254.169.254/latest/meta-data/",
        "https://[::1]/hook",
        "https://10.0.0.5:8443/internal",
        "https://example.org/collect",
        "https://fcm.googleapis.com.evil.example/fcm/send/abc",
        "https://evilfcm.googleapis.com/fcm/send/abc",
        "https://notify.windows.com.evil.example/w",
        "https://user:secret@fcm.googleapis.com/fcm/send/abc",
        "https://fcm.googleapis.com:8443/fcm/send/abc",
        "https://fcm.googleapis.com:notaport/x",
        "ftp://fcm.googleapis.com/x",
        "",
    ],
)
def test_other_addresses_are_refused(endpoint: str) -> None:
    assert not is_allowed_webpush_endpoint(endpoint)


def test_expo_token_format() -> None:
    assert is_expo_token("ExponentPushToken[xxxxxxxxxxxxxxxxxxxxxx]")
    assert is_expo_token("ExpoPushToken[AbC_123-xyz]")
    assert not is_expo_token("https://example.org/hook")
    assert not is_expo_token("ExponentPushToken[]")
    assert not is_expo_token("ExponentPushToken[abc def ghi]")


# ---- Expo ------------------------------------------------------------------


@pytest.mark.anyio
async def test_expo_sender_reads_tickets_and_reports_dead_tokens() -> None:
    seen: list[Any] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        assert str(request.url) == EXPO_PUSH_URL
        tickets = [
            {"status": "ok", "id": "ticket-1"},
            {"status": "error", "message": "not registered", "details": {"error": "DeviceNotRegistered"}},
            {"status": "error", "message": "too big", "details": {"error": "MessageTooBig"}},
        ]
        return httpx.Response(200, json={"data": tickets})

    sender = ExpoPushSender(httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    tokens = ["ExponentPushToken[aaaaaaaa]", "ExponentPushToken[bbbbbbbb]", "ExponentPushToken[cccccccc]"]
    report = await sender.send([_message(_subscription("expo", token, number=i)) for i, token in enumerate(tokens)])

    assert (report.delivered, report.failed) == (1, 2)
    assert report.gone == ["ExponentPushToken[bbbbbbbb]"]
    assert [item["to"] for item in seen[0]] == tokens
    assert seen[0][0]["title"] == "Графік змінено"
    assert seen[0][0]["data"]["type"] == "schedule_changed"


@pytest.mark.anyio
@pytest.mark.parametrize(
    "response",
    [httpx.Response(500), httpx.Response(200, text="not json"), httpx.Response(200, json={"data": []})],
)
async def test_expo_sender_counts_failures_and_keeps_tokens(response: httpx.Response) -> None:
    sender = ExpoPushSender(httpx.AsyncClient(transport=httpx.MockTransport(lambda request: response)))
    report = await sender.send([_message(_subscription("expo", "ExponentPushToken[aaaaaaaa]"))])
    assert (report.delivered, report.failed, report.gone) == (0, 1, [])


# ---- Web Push --------------------------------------------------------------


class _FakeResponse:
    def __init__(self, status_code: int) -> None:
        self.status_code = status_code
        self.text = ""
        self.reason = ""
        self.headers: dict[str, str] = {}


class _FakeSession:
    """Stands in for requests.Session: records what would go to the push service."""

    def __init__(self, status_code: int = 201) -> None:
        self.status_code = status_code
        self.calls: list[dict[str, Any]] = []

    def post(self, endpoint: str, data: bytes = b"", headers: dict[str, Any] | None = None, **kwargs: Any):
        self.calls.append({"endpoint": endpoint, "data": data, "headers": dict(headers or {})})
        return _FakeResponse(self.status_code)


@pytest.mark.anyio
async def test_web_push_encrypts_and_signs_for_real() -> None:
    """The real pywebpush code path runs; only the network call is replaced."""
    private, public = generate_vapid_keys()
    sender = WebPushSender(private, "https://svitlo.example.org")
    session = _FakeSession(201)
    sender._session = session  # type: ignore[assignment]

    message = _message(_subscription("webpush", FCM, _browser_keys()))
    report = await sender.send([message])

    assert (report.delivered, report.failed, report.gone) == (1, 0, [])
    call = session.calls[0]
    assert call["endpoint"] == FCM
    headers = {key.lower(): str(value) for key, value in call["headers"].items()}
    assert headers["content-encoding"] == "aes128gcm"
    assert headers["ttl"] == str(TTL_SECONDS)
    assert headers["authorization"].startswith("vapid t=")
    assert f"k={public}" in headers["authorization"]
    # The body is encrypted: the readable text must not be in it.
    assert isinstance(call["data"], bytes) and len(call["data"]) > 60
    assert "Графік".encode() not in call["data"]
    assert b"schedule_changed" not in call["data"]


@pytest.mark.anyio
@pytest.mark.parametrize(("status", "gone"), [(410, True), (404, True), (500, False), (429, False)])
async def test_web_push_removes_only_expired_subscriptions(status: int, gone: bool) -> None:
    private, _ = generate_vapid_keys()
    sender = WebPushSender(private, "https://svitlo.example.org")
    sender._session = _FakeSession(status)  # type: ignore[assignment]
    report = await sender.send([_message(_subscription("webpush", FCM, _browser_keys()))])
    assert (report.delivered, report.failed) == (0, 1)
    assert report.gone == ([FCM] if gone else [])


@pytest.mark.anyio
async def test_web_push_payload_and_refusal_of_foreign_endpoint() -> None:
    sent: list[tuple[dict[str, Any], str]] = []
    sender = WebPushSender(
        "unused", "mailto:team@example.org", send_one=lambda info, payload: sent.append((info, payload))
    )
    keys = _browser_keys()
    good = _message(_subscription("webpush", FCM, keys))
    foreign = _message(_subscription("webpush", "https://10.0.0.5/internal", keys, number=2))
    no_keys = _message(_subscription("webpush", "https://web.push.apple.com/abc", None, number=3))

    report = await sender.send([good, foreign, no_keys])

    assert (report.delivered, report.failed) == (1, 2)
    assert report.gone == ["https://10.0.0.5/internal", "https://web.push.apple.com/abc"]
    assert len(sent) == 1
    info, payload = sent[0]
    assert info == {"endpoint": FCM, "keys": keys}
    body = json.loads(payload)
    assert body["title"] == "Графік змінено"
    assert body["data"]["type"] == "schedule_changed"


@pytest.mark.anyio
async def test_web_push_other_errors_do_not_stop_the_batch() -> None:
    def flaky(info: dict[str, Any], payload: str) -> None:
        if info["endpoint"].endswith("first"):
            raise WebPushException("boom", response=_FakeResponse(502))

    sender = WebPushSender("unused", "mailto:team@example.org", send_one=flaky)
    keys = _browser_keys()
    report = await sender.send(
        [
            _message(_subscription("webpush", "https://fcm.googleapis.com/fcm/send/first", keys)),
            _message(_subscription("webpush", "https://fcm.googleapis.com/fcm/send/second", keys, number=2)),
        ]
    )
    assert (report.delivered, report.failed, report.gone) == (1, 1, [])


@pytest.mark.parametrize(
    "subject",
    ["svitlo-planer", "https://github.com/someone/svitlo-planer", "http://svitlo.example.org", "mailto:nobody", ""],
)
def test_vapid_subject_must_be_contact_address(subject: str) -> None:
    assert not is_valid_vapid_subject(subject)
    with pytest.raises(ValueError, match="subject"):
        WebPushSender("key", subject)


def test_vapid_subject_accepts_site_or_mail() -> None:
    assert is_valid_vapid_subject("https://svitlo.example.org")
    assert is_valid_vapid_subject("mailto:team@example.org")


# ---- routing and clean-up ---------------------------------------------------


@pytest.mark.anyio
async def test_routing_by_kind_and_missing_sender() -> None:
    expo, web = RecordingSender(), RecordingSender()
    messages = [
        _message(_subscription("expo", "ExponentPushToken[aaaaaaaa]")),
        _message(_subscription("webpush", FCM, _browser_keys(), number=2)),
    ]
    report = await RoutingSender({"expo": expo, "webpush": web}).send(messages)
    assert report.delivered == 2
    assert [m.subscription.kind for m in expo.sent] == ["expo"]
    assert [m.subscription.kind for m in web.sent] == ["webpush"]

    only_expo = await RoutingSender({"expo": RecordingSender()}).send(messages)
    assert (only_expo.delivered, only_expo.failed) == (1, 1)


@pytest.mark.anyio
async def test_expired_subscriptions_are_deleted_after_sending(storage: Storage) -> None:
    storage.upsert_subscription("expo", "ExponentPushToken[aaaaaaaa]", "kyiv-city", "dtek-kyiv", "3.1")
    storage.upsert_subscription("expo", "ExponentPushToken[bbbbbbbb]", "kyiv-city", "dtek-kyiv", "3.1")
    storage.save_schedule(make_schedule([("18:00", "22:00")]), now=kyiv(2026, 12, 5, 9))
    event = storage.save_schedule(make_schedule([("16:00", "20:00")]), now=NOW)
    assert event is not None

    def handler(request: httpx.Request) -> httpx.Response:
        tickets = [
            {"status": "ok"},
            {"status": "error", "details": {"error": "DeviceNotRegistered"}},
        ]
        return httpx.Response(200, json={"data": tickets})

    sender = ExpoPushSender(httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    report = await notify_changes([event], storage, sender, now=NOW)

    assert (report.delivered, report.failed) == (1, 1)
    left = [s.token for s in storage.subscriptions_for("kyiv-city", "dtek-kyiv", "3.1")]
    assert left == ["ExponentPushToken[aaaaaaaa]"]


# ---- API limits -------------------------------------------------------------


def _client(storage: Storage, **settings: Any) -> Iterator[TestClient]:
    app = create_app(Settings(scheduler_enabled=False, **settings), storage=storage)
    with TestClient(app) as client:
        yield client


def _expo_body(number: int) -> dict[str, Any]:
    return {"kind": "expo", "token": f"ExponentPushToken[device{number:04d}]", "region": "kyiv-city", "queue": "3.1"}


def test_subscribe_refuses_foreign_endpoint_and_bad_token(storage: Storage) -> None:
    client = next(_client(storage))
    for endpoint in ("https://169.254.169.254/latest/meta-data/", "https://example.org/collect"):
        body = {
            "kind": "webpush",
            "subscription": {"endpoint": endpoint, "keys": _browser_keys()},
            "region": "kyiv-city",
            "queue": "3.1",
        }
        response = client.post("/v1/push/subscribe", json=body)
        assert response.status_code == 422, endpoint
        assert response.json()["error"]["code"] == "invalid_request"

    bad_token = {"kind": "expo", "token": "https://example.org/hook", "region": "kyiv-city", "queue": "3.1"}
    assert client.post("/v1/push/subscribe", json=bad_token).status_code == 422
    assert storage.count_subscriptions() == 0


def test_subscribe_rate_limit_per_client(storage: Storage) -> None:
    client = next(_client(storage, subscribe_limit=3, subscribe_window_seconds=600))
    codes = [client.post("/v1/push/subscribe", json=_expo_body(i)).status_code for i in range(5)]
    assert codes == [204, 204, 204, 429, 429]
    refused = client.post("/v1/push/subscribe", json=_expo_body(9))
    assert refused.json()["error"]["code"] == "too_many_requests"
    assert storage.count_subscriptions() == 3


def test_subscription_table_has_a_ceiling(storage: Storage) -> None:
    client = next(_client(storage, max_subscriptions=2))
    assert client.post("/v1/push/subscribe", json=_expo_body(1)).status_code == 204
    assert client.post("/v1/push/subscribe", json=_expo_body(2)).status_code == 204
    full = client.post("/v1/push/subscribe", json=_expo_body(3))
    assert full.status_code == 503
    assert full.json()["error"]["code"] == "subscriptions_full"
    # A device that is already subscribed can still change its queue.
    moved = {**_expo_body(1), "queue": "5.1"}
    assert client.post("/v1/push/subscribe", json=moved).status_code == 204
    assert storage.count_subscriptions() == 2


def test_vapid_key_endpoint(storage: Storage) -> None:
    # Explicit empty keys: the behaviour must not depend on whether the machine has a local .env with
    # VAPID credentials (T-116 adds one for the web-push demo; a clean checkout has none). T-118.
    off = next(_client(storage, vapid_private_key=None, vapid_public_key=None, vapid_subject=None))
    response = off.get("/v1/push/vapid-key")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "web_push_not_configured"

    private, public = generate_vapid_keys()
    on = next(
        _client(storage, vapid_private_key=private, vapid_public_key=public, vapid_subject="https://svitlo.example.org")
    )
    body = on.get("/v1/push/vapid-key").json()
    assert body["public_key"] == public
    assert private not in json.dumps(body)


def test_private_key_is_not_in_settings_repr() -> None:
    private, public = generate_vapid_keys()
    settings = Settings(vapid_private_key=private, vapid_public_key=public, vapid_subject="https://svitlo.example.org")
    assert private not in repr(settings)
    assert settings.web_push_ready
    assert not Settings(vapid_private_key=private, vapid_public_key=None, vapid_subject=None).web_push_ready


# ---- .env and keys ----------------------------------------------------------


def test_read_env_file(tmp_path) -> None:
    path = tmp_path / ".env"
    path.write_text(
        "# comment\nANTHROPIC_API_KEY=abc123\n\nexport QUOTED=\"with space\"\nEMPTY=\nBROKEN LINE\nURL=https://a.example/?x=1\n",
        encoding="utf-8",
    )
    assert read_env_file(path) == {
        "ANTHROPIC_API_KEY": "abc123",
        "QUOTED": "with space",
        "EMPTY": "",
        "URL": "https://a.example/?x=1",
    }
    assert read_env_file(tmp_path / "missing.env") == {}


def test_vapid_init_appends_once_and_keeps_other_secrets(tmp_path, capsys) -> None:
    path = tmp_path / ".env"
    path.write_text("ANTHROPIC_API_KEY=keep-me", encoding="utf-8")

    public = vapid_init(path)
    values = read_env_file(path)
    assert values["ANTHROPIC_API_KEY"] == "keep-me"
    assert values["VAPID_PUBLIC_KEY"] == public
    assert len(base64.urlsafe_b64decode(public + "=")) == 65
    assert len(base64.urlsafe_b64decode(values["VAPID_PRIVATE_KEY"] + "=")) == 32
    assert values["VAPID_PRIVATE_KEY"] not in capsys.readouterr().out

    before = path.read_text(encoding="utf-8")
    assert vapid_init(path) == public
    assert path.read_text(encoding="utf-8") == before


def test_generated_keys_work_with_the_sender() -> None:
    private, public = generate_vapid_keys()
    assert private != public
    WebPushSender(private, "mailto:team@example.org")


# ---- rate limiter -----------------------------------------------------------


def test_sliding_window_limiter() -> None:
    limiter = SlidingWindowLimiter(limit=2, window_seconds=10)
    assert limiter.allow("a", now=0.0)
    assert limiter.allow("a", now=1.0)
    assert not limiter.allow("a", now=2.0)
    assert limiter.allow("b", now=2.0)
    assert limiter.allow("a", now=10.5)
    assert not limiter.allow("a", now=10.9)


def test_limiter_forgets_idle_clients() -> None:
    limiter = SlidingWindowLimiter(limit=1, window_seconds=10, max_clients=3)
    for index in range(5):
        assert limiter.allow(f"client-{index}", now=0.0)
    assert limiter.allow("late", now=100.0)
    assert len(limiter._hits) <= 2
