"""Air-raid alert client for alerts.in.ua (risk factor for sudden outages).

Requires ALERTS_IN_UA_TOKEN in .env (NEEDS_DENIS N-07). When the token is absent, StubAlertsClient
is used so the rest of the server and tests work without external credentials. The token is never
logged or exposed in responses.
"""

from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

import httpx

from server.config import KYIV_TZ

logger = logging.getLogger(__name__)

ALERTS_ACTIVE_URL = "https://api.alerts.in.ua/v1/alerts/active.json"

# Official alerts.in.ua oblast location_uid -> server/regions.py region id.
ALERTS_UID_TO_REGION: dict[str, str] = {
    "3": "khmelnytskyi",
    "4": "vinnytsia",
    "5": "rivne",
    "8": "volyn",
    "9": "dnipropetrovsk",
    "10": "zhytomyr",
    "11": "zakarpattia",
    "12": "zaporizhzhia",
    "13": "ivano-frankivsk",
    "14": "kyiv-oblast",
    "15": "kirovohrad",
    "16": "luhansk",
    "17": "mykolaiv",
    "18": "odesa",
    "19": "poltava",
    "20": "sumy",
    "21": "ternopil",
    "22": "kharkiv",
    "23": "kherson",
    "24": "cherkasy",
    "25": "chernihiv",
    "26": "chernivtsi",
    "27": "lviv",
    "28": "donetsk",
    "29": "crimea",
    "31": "kyiv-city",
}

# Fallback matching by Ukrainian oblast title returned by alerts.in.ua.
ALERTS_TITLE_TO_REGION: dict[str, str] = {
    "м. київ": "kyiv-city",
    "київська область": "kyiv-oblast",
    "вінницька область": "vinnytsia",
    "волинська область": "volyn",
    "дніпропетровська область": "dnipropetrovsk",
    "донецька область": "donetsk",
    "житомирська область": "zhytomyr",
    "закарпатська область": "zakarpattia",
    "запорізька область": "zaporizhzhia",
    "івано-франківська область": "ivano-frankivsk",
    "кіровоградська область": "kirovohrad",
    "луганська область": "luhansk",
    "львівська область": "lviv",
    "миколаївська область": "mykolaiv",
    "одеська область": "odesa",
    "полтавська область": "poltava",
    "рівненська область": "rivne",
    "сумська область": "sumy",
    "тернопільська область": "ternopil",
    "харківська область": "kharkiv",
    "херсонська область": "kherson",
    "хмельницька область": "khmelnytskyi",
    "черкаська область": "cherkasy",
    "чернівецька область": "chernivtsi",
    "чернігівська область": "chernihiv",
    "автономна республіка крим": "crimea",
}


@dataclass(frozen=True)
class AlertSnapshot:
    active_regions: frozenset[str]
    fetched_at: datetime
    is_stub: bool = False


class AlertsClient(Protocol):
    async def snapshot(self) -> AlertSnapshot: ...
    async def aclose(self) -> None: ...


def _now() -> datetime:
    return datetime.now(KYIV_TZ).replace(microsecond=0)


def parse_alerts_payload(payload: Any) -> frozenset[str]:
    """Extract active air-raid alert region slugs from alerts.in.ua JSON."""
    if isinstance(payload, dict):
        items = payload.get("alerts", [])
    elif isinstance(payload, list):
        items = payload
    else:
        return frozenset()

    active: set[str] = set()
    for alert in items:
        if not isinstance(alert, dict):
            continue
        alert_type = str(alert.get("alert_type") or "air_raid").strip().lower()
        if alert_type != "air_raid":
            continue

        uid_candidates = [alert.get("location_oblast_uid"), alert.get("location_uid")]
        matched: str | None = None
        for uid in uid_candidates:
            if uid is not None:
                matched = ALERTS_UID_TO_REGION.get(str(uid).strip())
                if matched:
                    break

        if matched is None:
            for key in ("location_oblast", "location_title"):
                title = alert.get(key)
                if isinstance(title, str):
                    matched = ALERTS_TITLE_TO_REGION.get(title.strip().lower())
                    if matched:
                        break

        if matched:
            active.add(matched)
    return frozenset(active)


class StubAlertsClient:
    """Offline/no-token fallback returning a fixed set of active alert regions."""

    def __init__(self, active_regions: set[str] | frozenset[str] | None = None) -> None:
        self._active = frozenset(active_regions or ())

    def set_active(self, regions: set[str] | frozenset[str]) -> None:
        self._active = frozenset(regions)

    async def snapshot(self) -> AlertSnapshot:
        return AlertSnapshot(active_regions=self._active, fetched_at=_now(), is_stub=True)

    async def aclose(self) -> None:
        return None


class AlertsInUaClient:
    """Polite cached client for https://api.alerts.in.ua/v1/alerts/active.json."""

    def __init__(
        self,
        token: str,
        *,
        cache_ttl_seconds: float = 30.0,
        timeout: float = 10.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if not token.strip():
            raise ValueError("alerts.in.ua token must not be empty")
        self._token = token.strip()
        self._cache_ttl = max(15.0, float(cache_ttl_seconds))
        self._client = httpx.AsyncClient(
            headers={"Authorization": f"Bearer {self._token}", "Accept": "application/json"},
            timeout=timeout,
            transport=transport,
        )
        self._cached: tuple[float, AlertSnapshot] | None = None
        self._last_modified: str | None = None

    async def aclose(self) -> None:
        await self._client.aclose()

    async def snapshot(self) -> AlertSnapshot:
        now_mono = time.monotonic()
        if self._cached is not None and (now_mono - self._cached[0]) < self._cache_ttl:
            return self._cached[1]

        headers: dict[str, str] = {}
        if self._last_modified:
            headers["If-Modified-Since"] = self._last_modified

        try:
            response = await self._client.get(ALERTS_ACTIVE_URL, headers=headers)
            if response.status_code == 304 and self._cached is not None:
                snap = AlertSnapshot(
                    active_regions=self._cached[1].active_regions,
                    fetched_at=_now(),
                    is_stub=False,
                )
                self._cached = (now_mono, snap)
                return snap
            response.raise_for_status()
            if lm := response.headers.get("Last-Modified"):
                self._last_modified = lm
            active = parse_alerts_payload(response.json())
            snap = AlertSnapshot(active_regions=active, fetched_at=_now(), is_stub=False)
            self._cached = (now_mono, snap)
            return snap
        except (httpx.HTTPError, ValueError) as exc:
            # Never log headers or token; keep last known snapshot on transient failure.
            logger.warning("alerts.in.ua fetch failed: %s", type(exc).__name__)
            if self._cached is not None:
                return self._cached[1]
            return AlertSnapshot(active_regions=frozenset(), fetched_at=_now(), is_stub=False)


def build_alerts_client(
    token: str | None = None,
    *,
    cache_ttl_seconds: float = 30.0,
    transport: httpx.AsyncBaseTransport | None = None,
) -> AlertsClient:
    resolved = token if token is not None else os.environ.get("ALERTS_IN_UA_TOKEN", "")
    if resolved.strip():
        return AlertsInUaClient(resolved, cache_ttl_seconds=cache_ttl_seconds, transport=transport)
    return StubAlertsClient()
