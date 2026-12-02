from __future__ import annotations

import time
from collections.abc import Callable

import httpx
import pytest
from helpers import make_schedule

from server.config import Settings
from server.http_client import PoliteFetcher, SourceBlocked, looks_like_bot_protection
from server.ingest import MAX_URLS_PER_POLL, poll_source
from server.parsers import kyiv_yasno
from server.parsers.base import SourceInfo, SourceParser
from server.storage import Storage

Handler = Callable[[httpx.Request], httpx.Response]


def _fetcher(handler: Handler, interval: float = 0.0, respect_robots: bool = True) -> PoliteFetcher:
    settings = Settings(min_host_interval=interval, respect_robots=respect_robots)
    return PoliteFetcher(settings, transport=httpx.MockTransport(handler))


def _site(pages: dict[str, httpx.Response], seen: list[httpx.Request] | None = None) -> Handler:
    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        return pages.get(request.url.path, httpx.Response(404))

    return handler


@pytest.mark.anyio
async def test_sends_honest_user_agent_and_reads_robots_once() -> None:
    seen: list[httpx.Request] = []
    pages = {"/robots.txt": httpx.Response(200, text=""), "/data": httpx.Response(200, text="ok")}
    fetcher = _fetcher(_site(pages, seen))
    first = await fetcher.get("https://example.org/data")
    await fetcher.get("https://example.org/data")
    await fetcher.aclose()

    assert first.status == 200 and first.content == b"ok"
    assert first.fetched_at.utcoffset() is not None
    assert [request.url.path for request in seen] == ["/robots.txt", "/data", "/data"]
    assert all("SvitloPlaner" in request.headers["User-Agent"] for request in seen)


@pytest.mark.anyio
async def test_robots_disallow_blocks_the_request() -> None:
    seen: list[httpx.Request] = []
    robots = httpx.Response(200, text="User-agent: *\nDisallow: /")
    fetcher = _fetcher(_site({"/robots.txt": robots, "/ua/shutdowns": httpx.Response(200, text="secret")}, seen))
    with pytest.raises(SourceBlocked, match="robots"):
        await fetcher.get("https://example.org/ua/shutdowns")
    await fetcher.aclose()
    assert [request.url.path for request in seen] == ["/robots.txt"]


@pytest.mark.anyio
async def test_robots_partial_disallow_and_missing_robots() -> None:
    robots = httpx.Response(200, text="User-agent: *\nDisallow: /private/")
    pages = {"/robots.txt": robots, "/api/x": httpx.Response(200, text="ok"), "/private/x": httpx.Response(200)}
    fetcher = _fetcher(_site(pages))
    assert (await fetcher.get("https://example.org/api/x")).status == 200
    with pytest.raises(SourceBlocked):
        await fetcher.get("https://example.org/private/x")
    await fetcher.aclose()

    no_robots = _fetcher(_site({"/api/x": httpx.Response(200, text="ok")}))
    assert (await no_robots.get("https://example.org/api/x")).status == 200
    await no_robots.aclose()


@pytest.mark.anyio
@pytest.mark.parametrize("status", [401, 403, 404, 410])
async def test_unavailable_robots_means_no_rules(status: int) -> None:
    """RFC 9309, 2.3.1.3: a 4xx answer for robots.txt means the file is unavailable."""
    fetcher = _fetcher(_site({"/robots.txt": httpx.Response(status), "/api/x": httpx.Response(200, text="ok")}))
    assert (await fetcher.get("https://example.org/api/x")).status == 200
    await fetcher.aclose()


@pytest.mark.anyio
async def test_unreachable_robots_means_disallow_all() -> None:
    """RFC 9309, 2.3.1.4: a 5xx answer or a network failure means complete disallow."""
    seen: list[httpx.Request] = []
    failing = _fetcher(_site({"/robots.txt": httpx.Response(503), "/api/x": httpx.Response(200, text="ok")}, seen))
    with pytest.raises(SourceBlocked, match="robots"):
        await failing.get("https://example.org/api/x")
    await failing.aclose()
    assert [request.url.path for request in seen] == ["/robots.txt"]

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            raise httpx.ConnectTimeout("timed out", request=request)
        return httpx.Response(200, text="ok")

    offline = _fetcher(handler)
    with pytest.raises(SourceBlocked, match="robots"):
        await offline.get("https://example.org/api/x")
    await offline.aclose()


@pytest.mark.anyio
async def test_protection_page_instead_of_robots_gives_no_rules_but_data_is_still_checked() -> None:
    stub = httpx.Response(200, content=b'<html><iframe src="/_Incapsula_Resource?x=1"></iframe></html>')
    open_api = _fetcher(_site({"/robots.txt": stub, "/api/x": httpx.Response(200, text='{"ok": true}')}))
    assert (await open_api.get("https://example.org/api/x")).status == 200
    await open_api.aclose()

    closed = _fetcher(_site({"/robots.txt": stub, "/page": stub}))
    with pytest.raises(SourceBlocked, match="bot protection"):
        await closed.get("https://example.org/page")
    await closed.aclose()


@pytest.mark.anyio
async def test_requests_to_one_host_are_spaced() -> None:
    times: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        times.append(time.monotonic())
        return httpx.Response(200, text="ok")

    fetcher = _fetcher(handler, interval=0.3, respect_robots=False)
    await fetcher.get("https://example.org/a")
    await fetcher.get("https://example.org/b")
    await fetcher.get("https://other.example.net/a")
    await fetcher.aclose()

    assert times[1] - times[0] >= 0.28
    # Another host does not wait for the first one.
    assert times[2] - times[1] < 0.25


