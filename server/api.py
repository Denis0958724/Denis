"""HTTP API v1 (docs/CONTRACTS.md, section 2).

The OpenAPI document generated from this module is the source for client types.
Every response carries `updated_at` so that the client can show how fresh its cache is.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date as date_type
from datetime import datetime, timedelta
from typing import Any, Literal

from fastapi import APIRouter, Query, Request, Response
from pydantic import BaseModel, Field, model_validator

from server import __version__
from server.address import area_for
from server.config import KYIV_TZ, SERVER_DIR
from server.models import ScheduleKind, ScheduleStatus, Slot
from server.parsers import ALL_PARSERS, parsers_for_region
from server.push.targets import is_allowed_webpush_endpoint, is_expo_token
from server.regions import REGIONS, REGIONS_BY_ID
from server.storage import Storage

MAX_DAYS = 14


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorBody


router = APIRouter(
    prefix="/v1",
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)


def _storage(request: Request) -> Storage:
    return request.app.state.storage


def _now() -> datetime:
    return datetime.now(KYIV_TZ).replace(microsecond=0)


def _require_region(region: str) -> None:
    if region not in REGIONS_BY_ID:
        raise ApiError(404, "unknown_region", f"unknown region {region!r}")


def _resolve_provider(region: str, provider: str | None) -> str:
    """A region can have several operators. Without `provider` the first registered one is used."""
    parsers = parsers_for_region(region)
    if provider is None:
        if not parsers:
            raise ApiError(404, "no_auto_source", f"region {region!r} has no automatic schedule source")
        return parsers[0].info.provider
    if provider not in {parser.info.provider for parser in parsers}:
        raise ApiError(404, "unknown_provider", f"unknown provider {provider!r} for region {region!r}")
    return provider


# ---- health ---------------------------------------------------------------


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    time: datetime
    version: str


@router.get("/health", response_model=HealthResponse, tags=["service"])
def health() -> HealthResponse:
    return HealthResponse(time=_now(), version=__version__)


# ---- regions --------------------------------------------------------------

Coverage = Literal["auto", "manual", "photo"]


class ProviderOut(BaseModel):
    id: str
    name_uk: str
    name_en: str
    coverage: Coverage
    queues: list[str] = Field(description="Queues (groups) seen in the data of this provider")
    source_label_uk: str = Field(description="Text for the line 'Джерело: ...'")
    source_label_en: str
    source_url: str = Field(description="Official page a person can open to check the schedule")
    updated_at: datetime | None = Field(description="Last successful read of the source")
    address_lookup: bool = Field(default=False, description="The group can be found by address, see /address")
    address_needs_city: bool = Field(default=False, description="The lookup starts with /address/cities")


class RegionOut(BaseModel):
    id: str
    name_uk: str
    name_en: str
    coverage: Coverage = Field(
        description="auto: the server collects schedules; manual or photo: the user picks a queue "
        "and enters or photographs the schedule"
    )
    available: bool = Field(description="False where no operator publishes schedules")
    address_lookup: bool = Field(default=False, description="True if any operator of the region has address lookup")
    providers: list[ProviderOut]
    queues: list[str] = Field(description="Queues of the first provider; use providers[].queues when there are several")


class RegionsResponse(BaseModel):
    regions: list[RegionOut]
    updated_at: datetime


@router.get("/regions", response_model=RegionsResponse, tags=["schedule"])
def list_regions(request: Request) -> RegionsResponse:
    storage = _storage(request)
    out: list[RegionOut] = []
    for region in REGIONS:
        providers: list[ProviderOut] = []
        for parser in parsers_for_region(region.id):
            info = parser.info
            status = storage.source_status(info.source_id)
            area = area_for(info.region, info.provider)
            providers.append(
                ProviderOut(
                    id=info.provider,
                    name_uk=info.provider_name_uk,
                    name_en=info.provider_name_en,
                    coverage="auto",
                    queues=storage.known_queues(info.region, info.provider) or list(info.default_queues),
                    source_label_uk=info.label_uk,
                    source_label_en=info.label_en,
                    source_url=info.public_url,
                    updated_at=status["last_success_at"],
                    address_lookup=area is not None,
                    address_needs_city=bool(area and area.has_cities),
                )
            )
        out.append(
            RegionOut(
                id=region.id,
                name_uk=region.name_uk,
                name_en=region.name_en,
                coverage="auto" if providers else "manual",
                available=region.available,
                address_lookup=any(provider.address_lookup for provider in providers),
                providers=providers,
                queues=providers[0].queues if providers else [],
            )
        )
    return RegionsResponse(regions=out, updated_at=_now())


# ---- schedule -------------------------------------------------------------


class ScheduleDay(BaseModel):
    """One day of one queue, docs/CONTRACTS.md section 1."""

    region: str
    provider: str
    queue: str
    date: date_type
    status: ScheduleStatus
    slots: list[Slot]
    source_url: str
    fetched_at: datetime
    version_hash: str
    kind: ScheduleKind
    changed_at: datetime | None = Field(
        default=None, description="When this version replaced an earlier one; null if it never changed"
    )
    previous_slots: list[Slot] | None = Field(
        default=None, description="Slots of the version that was in force before the last change"
    )
    previous_status: ScheduleStatus | None = None


class ScheduleResponse(BaseModel):
    region: str
    provider: str
    queue: str
    days: list[ScheduleDay] = Field(
        description="Only the days the server has data for, in date order. A missing date means no data."
    )
    updated_at: datetime | None = Field(description="Latest fetched_at among the days; null when there are none")
    version_hash: str = Field(description="Hash over the days; changes when any day changes")
    changes_today: int = Field(description="How many times today's schedule was replaced since it was published")


def _combined_hash(hashes: list[str]) -> str:
    return "sha256:" + hashlib.sha256("|".join(hashes).encode("ascii")).hexdigest()


@router.get("/schedule", response_model=ScheduleResponse, tags=["schedule"])
def get_schedule(
    request: Request,
    region: str,
    queue: str,
    provider: str | None = Query(default=None, description="Needed only in regions with several operators"),
    date_from: date_type | None = Query(default=None, alias="from", description="Default: today in Europe/Kyiv"),
    days: int = Query(default=2, ge=1, le=MAX_DAYS),
) -> ScheduleResponse:
    _require_region(region)
    provider = _resolve_provider(region, provider)
    storage = _storage(request)
    today = _now().date()
    start = date_from or today
    end = start + timedelta(days=days - 1)

    out: list[ScheduleDay] = []
    for schedule in storage.current_schedules(region, provider, queue, start, end):
        change = storage.last_change(region, provider, queue, schedule.date)
        changed = change is not None and change.new_hash == schedule.version_hash
        out.append(
            ScheduleDay(
                **schedule.model_dump(exclude={"source_updated_at"}),
                changed_at=change.created_at if changed and change else None,
                previous_slots=change.old_slots if changed and change else None,
                previous_status=change.old_status if changed and change else None,
            )
        )
    return ScheduleResponse(
        region=region,
        provider=provider,
        queue=queue,
        days=out,
        updated_at=max((day.fetched_at for day in out), default=None),
        version_hash=_combined_hash([day.version_hash for day in out]),
        changes_today=storage.changes_count(region, provider, queue, today),
    )


class VersionOut(BaseModel):
    version_hash: str
    fetched_at: datetime
    last_seen_at: datetime
    status: ScheduleStatus
    slots: list[Slot]
    is_current: bool


class HistoryResponse(BaseModel):
    region: str
    provider: str
    queue: str
    date: date_type
    versions: list[VersionOut] = Field(description="Oldest first")
    updated_at: datetime


@router.get("/schedule/history", response_model=HistoryResponse, tags=["schedule"])
def get_history(
    request: Request,
    region: str,
    queue: str,
    date: date_type,
    provider: str | None = None,
) -> HistoryResponse:
    _require_region(region)
    provider = _resolve_provider(region, provider)
    versions = [
        VersionOut(
            version_hash=item.schedule.version_hash,
            fetched_at=item.schedule.fetched_at,
            last_seen_at=item.last_seen_at,
            status=item.schedule.status,
            slots=item.schedule.slots,
            is_current=item.is_current,
        )
        for item in _storage(request).schedule_history(region, provider, queue, date)
    ]
    return HistoryResponse(
        region=region, provider=provider, queue=queue, date=date, versions=versions, updated_at=_now()
    )


# ---- sources --------------------------------------------------------------


class SourceOut(BaseModel):
    source_id: str
    region: str
    provider: str
    label_uk: str
    label_en: str
    source_url: str
    poll_minutes: int
    last_attempt_at: datetime | None
    last_attempt_ok: bool | None
    last_success_at: datetime | None
    last_error: str | None


class SourcesResponse(BaseModel):
    sources: list[SourceOut]
    updated_at: datetime


@router.get("/sources", response_model=SourcesResponse, tags=["service"])
def list_sources(request: Request) -> SourcesResponse:
    storage = _storage(request)
    sources = []
    for parser in ALL_PARSERS:
        info = parser.info
        sources.append(
            SourceOut(
                source_id=info.source_id,
                region=info.region,
                provider=info.provider,
                label_uk=info.label_uk,
                label_en=info.label_en,
                source_url=info.public_url,
                poll_minutes=info.poll_minutes,
                **storage.source_status(info.source_id),
            )
        )
    return SourcesResponse(sources=sources, updated_at=_now())


# ---- push subscriptions ---------------------------------------------------


class WebPushKeys(BaseModel):
    p256dh: str = Field(min_length=8, max_length=256)
    auth: str = Field(min_length=8, max_length=256)


class WebPushSubscription(BaseModel):
    endpoint: str = Field(min_length=16, max_length=1024, description="Address at a browser push service")
    keys: WebPushKeys

    @model_validator(mode="after")
    def _check_endpoint(self) -> WebPushSubscription:
        # The server will send requests to this address, so only known push services are accepted.
        if not is_allowed_webpush_endpoint(self.endpoint):
            raise ValueError("endpoint is not an address of a known browser push service")
        return self


class PushTarget(BaseModel):
    kind: Literal["expo", "webpush"]
    token: str | None = Field(default=None, min_length=8, max_length=512, description="Expo push token")
    subscription: WebPushSubscription | None = Field(default=None, description="Browser PushSubscription")

    @model_validator(mode="after")
    def _check_target(self) -> PushTarget:
        if self.kind == "expo":
            if not self.token:
                raise ValueError("token is required for kind expo")
            if not is_expo_token(self.token):
                raise ValueError("token is not an Expo push token")
        if self.kind == "webpush" and self.subscription is None:
            raise ValueError("subscription is required for kind webpush")
        return self

    def address(self) -> str:
        if self.kind == "webpush" and self.subscription is not None:
            return self.subscription.endpoint
        return self.token or ""


class SubscribeRequest(PushTarget):
    region: str
    queue: str = Field(min_length=1, max_length=16)
    provider: str | None = None
    lang: Literal["uk", "en"] = "uk"
    lead_minutes: int | None = Field(default=None, ge=0, le=240)


class UnsubscribeRequest(PushTarget):
    region: str | None = None
    queue: str | None = None
    provider: str | None = None
    lang: Literal["uk", "en"] | None = None


class VapidKeyResponse(BaseModel):
    public_key: str = Field(description="applicationServerKey for PushManager.subscribe, base64url")
    updated_at: datetime


def _check_rate(request: Request) -> None:
    client = request.client.host if request.client else "unknown"
    if not request.app.state.subscribe_limiter.allow(client):
        raise ApiError(429, "too_many_requests", "too many subscription requests, try again later")


@router.get(
    "/push/vapid-key",
    response_model=VapidKeyResponse,
    tags=["push"],
    responses={503: {"model": ErrorResponse}},
)
def vapid_key(request: Request) -> VapidKeyResponse:
    settings = request.app.state.settings
    if not settings.web_push_ready:
        raise ApiError(503, "web_push_not_configured", "web push is not configured on this server")
    return VapidKeyResponse(public_key=settings.vapid_public_key, updated_at=_now())


@router.post("/push/subscribe", status_code=204, tags=["push"], responses={429: {"model": ErrorResponse}})
def subscribe(request: Request, body: SubscribeRequest) -> Response:
    _check_rate(request)
    _require_region(body.region)
    provider = _resolve_provider(body.region, body.provider)
    storage = _storage(request)
    address = body.address()
    limit = request.app.state.settings.max_subscriptions
    if not storage.has_subscription(address) and storage.count_subscriptions() >= limit:
        raise ApiError(503, "subscriptions_full", "the server cannot accept new subscriptions now")
    storage.upsert_subscription(
        kind=body.kind,
        token=address,
        region=body.region,
        provider=provider,
        queue=body.queue,
        lang=body.lang,
        keys=body.subscription.keys.model_dump() if body.subscription else None,
        lead_minutes=body.lead_minutes,
    )
    return Response(status_code=204)


@router.delete("/push/subscribe", status_code=204, tags=["push"], responses={429: {"model": ErrorResponse}})
def unsubscribe(request: Request, body: UnsubscribeRequest) -> Response:
    _check_rate(request)
    _storage(request).delete_subscription(body.address())
    return Response(status_code=204)


# ---- device catalog -------------------------------------------------------

DEVICE_CATALOG_PATH = SERVER_DIR / "data" / "device_catalog.json"


class DeviceCatalogResponse(BaseModel):
    schema_version: int = 1
    status: str = "partial"
    status_note: str | None = None
    items: list[dict[str, Any]] = Field(default_factory=list)
    updated_at: datetime


@router.get(
    "/catalog/devices",
    response_model=DeviceCatalogResponse,
    tags=["catalog"],
    responses={503: {"model": ErrorResponse}},
)
def get_device_catalog() -> DeviceCatalogResponse:
    if not DEVICE_CATALOG_PATH.is_file():
        raise ApiError(503, "catalog_unavailable", "device catalog file is not available on this server")
    try:
        payload = json.loads(DEVICE_CATALOG_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ApiError(503, "catalog_unavailable", f"failed to read device catalog: {exc}") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
        raise ApiError(503, "catalog_unavailable", "device catalog file has an unexpected format")
    mtime = datetime.fromtimestamp(DEVICE_CATALOG_PATH.stat().st_mtime, tz=KYIV_TZ).replace(microsecond=0)
    return DeviceCatalogResponse(
        schema_version=int(payload.get("schema_version", 1)),
        status=str(payload.get("status", "partial")),
        status_note=payload.get("status_note"),
        items=payload["items"],
        updated_at=mtime,
    )
