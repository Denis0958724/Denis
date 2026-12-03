"""Background polling of all sources with APScheduler."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from server.config import KYIV_TZ
from server.http_client import PoliteFetcher
from server.ingest import poll_source
from server.outage.channels import ChannelMonitor
from server.outage.router import OutageService
from server.parsers import ALL_PARSERS
from server.parsers.base import SourceParser
from server.push import PushSender, notify_changes
from server.storage import Storage

logger = logging.getLogger(__name__)

OUTAGE_CHANNEL_POLL_MINUTES = 5


async def poll_and_notify(
    parser: SourceParser, fetcher: PoliteFetcher, storage: Storage, sender: PushSender
) -> None:
    result = await poll_source(parser, fetcher, storage)
    if result.events:
        report = await notify_changes(result.events, storage, sender)
        logger.info(
            "%s: push delivered %s, failed %s, expired %s",
            parser.info.source_id,
            report.delivered,
            report.failed,
            len(report.gone),
        )


async def poll_outage_channels(monitor: ChannelMonitor) -> None:
    added = await monitor.poll_all()
    if added:
        logger.info("outage channels: %s new signal(s) saved", added)


def build_scheduler(
    fetcher: PoliteFetcher,
    storage: Storage,
    sender: PushSender,
    outage_service: OutageService | None = None,
) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone=KYIV_TZ)
    start = datetime.now(KYIV_TZ)
    for index, parser in enumerate(ALL_PARSERS):
        scheduler.add_job(
            poll_and_notify,
            "interval",
            minutes=parser.info.poll_minutes,
            jitter=20,
            # Stagger the first runs so that sources on the same host do not queue up at start.
            next_run_time=start + timedelta(seconds=2 + index * 7),
            args=[parser, fetcher, storage, sender],
            id=f"poll:{parser.info.source_id}",
            max_instances=1,
            coalesce=True,
            misfire_grace_time=120,
        )
    if outage_service is not None:
        monitor = ChannelMonitor(fetcher, outage_service.store)
        scheduler.add_job(
            poll_outage_channels,
            "interval",
            minutes=OUTAGE_CHANNEL_POLL_MINUTES,
            jitter=15,
            next_run_time=start + timedelta(seconds=10),
            args=[monitor],
            id="poll:outage_channels",
            max_instances=1,
            coalesce=True,
            misfire_grace_time=120,
        )
    return scheduler
