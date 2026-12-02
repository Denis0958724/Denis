"""Polite HTTP access to public sources.

Rules enforced here for every source:
- an honest User-Agent that names the project;
- at most one request per `min_host_interval` seconds to the same host;
- robots.txt is read once a day per host and respected;
- conditional requests (ETag / Last-Modified) so unchanged pages cost the site almost nothing;
- no retries in a loop, no attempts to pass bot protection: a blocked source is reported as blocked.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx

from server.config import KYIV_TZ, Settings

ROBOTS_TTL_SECONDS = 24 * 3600


class SourceBlocked(Exception):
    """The source refused automated access (robots.txt, 403, bot protection page)."""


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

    async def _wait_turn(self, host: str) -> None:
        last = self._host_last.get(host)
        if last is not None:
            pause = self._settings.min_host_interval - (time.monotonic() - last)
            if pause > 0:
                await asyncio.sleep(pause)

    async def _robots_for(self, scheme: str, host: str) -> RobotFileParser | None:
        cached = self._robots.get(host)
        if cached and time.monotonic() - cached[0] < ROBOTS_TTL_SECONDS:
            return cached[1]
        parser: RobotFileParser | None = None
        await self._wait_turn(host)
        try:
            response = await self._client.get(f"{scheme}://{host}/robots.txt")
            self._host_last[host] = time.monotonic()
            if response.status_code == 200 and response.text.strip():
                parser = RobotFileParser()
                parser.parse(response.text.splitlines())
            elif response.status_code in (401, 403):
                # Standard reading of the robots protocol: access to robots.txt denied means disallow all.
                parser = RobotFileParser()
                parser.parse(["User-agent: *", "Disallow: /"])
        except httpx.HTTPError:
            self._host_last[host] = time.monotonic()
            parser = None
        self._robots[host] = (time.monotonic(), parser)
        return parser

    async def get(self, url: str) -> FetchResult:
        parts = urlsplit(url)
        host = parts.netloc
        async with self._lock_for(host):
            if self._settings.respect_robots:
                robots = await self._robots_for(parts.scheme, host)
                if robots is not None and not robots.can_fetch(self._settings.user_agent, url):
                    raise SourceBlocked(f"robots.txt disallows {url}")

            await self._wait_turn(host)
            headers = dict(self._validators.get(url, {}))
            try:
                response = await self._client.get(url, headers=headers)
            finally:
                self._host_last[host] = time.monotonic()

        fetched_at = datetime.now(KYIV_TZ).replace(microsecond=0)

        if response.status_code == 304 and url in self._cached_body:
            return FetchResult(url, 304, self._cached_body[url], fetched_at, not_modified=True)
        if response.status_code in (401, 403, 429):
            raise SourceBlocked(f"HTTP {response.status_code} from {host}")
        response.raise_for_status()

        content = response.content
        if looks_like_bot_protection(content):
            raise SourceBlocked(f"bot protection page from {host}")

        validators: dict[str, str] = {}
        if etag := response.headers.get("ETag"):
            validators["If-None-Match"] = etag
        if modified := response.headers.get("Last-Modified"):
            validators["If-Modified-Since"] = modified
        if validators:
            self._validators[url] = validators
            self._cached_body[url] = content
        return FetchResult(url, response.status_code, content, fetched_at)
