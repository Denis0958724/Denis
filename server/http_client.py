"""Polite HTTP access to public sources.

Rules enforced here for every source:
- an honest User-Agent that names the project;
- at most one request per `min_host_interval` seconds to the same host;
- robots.txt is read once a day per host and respected, with the unavailable and unreachable
  cases handled as RFC 9309 says;
- conditional requests (ETag / Last-Modified) so unchanged pages cost the site almost nothing;
- no retries in a loop, no attempts to pass bot protection: a blocked source is reported as blocked.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx

from server.config import KYIV_TZ, Settings

ROBOTS_TTL_SECONDS = 24 * 3600
ROBOTS_RETRY_SECONDS = 15 * 60

logger = logging.getLogger(__name__)


def _disallow_all() -> RobotFileParser:
    parser = RobotFileParser()
    parser.parse(["User-agent: *", "Disallow: /"])
    return parser


class SourceBlocked(Exception):
    """The source refused automated access (robots.txt, 403, bot protection page)."""


class SourceBusy(Exception):
    """The polite pause for this host is longer than the caller can wait."""


@dataclass(frozen=True)
class FetchResult:
    url: str
    status: int
    content: bytes
    fetched_at: datetime
    not_modified: bool = False


_BOT_PROTECTION_MARKERS = (
    b"_Incapsula_Resource",
    b"Incapsula incident ID",
    b"cf-challenge",
    b"Just a moment...",
    b"challenge-platform",
    b"g-recaptcha",
)


def looks_like_bot_protection(content: bytes) -> bool:
    head = content[:20000]
    return any(marker in head for marker in _BOT_PROTECTION_MARKERS)


class PoliteFetcher:
    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._settings = settings
        self._client = httpx.AsyncClient(
            headers={"User-Agent": settings.user_agent, "Accept-Language": "uk,en;q=0.8"},
            timeout=settings.http_timeout,
            follow_redirects=True,
            transport=transport,
        )
        self._host_locks: dict[str, asyncio.Lock] = {}
        self._host_last: dict[str, float] = {}
        self._host_waiting: dict[str, int] = {}
        self._robots: dict[str, tuple[float, RobotFileParser | None]] = {}
        self._validators: dict[str, dict[str, str]] = {}
        self._cached_body: dict[str, bytes] = {}

    async def aclose(self) -> None:
        await self._client.aclose()

    def _lock_for(self, host: str) -> asyncio.Lock:
        lock = self._host_locks.get(host)
        if lock is None:
            lock = asyncio.Lock()
            self._host_locks[host] = lock
        return lock

    def _expected_wait(self, host: str) -> float:
        """Rough time until a new request to this host could be sent: the current pause plus
        one full pause for every request already standing in the queue."""
        interval = self._settings.min_host_interval
        last = self._host_last.get(host)
        pause = max(0.0, interval - (time.monotonic() - last)) if last is not None else 0.0
        return pause + self._host_waiting.get(host, 0) * interval

    async def _wait_turn(self, host: str) -> None:
        last = self._host_last.get(host)
        if last is not None:
            pause = self._settings.min_host_interval - (time.monotonic() - last)
            if pause > 0:
                await asyncio.sleep(pause)

    async def _robots_for(self, scheme: str, host: str) -> RobotFileParser | None:
        """Rules of a host by RFC 9309. None means "no rules".

        - 2xx with a robots file: its rules apply.
        - 4xx: the file is unavailable, there are no rules.
        - 5xx or a network error: the file is unreachable, everything is disallowed until
          it can be read (checked again after ROBOTS_RETRY_SECONDS).
        - 2xx with a bot protection page instead of a robots file: there is nothing to parse,
          so there are no rules; this is logged, and the data request still fails with
          SourceBlocked if the data itself is behind the protection.
        """
        cached = self._robots.get(host)
        if cached and time.monotonic() < cached[0]:
            return cached[1]
        parser: RobotFileParser | None = None
        ttl = ROBOTS_TTL_SECONDS
        await self._wait_turn(host)
        try:
            response = await self._client.get(f"{scheme}://{host}/robots.txt")
            if 200 <= response.status_code < 300:
                if looks_like_bot_protection(response.content):
                    logger.warning("robots.txt of %s is a bot protection page, no rules could be read", host)
                elif response.text.strip():
                    parser = RobotFileParser()
                    parser.parse(response.text.splitlines())
            elif response.status_code >= 500:
                parser = _disallow_all()
                ttl = ROBOTS_RETRY_SECONDS
        except httpx.HTTPError:
            parser = _disallow_all()
            ttl = ROBOTS_RETRY_SECONDS
        finally:
            self._host_last[host] = time.monotonic()
        self._robots[host] = (time.monotonic() + ttl, parser)
        return parser

    async def _send(self, url: str, scheme: str, host: str, conditional: bool) -> httpx.Response:
        async with self._lock_for(host):
            if self._settings.respect_robots:
                robots = await self._robots_for(scheme, host)
                if robots is not None and not robots.can_fetch(self._settings.user_agent, url):
                    raise SourceBlocked(f"robots.txt disallows {urlsplit(url).path} on {host}")

            await self._wait_turn(host)
            headers = dict(self._validators.get(url, {})) if conditional else {}
            try:
                return await self._client.get(url, headers=headers)
            finally:
                self._host_last[host] = time.monotonic()

    async def get(self, url: str, *, conditional: bool = True, max_wait: float | None = None) -> FetchResult:
        """One polite GET.

        `conditional=False` keeps nothing about the request in memory (no validators, no body):
        used for lookups whose address contains what a person typed.
        `max_wait` is how long the caller is ready to stand in the queue for this host. The pause
        between requests is never shortened: if the queue is longer, the call fails at once
        with SourceBusy and nothing is sent.
        """
        parts = urlsplit(url)
        host = parts.netloc
        if max_wait is not None and self._expected_wait(host) > max_wait:
            raise SourceBusy(f"{host} is busy")
        self._host_waiting[host] = self._host_waiting.get(host, 0) + 1
        try:
            response = await self._send(url, parts.scheme, host, conditional)
        finally:
            self._host_waiting[host] -= 1

        fetched_at = datetime.now(KYIV_TZ).replace(microsecond=0)

        if response.status_code == 304 and url in self._cached_body:
            return FetchResult(url, 304, self._cached_body[url], fetched_at, not_modified=True)
        if response.status_code in (401, 403, 429):
            raise SourceBlocked(f"HTTP {response.status_code} from {host}")
        response.raise_for_status()

        content = response.content
        if looks_like_bot_protection(content):
            raise SourceBlocked(f"bot protection page from {host}")

        if not conditional:
            return FetchResult(url, response.status_code, content, fetched_at)

        validators: dict[str, str] = {}
        if etag := response.headers.get("ETag"):
            validators["If-None-Match"] = etag
        if modified := response.headers.get("Last-Modified"):
            validators["If-Modified-Since"] = modified
        if validators:
            self._validators[url] = validators
            self._cached_body[url] = content
        return FetchResult(url, response.status_code, content, fetched_at)
