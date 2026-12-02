"""Deterministic outage status aggregation from schedules, channels, crowd reports, and alerts."""

from __future__ import annotations

from datetime import datetime

from server.config import KYIV_TZ
from server.models import DaySchedule, ScheduleStatus
from server.outage.models import OutageSourceOut, OutageState, OutageStatusResponse, RiskLevel
from server.outage.reports import ChannelSignal, CrowdSummary

CONFIRM_REPORT_THRESHOLD = 5
SUSPECT_REPORT_THRESHOLD = 3


def _signal_applies_to_queue(signal: ChannelSignal, queue: str) -> bool:
    return not signal.queues or queue in signal.queues


def evaluate_outage_status(
    *,
    region: str,
    queue: str,
    now: datetime,
    today_schedule: DaySchedule | None = None,
    channel_signals: list[ChannelSignal] | None = None,
    crowd: CrowdSummary | None = None,
    alert_active: bool = False,
    alert_observed_at: datetime | None = None,
    confirm_threshold: int = CONFIRM_REPORT_THRESHOLD,
    suspect_threshold: int = SUSPECT_REPORT_THRESHOLD,
) -> OutageStatusResponse:
    """Combine all available signals into a single honest OutageStatusResponse."""
    ts = now.astimezone(KYIV_TZ).replace(microsecond=0)
    sources: list[OutageSourceOut] = []
    confirmed_since: list[datetime] = []
    suspected_since: list[datetime] = []
    elevated_reason = False

    # 1. Official schedule status == emergency for today.
    if today_schedule is not None and today_schedule.status == ScheduleStatus.emergency:
        observed = today_schedule.fetched_at
        confirmed_since.append(observed)
        sources.append(
            OutageSourceOut(
                kind="schedule_emergency",
                label_uk="Графік оператора: екстрені відключення",
                label_en="Operator schedule: emergency shutdowns",
                observed_at=observed,
                url=today_schedule.source_url,
            )
        )

    # 2. Official Telegram channel emergency signals not superseded by a newer restoration.
    relevant = [
        sig
        for sig in (channel_signals or [])
        if sig.region == region and _signal_applies_to_queue(sig, queue)
    ]
    relevant.sort(key=lambda s: s.published_at)

    latest_emergency: ChannelSignal | None = None
    latest_restoration_at: datetime | None = None
    has_recent_change = False

    for sig in relevant:
        if sig.signal_type == "emergency_outage":
            latest_emergency = sig
        elif sig.signal_type == "restoration":
            latest_restoration_at = sig.published_at
        elif sig.signal_type == "schedule_change":
            has_recent_change = True

    if latest_emergency is not None and (
        latest_restoration_at is None or latest_emergency.published_at > latest_restoration_at
    ):
        confirmed_since.append(latest_emergency.published_at)
        sources.append(
            OutageSourceOut(
                kind="official_channel",
                label_uk=latest_emergency.label_uk,
                label_en=latest_emergency.label_en,
                observed_at=latest_emergency.published_at,
                url=latest_emergency.url,
            )
        )
    elif has_recent_change:
        elevated_reason = True

    # 3. Aggregated pseudonymous user reports within the 10-minute window.
    if crowd is not None and crowd.off_devices > crowd.on_devices:
        observed = crowd.earliest_off_at or crowd.latest_report_at or ts
        if crowd.off_devices >= confirm_threshold:
            confirmed_since.append(observed)
            sources.append(
                OutageSourceOut(
                    kind="user_reports",
                    label_uk=f"Повідомлення користувачів черги {queue}: {crowd.off_devices} за 10 хв",
                    label_en=f"User reports in queue {queue}: {crowd.off_devices} in 10 min",
                    observed_at=observed,
                )
            )
        elif crowd.off_devices >= suspect_threshold:
            suspected_since.append(observed)
            sources.append(
                OutageSourceOut(
                    kind="user_reports",
                    label_uk=f"Повідомлення користувачів черги {queue}: {crowd.off_devices} за 10 хв",
                    label_en=f"User reports in queue {queue}: {crowd.off_devices} in 10 min",
                    observed_at=observed,
                )
            )

    # 4. Active air-raid alert in the region.
    if alert_active:
        sources.append(
            OutageSourceOut(
                kind="air_alert",
                label_uk="Повітряна тривога в регіоні",
                label_en="Air-raid alert active in region",
                observed_at=(alert_observed_at or ts).astimezone(KYIV_TZ).replace(microsecond=0),
                url="https://alerts.in.ua/",
            )
        )

    state: OutageState
    since: datetime | None
    if confirmed_since:
        state = "confirmed"
        since = min(confirmed_since)
    elif suspected_since:
        state = "suspected"
        since = min(suspected_since)
    else:
        state = "none"
        since = None

    risk: RiskLevel
    if state == "confirmed" or alert_active:
        risk = "high"
    elif state == "suspected" or elevated_reason:
        risk = "elevated"
    else:
        risk = "low"

    return OutageStatusResponse(
        region=region,
        queue=queue,
        state=state,
        since=since,
        sources=sources,
        alert_active=alert_active,
        risk=risk,
        updated_at=ts,
    )
