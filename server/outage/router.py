"""FastAPI endpoints for sudden outage monitoring (docs/CONTRACTS.md, section 2)."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Query, Request, Response

from server.api import ApiError, ErrorResponse
from server.config import KYIV_TZ
from server.models import DaySchedule
from server.outage.aggregator import CONFIRM_REPORT_THRESHOLD, SUSPECT_REPORT_THRESHOLD, evaluate_outage_status
from server.outage.alerts import AlertsClient, build_alerts_client
from server.outage.models import OutageReportRequest, OutageStatusResponse
from server.outage.reports import OutageStore, RateLimitExceeded
from server.parsers import parsers_for_region
from server.regions import REGIONS_BY_ID
from server.storage import Storage

router = APIRouter(
    prefix="/v1/outage",
    tags=["outage"],
    responses={
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
    },
)


def _now() -> datetime:
    return datetime.now(KYIV_TZ).replace(microsecond=0)


class OutageService:
    """Coordinates OutageStore, AlertsClient, and schedule Storage for the outage API."""

    def __init__(
        self,
        store: OutageStore,
        alerts: AlertsClient | None = None,
        *,
        window_minutes: int = 10,
        lookback_hours: int = 6,
        confirm_threshold: int = CONFIRM_REPORT_THRESHOLD,
        suspect_threshold: int = SUSPECT_REPORT_THRESHOLD,
    ) -> None:
        self.store = store
        self.alerts = alerts or build_alerts_client()
        self.window_minutes = window_minutes
        self.lookback_hours = lookback_hours
        self.confirm_threshold = confirm_threshold
        self.suspect_threshold = suspect_threshold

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
            alert_active=region in alert_snap.active_regions,
            alert_observed_at=alert_snap.fetched_at,
            confirm_threshold=self.confirm_threshold,
            suspect_threshold=self.suspect_threshold,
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


def _service(request: Request) -> OutageService:
    svc = getattr(request.app.state, "outage_service", None)
    if svc is None:
        settings = getattr(request.app.state, "settings", None)
        db_path = settings.db_path if settings is not None else ":memory:"
        svc = OutageService(OutageStore(db_path))
        request.app.state.outage_service = svc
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
    _require_region(body.region)
    try:
        _service(request).submit_report(body)
    except RateLimitExceeded as exc:
        raise ApiError(429, "rate_limited", str(exc)) from exc
    return Response(status_code=204)
