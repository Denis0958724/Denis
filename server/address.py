"""Find the outage group of a building by its address (docs/CONTRACTS.md, section 2.1).

Works where the operator has an open address directory: today that is the public YASNO JSON
for Kyiv and Dnipropetrovsk Oblast. The server is a thin relay:

- what a person types is never written to logs or to the database;
- only directory answers (cities, streets, houses) are cached, in memory, to spare the source;
- the group of a building is asked every time, because operators can move a building to
  another group from day to day;
- requests to the source keep the same pause per host as schedule polling. If the queue is
  too long the lookup answers "busy" and the app offers to pick the group by hand.
"""

from __future__ import annotations

import json
import re
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

import httpx

from server.http_client import PoliteFetcher, SourceBlocked, SourceBusy

YASNO_ADDRESS_URL = "https://app.yasno.ua/api/blackout-service/public/shutdowns/addresses/v2"

MIN_QUERY_LENGTH = 3
MAX_QUERY_LENGTH = 60
MAX_ITEMS = 50
DIRECTORY_TTL_SECONDS = 24 * 3600
DIRECTORY_CACHE_SIZE = 5000
# How long an interactive lookup may wait for its turn to ask the source.
MAX_WAIT_SECONDS = 10.0

_ID_RE = re.compile(r"^\d{1,9}(?:-\d{1,9}){0,2}$")


class LookupUnavailable(Exception):
    """The source did not give a usable answer."""


class LookupBusy(Exception):
    """Too many lookups are waiting for the source right now."""


@dataclass(frozen=True)
class YasnoArea:
    region_id: int
    dso_id: int
    has_cities: bool


# (region, provider) -> identifiers in the YASNO address directory.
YASNO_AREAS: dict[tuple[str, str], YasnoArea] = {
    ("kyiv-city", "dtek-kyiv"): YasnoArea(25, 902, has_cities=False),
    ("dnipropetrovsk", "dtek-dnipropetrovsk"): YasnoArea(3, 301, has_cities=True),
    ("dnipropetrovsk", "cek-dnipropetrovsk"): YasnoArea(3, 303, has_cities=True),
}


def area_for(region: str, provider: str) -> YasnoArea | None:
    return YASNO_AREAS.get((region, provider))


@dataclass(frozen=True)
class Item:
    id: str
    name: str


def clean_query(raw: str) -> str:
    """Collapse spaces and drop control characters; the text goes into a request address."""
    text = re.sub(r"\s+", " ", raw)
    text = "".join(ch for ch in text if ch.isprintable())
    return text.strip()[:MAX_QUERY_LENGTH]


def split_id(value: str, parts: int) -> list[int]:
    """Our ids are opaque strings made of the numeric ids of the source joined by "-"."""
    if not _ID_RE.match(value):
        raise ValueError("bad id")
    numbers = [int(part) for part in value.split("-")]
    if len(numbers) != parts:
        raise ValueError("bad id")
    return numbers


class _TtlCache:
    def __init__(self, ttl: float, max_size: int) -> None:
        self._ttl = ttl
        self._max_size = max_size
        self._items: OrderedDict[str, tuple[float, list[Item]]] = OrderedDict()

    def get(self, key: str) -> list[Item] | None:
        entry = self._items.get(key)
        if entry is None:
            return None
        if time.monotonic() - entry[0] > self._ttl:
            del self._items[key]
            return None
        self._items.move_to_end(key)
        return entry[1]

    def put(self, key: str, value: list[Item]) -> None:
        self._items[key] = (time.monotonic(), value)
        self._items.move_to_end(key)
        while len(self._items) > self._max_size:
            self._items.popitem(last=False)


