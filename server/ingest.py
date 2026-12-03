"""Fetch a source, parse it, store new versions and report what changed."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import datetime

import httpx

from server.config import KYIV_TZ
from server.http_client import PoliteFetcher, SourceBlocked
from server.models import DaySchedule
from server.parsers.base import ParseError, SourceParser
from server.storage import ChangeEvent, Storage

logger = logging.getLogger(__name__)

# A source may ask for several addresses per poll, but not for an unlimited number.
MAX_URLS_PER_POLL = 24


@dataclass
class PollResult:
    source_id: str
    ok: bool
    http_status: int | None = None
    error: str | None = None
    schedules: int = 0
    events: list[ChangeEvent] = field(default_factory=list)
    not_modified: bool = False


def store_schedules(schedules: list[DaySchedule], fetched_at: datetime, storage: Storage) -> list[ChangeEvent]:
    events: list[ChangeEvent] = []
    for schedule in schedules:
        event = storage.save_schedule(schedule, now=fetched_at)
        if event is not None:
            events.append(event)
    return events


def ingest(parser: SourceParser, raw: bytes, fetched_at: datetime, storage: Storage) -> tuple[int, list[ChangeEvent]]:
    """Parse raw content of a one-address source and store it. Returns (schedules, change events)."""
    schedules = parser.parse(raw, fetched_at)
    return len(schedules), store_schedules(schedules, fetched_at, storage)


async def poll_source(parser: SourceParser, fetcher: PoliteFetcher, storage: Storage) -> PollResult:
    source_id = parser.info.source_id
    started_at = datetime.now(KYIV_TZ).replace(microsecond=0)
    started = time.monotonic()
    result = PollResult(source_id=source_id, ok=False)
    try:
        urls = parser.urls()
        if not urls or len(urls) > MAX_URLS_PER_POLL:
            raise ParseError(f"{source_id}: a poll must have 1 to {MAX_URLS_PER_POLL} addresses, got {len(urls)}")
        responses: list[tuple[str, bytes]] = []
        fetched_at = started_at
        not_modified = True
        for url in urls:
            fetched = await fetcher.get(url)
            result.http_status = fetched.status
            not_modified = not_modified and fetched.not_modified
            fetched_at = fetched.fetched_at
            responses.append((url, fetched.content))
        extra_urls = parser.follow_up_urls(responses)
        if extra_urls:
            if len(responses) + len(extra_urls) > MAX_URLS_PER_POLL:
                raise ParseError(
                    f"{source_id}: total poll URLs {len(responses) + len(extra_urls)} exceeds {MAX_URLS_PER_POLL}"
                )
            for url in extra_urls:
                fetched = await fetcher.get(url)
                result.http_status = fetched.status
                not_modified = not_modified and fetched.not_modified
                fetched_at = fetched.fetched_at
                responses.append((url, fetched.content))
        result.not_modified = not_modified
        schedules = parser.parse_many(responses, fetched_at)
        result.schedules = len(schedules)
        result.events = store_schedules(schedules, fetched_at, storage)
        result.ok = True
    except SourceBlocked as exc:
        result.error = f"blocked: {exc}"
    except ParseError as exc:
        result.error = f"parse: {exc}"
    except httpx.HTTPStatusError as exc:
        result.http_status = exc.response.status_code
        result.error = f"http: {exc.response.status_code}"
    except httpx.HTTPError as exc:
        result.error = f"network: {type(exc).__name__}"

    duration_ms = int((time.monotonic() - started) * 1000)
    storage.log_fetch(
        source_id,
        started_at,
        ok=result.ok,
        http_status=result.http_status,
        error=result.error,
        schedules=result.schedules,
        changes=len(result.events),
        duration_ms=duration_ms,
    )
    if result.ok:
        logger.info("%s: %s schedules, %s changes, %s ms", source_id, result.schedules, len(result.events), duration_ms)
    else:
        logger.warning("%s: failed: %s", source_id, result.error)
    return result
