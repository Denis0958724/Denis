"""Fetch a source, parse it, store new versions and report what changed."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import datetime

import httpx

from server.config import KYIV_TZ
from server.http_client import PoliteFetcher, SourceBlocked
from server.parsers.base import ParseError, SourceParser
from server.storage import ChangeEvent, Storage

logger = logging.getLogger(__name__)


@dataclass
class PollResult:
    source_id: str
    ok: bool
    http_status: int | None = None
    error: str | None = None
    schedules: int = 0
    events: list[ChangeEvent] = field(default_factory=list)
    not_modified: bool = False


def ingest(parser: SourceParser, raw: bytes, fetched_at: datetime, storage: Storage) -> tuple[int, list[ChangeEvent]]:
    """Parse raw source content and store it. Returns (number of schedules, change events)."""
    schedules = parser.parse(raw, fetched_at)
    events: list[ChangeEvent] = []
    for schedule in schedules:
        event = storage.save_schedule(schedule, now=fetched_at)
        if event is not None:
            events.append(event)
    return len(schedules), events


async def poll_source(parser: SourceParser, fetcher: PoliteFetcher, storage: Storage) -> PollResult:
    source_id = parser.info.source_id
    started_at = datetime.now(KYIV_TZ).replace(microsecond=0)
    started = time.monotonic()
    result = PollResult(source_id=source_id, ok=False)
    try:
        fetched = await fetcher.get(parser.info.url)
        result.http_status = fetched.status
        result.not_modified = fetched.not_modified
        result.schedules, result.events = ingest(parser, fetched.content, fetched.fetched_at, storage)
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