class YasnoAddressLookup:
    def __init__(self, fetcher: PoliteFetcher, max_wait: float = MAX_WAIT_SECONDS) -> None:
        self._fetcher = fetcher
        self._max_wait = max_wait
        self._directory = _TtlCache(DIRECTORY_TTL_SECONDS, DIRECTORY_CACHE_SIZE)

    async def _get_json(self, path: str, params: dict[str, Any]) -> Any:
        url = f"{YASNO_ADDRESS_URL}/{path}?{urlencode(params)}"
        try:
            # conditional=False: the fetcher keeps nothing about an address a person typed.
            result = await self._fetcher.get(url, conditional=False, max_wait=self._max_wait)
            return json.loads(result.content)
        except SourceBusy as exc:
            raise LookupBusy from exc
        except (SourceBlocked, httpx.HTTPError, ValueError) as exc:
            # The exception text can contain the request address, so only its type is kept.
            raise LookupUnavailable(type(exc).__name__) from None

    @staticmethod
    def _items(data: Any, prefix: str = "") -> list[Item]:
        if not isinstance(data, list):
            raise LookupUnavailable("unexpected answer")
        items: list[Item] = []
        for entry in data[:MAX_ITEMS]:
            if not isinstance(entry, dict):
                continue
            raw_id, name = entry.get("id"), entry.get("value")
            if isinstance(raw_id, int) and not isinstance(raw_id, bool) and isinstance(name, str) and name.strip():
                items.append(Item(id=f"{prefix}{raw_id}", name=name.strip()))
        return items

    def _base(self, area: YasnoArea) -> dict[str, Any]:
        return {"regionId": area.region_id, "dsoId": area.dso_id}

    async def cities(self, area: YasnoArea, query: str) -> list[Item]:
        key = f"c|{area.region_id}|{area.dso_id}|{query.casefold()}"
        cached = self._directory.get(key)
        if cached is not None:
            return cached
        items = self._items(await self._get_json("cities", {**self._base(area), "query": query}))
        self._directory.put(key, items)
        return items

    async def streets(self, area: YasnoArea, query: str, city_id: str | None) -> list[Item]:
        params = self._base(area)
        prefix = ""
        if area.has_cities:
            if city_id is None:
                raise ValueError("city_id is required")
            (city,) = split_id(city_id, 1)
            params["cityId"] = city
            prefix = f"{city}-"
        key = f"s|{area.region_id}|{area.dso_id}|{prefix}|{query.casefold()}"
        cached = self._directory.get(key)
        if cached is not None:
            return cached
        items = self._items(await self._get_json("streets", {**params, "query": query}), prefix)
        self._directory.put(key, items)
        return items

    def _street_params(self, area: YasnoArea, street_id: str) -> dict[str, Any]:
        params = self._base(area)
        if area.has_cities:
            city, street = split_id(street_id, 2)
            params["cityId"] = city
        else:
            (street,) = split_id(street_id, 1)
        params["streetId"] = street
        return params

    async def houses(self, area: YasnoArea, street_id: str, query: str) -> list[Item]:
        params = self._street_params(area, street_id)
        key = f"h|{area.region_id}|{area.dso_id}|{street_id}|{query.casefold()}"
        cached = self._directory.get(key)
        if cached is not None:
            return cached
        if query:
            params["query"] = query
        items = self._items(await self._get_json("houses", params), f"{street_id}-")
        self._directory.put(key, items)
        return items

    async def group(self, area: YasnoArea, building_id: str) -> str:
        """Group of a building right now, as the operator names it: "13.1"."""
        numbers = split_id(building_id, 3 if area.has_cities else 2)
        street_id = "-".join(str(number) for number in numbers[:-1])
        params = self._street_params(area, street_id)
        params["houseId"] = numbers[-1]
        data = await self._get_json("group", params)
        if not isinstance(data, dict):
            raise LookupUnavailable("unexpected answer")
        group, subgroup = data.get("group"), data.get("subgroup")
        if not isinstance(group, int) or isinstance(group, bool) or group < 1:
            raise LookupUnavailable("no group for this building")
        if isinstance(subgroup, int) and not isinstance(subgroup, bool) and subgroup >= 1:
            return f"{group}.{subgroup}"
        return str(group)
