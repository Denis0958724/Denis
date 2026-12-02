"""Address lookup endpoints (docs/CONTRACTS.md, section 2.1, decision D-014).

All methods are POST with a JSON body: a query string would end up in logs of servers and
proxies on the way. Nothing from the body is logged or stored by this server.
"""

from __future__ import annotations

from datetime import date as date_type
from datetime import datetime

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field, field_validator

from server.address import (
    MAX_QUERY_LENGTH,
    MIN_QUERY_LENGTH,
    LookupBusy,
    LookupUnavailable,
    YasnoAddressLookup,
    YasnoArea,
    area_for,
    clean_query,
)
from server.api import ApiError, ErrorResponse, _now, _require_region, _resolve_provider

router = APIRouter(
    prefix="/v1/address",
    tags=["address"],
    responses={
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)


class _AreaRequest(BaseModel):
    region: str
    provider: str | None = Field(default=None, description="Needed only in regions with several operators")


class _QueryRequest(_AreaRequest):
    q: str = Field(min_length=MIN_QUERY_LENGTH, max_length=MAX_QUERY_LENGTH)

    @field_validator("q")
    @classmethod
    def _clean(cls, value: str) -> str:
        cleaned = clean_query(value)
        if len(cleaned) < MIN_QUERY_LENGTH:
            raise ValueError(f"at least {MIN_QUERY_LENGTH} characters are needed")
        return cleaned


class CitiesRequest(_QueryRequest):
    pass


class SearchRequest(_QueryRequest):
    city_id: str | None = Field(default=None, max_length=32, description="From /address/cities, where needed")


class HousesRequest(_AreaRequest):
    street_id: str = Field(min_length=1, max_length=32)
    q: str = Field(default="", max_length=12, description="Beginning of the house number, to narrow a long street")

    @field_validator("q")
    @classmethod
    def _clean(cls, value: str) -> str:
        return clean_query(value)


class GroupRequest(_AreaRequest):
    building_id: str = Field(min_length=1, max_length=32)


class ItemOut(BaseModel):
    id: str
    name: str


class CitiesResponse(BaseModel):
    cities: list[ItemOut]
    updated_at: datetime


class StreetsResponse(BaseModel):
    streets: list[ItemOut]
    updated_at: datetime


class HouseOut(BaseModel):
    building_id: str = Field(description="The only thing the app keeps about the address, besides its labels")
    number: str


class HousesResponse(BaseModel):
    houses: list[HouseOut]
    updated_at: datetime


class GroupDay(BaseModel):
    date: date_type
    queue: str


class GroupResponse(BaseModel):
    building_id: str
    provider: str
    days: list[GroupDay] = Field(
        description="Group of the building by date. The source tells only the current group, "
        "so there is one entry, for today; ask again every day."
    )
    updated_at: datetime


def _area(request: Request, body: _AreaRequest) -> tuple[str, YasnoArea, YasnoAddressLookup]:
    client = request.client.host if request.client else "unknown"
    if not request.app.state.address_limiter.allow(client):
        raise ApiError(429, "too_many_requests", "too many address lookups, try again later")
    _require_region(body.region)
    provider = _resolve_provider(body.region, body.provider)
    area = area_for(body.region, provider)
    if area is None:
        raise ApiError(404, "no_address_lookup", "address lookup is not available for this operator")
    return provider, area, request.app.state.address_lookup


async def _run(call):
    try:
        return await call
    except ValueError:
        raise ApiError(422, "invalid_request", "an id in the request is not valid for this operator") from None
    except LookupBusy:
        raise ApiError(503, "lookup_busy", "address lookup is busy, try again in a few seconds") from None
    except LookupUnavailable:
        raise ApiError(502, "lookup_failed", "the operator's address directory did not answer") from None


@router.post("/cities", response_model=CitiesResponse)
async def cities(request: Request, body: CitiesRequest) -> CitiesResponse:
    _, area, lookup = _area(request, body)
    if not area.has_cities:
        raise ApiError(404, "no_cities", "this operator has one city, search streets directly")
    items = await _run(lookup.cities(area, body.q))
    return CitiesResponse(cities=[ItemOut(id=item.id, name=item.name) for item in items], updated_at=_now())


@router.post("/search", response_model=StreetsResponse)
async def search(request: Request, body: SearchRequest) -> StreetsResponse:
    _, area, lookup = _area(request, body)
    if area.has_cities and not body.city_id:
        raise ApiError(422, "city_required", "city_id is required for this operator, see /address/cities")
    items = await _run(lookup.streets(area, body.q, body.city_id))
    return StreetsResponse(streets=[ItemOut(id=item.id, name=item.name) for item in items], updated_at=_now())


@router.post("/houses", response_model=HousesResponse)
async def houses(request: Request, body: HousesRequest) -> HousesResponse:
    _, area, lookup = _area(request, body)
    items = await _run(lookup.houses(area, body.street_id, body.q))
    return HousesResponse(
        houses=[HouseOut(building_id=item.id, number=item.name) for item in items], updated_at=_now()
    )


@router.post("/group", response_model=GroupResponse)
async def group(request: Request, body: GroupRequest) -> GroupResponse:
    provider, area, lookup = _area(request, body)
    queue = await _run(lookup.group(area, body.building_id))
    now = _now()
    return GroupResponse(
        building_id=body.building_id,
        provider=provider,
        days=[GroupDay(date=now.date(), queue=queue)],
        updated_at=now,
    )
