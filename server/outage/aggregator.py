"""Deterministic outage status aggregation from schedules, channels, crowd reports, and alerts.

Truthfulness rule (T-026 review):
- `state="confirmed"` comes ONLY from an official source (ScheduleStatus.emergency or an unresolved
  official channel emergency post).
- Pseudonymous user reports alone yield at most `state="suspected"` (threshold: >= 5 distinct
  device_id_hash entries reporting "off" within the 10-minute window, outnumbering "on"), because
  account-free reports cannot prove independence.
- All user-visible source labels come from `server/i18n/{uk,en}.json`.
"""

from __future__ import annotations

from datetime import datetime

from server.config import KYIV_TZ
from server.i18n import t
from server.models import DaySchedule, ScheduleStatus
from server.outage.alerts import AlertLevel
from server.outage.models import OutageSourceOut, OutageState, OutageStatusResponse, RiskLevel
from server.outage.reports import ChannelSignal, CrowdSummary

REPORT_SUSPECT_THRESHOLD = 5
DEFAULT_WINDOW_MINUTES = 10
# Calibrated on D4 validation split: filters borderline Model 4 predictions (<0.65)
# before asserting state="confirmed" or clearing an active emergency.
MIN_CHANNEL_SIGNAL_CONFIDENCE = 0.65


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
    alert_level: AlertLevel | None = None,
    alert_available: bool = True,
    alert_observed_at: datetime | None = None,
    report_threshold: int = REPORT_SUSPECT_THRESHOLD,
    window_minutes: int = DEFAULT_WINDOW_MINUTES,
    min_signal_confidence: float = MIN_CHANNEL_SIGNAL_CONFIDENCE,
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
                label_uk=t("uk", "outage.source.schedule_emergency"),
                label_en=t("en", "outage.source.schedule_emergency"),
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
            if sig.confidence >= min_signal_confidence:
                latest_emergency = sig
            else:
                elevated_reason = True
        elif sig.signal_type == "restoration":
            if sig.confidence >= min_signal_confidence:
                latest_restoration_at = sig.published_at
        elif sig.signal_type == "schedule_change" and sig.confidence >= min_signal_confidence:
            has_recent_change = True

    if latest_emergency is not None and (
        latest_restoration_at is None or latest_emergency.published_at > latest_restoration_at
    ):
        post_time = latest_emergency.published_at.astimezone(KYIV_TZ).strftime("%H:%M")
        confirmed_since.append(latest_emergency.published_at)
        sources.append(
            OutageSourceOut(
                kind="official_channel",
                label_uk=t("uk", "outage.source.official_channel", name=latest_emergency.label_uk, time=post_time),
                label_en=t("en", "outage.source.official_channel", name=latest_emergency.label_en, time=post_time),
                observed_at=latest_emergency.published_at,
                url=latest_emergency.url,
            )
        )
    elif has_recent_change:
        elevated_reason = True

    # 3. Aggregated pseudonymous user reports: maximum state is "suspected", never "confirmed".
    if crowd is not None and crowd.off_devices >= report_threshold and crowd.off_devices > crowd.on_devices:
        observed = crowd.earliest_off_at or crowd.latest_report_at or ts
        suspected_since.append(observed)
        sources.append(
            OutageSourceOut(
                kind="user_reports",
                label_uk=t(
                    "uk",
                    "outage.source.user_reports",
                    queue=queue,
                    count=crowd.off_devices,
                    minutes=window_minutes,
                ),
                label_en=t(
                    "en",
                    "outage.source.user_reports",
                    queue=queue,
                    count=crowd.off_devices,
                    minutes=window_minutes,
                ),
                observed_at=observed,
            )
        )

    # 4. Air-raid alert status in the region.
    alert_active: bool | None
    if not alert_available:
        alert_active = None
    elif alert_level in {"full", "partial"}:
        alert_active = True
        alert_key = "outage.source.air_alert" if alert_level == "full" else "outage.source.air_alert_partial"
        sources.append(
            OutageSourceOut(
                kind="air_alert",
                label_uk=t("uk", alert_key),
                label_en=t("en", alert_key),
                observed_at=(alert_observed_at or ts).astimezone(KYIV_TZ).replace(microsecond=0),
                url="https://alerts.in.ua/",
            )
        )
    else:
        alert_active = False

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
    if state == "confirmed" or alert_level == "full":
        risk = "high"
    elif state == "suspected" or alert_level == "partial" or elevated_reason:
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