@pytest.mark.anyio
@pytest.mark.parametrize("status", [401, 403, 429])
async def test_refusal_is_reported_as_blocked(status: int) -> None:
    fetcher = _fetcher(_site({"/data": httpx.Response(status)}), respect_robots=False)
    with pytest.raises(SourceBlocked, match=str(status)):
        await fetcher.get("https://example.org/data")
    await fetcher.aclose()


@pytest.mark.anyio
async def test_bot_protection_page_is_not_parsed() -> None:
    page = b'<html><script src="/_Incapsula_Resource?SWJIYLWA=719d34"></script></html>'
    fetcher = _fetcher(_site({"/data": httpx.Response(200, content=page)}), respect_robots=False)
    with pytest.raises(SourceBlocked, match="bot protection"):
        await fetcher.get("https://example.org/data")
    await fetcher.aclose()
    assert looks_like_bot_protection(b"<title>Just a moment...</title>")
    assert not looks_like_bot_protection(b'{"1.1": {"today": {}}}')


@pytest.mark.anyio
async def test_conditional_request_reuses_cached_body() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.headers.get("If-None-Match") == '"v1"':
            return httpx.Response(304)
        return httpx.Response(200, text="payload", headers={"ETag": '"v1"'})

    fetcher = _fetcher(handler, respect_robots=False)
    first = await fetcher.get("https://example.org/data")
    second = await fetcher.get("https://example.org/data")
    await fetcher.aclose()

    assert not first.not_modified
    assert second.not_modified and second.status == 304 and second.content == b"payload"
    assert "If-None-Match" not in seen[0].headers


@pytest.mark.anyio
async def test_server_error_is_raised() -> None:
    fetcher = _fetcher(_site({"/data": httpx.Response(503)}), respect_robots=False)
    with pytest.raises(httpx.HTTPStatusError):
        await fetcher.get("https://example.org/data")
    await fetcher.aclose()


# ---- poll_source: what ends up in the fetch log ----------------------------


@pytest.mark.anyio
async def test_poll_logs_block_parse_and_network_failures(storage: Storage) -> None:
    parser = kyiv_yasno.parser

    blocked = _fetcher(lambda request: httpx.Response(403), respect_robots=False)
    result = await poll_source(parser, blocked, storage)
    await blocked.aclose()
    assert not result.ok and result.error == "blocked: HTTP 403 from app.yasno.ua"

    broken = _fetcher(lambda request: httpx.Response(200, text="<html>maintenance</html>"), respect_robots=False)
    result = await poll_source(parser, broken, storage)
    await broken.aclose()
    assert not result.ok and (result.error or "").startswith("parse:")

    def offline(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out", request=request)

    down = _fetcher(offline, respect_robots=False)
    result = await poll_source(parser, down, storage)
    await down.aclose()
    assert result.error == "network: ConnectTimeout"

    failing = _fetcher(lambda request: httpx.Response(502), respect_robots=False)
    result = await poll_source(parser, failing, storage)
    await failing.aclose()
    assert result.error == "http: 502" and result.http_status == 502

    status = storage.source_status("kyiv_yasno")
    assert status["last_attempt_ok"] is False
    assert status["last_success_at"] is None
    assert storage.current_schedules("kyiv-city") == []


# ---- sources that need several requests per poll ---------------------------


class _PerQueueParser(SourceParser):
    """A source with one address per queue, like the Ivano-Frankivsk API."""

    info = SourceInfo(
        source_id="test_per_queue",
        region="kyiv-city",
        provider="dtek-kyiv",
        provider_name_uk="Тест",
        provider_name_en="Test",
        url="https://example.org/schedule?queue=1.1",
        public_url="https://example.org/",
        label_uk="Тест",
        label_en="Test",
    )

    def __init__(self, queues: list[str]) -> None:
        self._queues = queues

    def urls(self) -> list[str]:
        return [f"https://example.org/schedule?queue={queue}" for queue in self._queues]

    def parse(self, raw: bytes, fetched_at):
        queue, start, end = raw.decode().split()
        return [make_schedule([(start, end)], queue=queue, fetched_at=fetched_at)]


@pytest.mark.anyio
async def test_poll_reads_every_address_and_stores_all_queues(storage: Storage) -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        queue = request.url.params["queue"]
        seen.append(queue)
        return httpx.Response(200, text=f"{queue} 16:00 20:00")

    fetcher = _fetcher(handler, respect_robots=False)
    result = await poll_source(_PerQueueParser(["1.1", "1.2", "2.1"]), fetcher, storage)
    await fetcher.aclose()

    assert result.ok and result.schedules == 3 and len(result.events) == 3
    assert seen == ["1.1", "1.2", "2.1"]
    assert storage.known_queues("kyiv-city", "dtek-kyiv") == ["1.1", "1.2", "2.1"]


@pytest.mark.anyio
async def test_poll_stores_nothing_when_one_address_fails(storage: Storage) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.params["queue"] == "1.2":
            return httpx.Response(502)
        return httpx.Response(200, text=f"{request.url.params['queue']} 16:00 20:00")

    fetcher = _fetcher(handler, respect_robots=False)
    result = await poll_source(_PerQueueParser(["1.1", "1.2", "2.1"]), fetcher, storage)
    await fetcher.aclose()

    assert not result.ok and result.error == "http: 502"
    assert storage.current_schedules("kyiv-city") == []


@pytest.mark.anyio
async def test_poll_refuses_too_many_addresses(storage: Storage) -> None:
    fetcher = _fetcher(lambda request: httpx.Response(200, text="x"), respect_robots=False)
    queues = [f"{n}.1" for n in range(MAX_URLS_PER_POLL + 1)]
    result = await poll_source(_PerQueueParser(queues), fetcher, storage)
    await fetcher.aclose()
    assert not result.ok and (result.error or "").startswith("parse:")
