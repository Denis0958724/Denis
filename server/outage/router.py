"""FastAPI endpoints for sudden outage monitoring (docs/CONTRACTS.md, section 2)."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Query, Request, Response

from server.api import ApiError, ErrorResponse
from server.config import KYIV_TZ
from server.models import DaySchedule
from server.outage.aggregator import DEFAULT_WINDOW_MINUTES, REPORT_SUSPECT_THRESHOLD, evaluate_outage_status
from server.outage.alerts import AlertsClient, build_alerts_client
from server.outage.models import OutageReportRequest, OutageStatusResponse
from server.outage.reports import OutageStore, OutageStoreFull, RateLimitExceeded
from server.parsers import parsers_for_region
from server.ratelimit import SlidingWindowLimiter
from server.regions import REGIONS_BY_ID
from server.storage import Storage

router = APIRouter(
    prefix="/v1/outage",
    tags=["outage"],
    responses={
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)


def _now() -> datetime:
    return datetime.now(KYIV_TZ).replace(microsecond=0)


class OutageService:
    """Coordinates OutageStore, AlertsClient, IP limiter, and schedule Storage for the outage API."""

    def __init__(
        self,
        store: OutageStore,
        alerts: AlertsClient | None = None,
        *,
        window_minutes: int = DEFAULT_WINDOW_MINUTES,
        lookback_hours: int = 6,
        report_threshold: int = REPORT_SUSPECT_THRESHOLD,
        client_limit: int = 6,
        client_window_seconds: float = 600.0,
    ) -> None:
        self.store = store
        self.alerts = alerts or build_alerts_client()
        self.window_minutes = window_minutes
        self.lookback_hours = lookback_hours
        self.report_threshold = report_threshold
        self.client_limiter = SlidingWindowLimiter(limit=client_limit, window_seconds=client_window_seconds)

    async def aclose(self) -> None:
        await self.alerts.aclose()
        self.store.close()

    def _today_schedule(
        self,
        storage: Storage | None,
        region: str,
        queue: str,
        provider: str | None,
        now: datetime,
    ) -> DaySchedule | None:
        if storage is None:
            return None
        resolved_provider = provider
        if resolved_provider is None:
            parsers = parsers_for_region(region)
            if parsers:
                resolved_provider = parsers[0].info.provider
        today = now.astimezone(KYIV_TZ).date()
        schedules = storage.current_schedules(region, resolved_provider, queue, today, today)
        return schedules[0] if schedules else None

    async def status(
        self,
        *,
        region: str,
        queue: str,
        provider: str | None = None,
        storage: Storage | None = None,
        now: datetime | None = None,
    ) -> OutageStatusResponse:
        ts = (now or _now()).astimezone(KYIV_TZ).replace(microsecond=0)
        today_schedule = self._today_schedule(storage, region, queue, provider, ts)
        signals = self.store.recent_channel_signals(region, lookback_hours=self.lookback_hours, now=ts)
        crowd = self.store.crowd_summary(region, queue, window_minutes=self.window_minutes, now=ts)
        alert_snap = await self.alerts.snapshot()
        return evaluate_outage_status(
            region=region,
            queue=queue,
            now=ts,
            today_schedule=today_schedule,
            channel_signals=signals,
            crowd=crowd,
            alert_level=alert_snap.region_alerts.get(region),
            alert_available=alert_snap.available,
            alert_observed_at=alert_snap.fetched_at,
            report_threshold=self.report_threshold,
            window_minutes=self.window_minutes,
        )

    def submit_report(self, report: OutageReportRequest, *, now: datetime | None = None) -> None:
        self.store.add_report(
            region=report.region,
            queue=report.queue,
            state=report.state,
            device_id_hash=report.device_id_hash,
            now=now,
        )


def _require_region(region: str) -> None:
    if region not in REGIONS_BY_ID:
        raise ApiError(404, "unknown_region", f"unknown region {region!r}")


def _validate_queue(storage: Storage | None, region: str, queue: str) -> None:
    if storage is None:
        return
    known: set[str] = set()
    for parser in parsers_for_region(region):
        known.update(storage.known_queues(region, parser.info.provider))
    if known and queue not in known:
        raise ApiError(422, "unknown_queue", f"unknown queue {queue!r} for region {region!r}")


def _service(request: Request) -> OutageService:
    svc = getattr(request.app.state, "outage_service", None)
    if svc is None:
        raise ApiError(503, "outage_not_configured", "outage monitoring service is not configured on this server")
    return svc


@router.get("/status", response_model=OutageStatusResponse)
async def get_outage_status(
    request: Request,
    region: str = Query(..., min_length=2),
    queue: str = Query(..., min_length=1, max_length=16),
    provider: str | None = Query(default=None),
) -> OutageStatusResponse:
    _require_region(region)
    storage: Storage | None = getattr(request.app.state, "storage", None)
    return await _service(request).status(region=region, queue=queue, provider=provider, storage=storage)


@router.post("/report", status_code=204)
def post_outage_report(request: Request, body: OutageReportRequest) -> Response:
    svc = _service(request)
    client = request.client.host if request.client else "unknown"
    if not svc.client_limiter.allow(client):
        raise ApiError(429, "too_many_requests", "too many outage reports from this client, try again later")

    _require_region(body.region)
    storage: Storage | None = getattr(request.app.state, "storage", None)
    _validate_queue(storage, body.region, body.queue)

    try:
        svc.submit_report(body)
    except RateLimitExceeded as exc:
        raise ApiError(429, "rate_limited", str(exc)) from exc
    except OutageStoreFull as exc:
        raise ApiError(503, "outage_reports_full", "the server cannot accept new outage reports now") from exc
    return Response(status_code=204)
