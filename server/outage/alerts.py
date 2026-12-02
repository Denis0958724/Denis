"""Air-raid alert client for alerts.in.ua (risk factor for sudden outages).

Uses the compact 27-character IoT endpoint `/v2/iot/active_air_raid_alerts_by_oblast.json`
with `If-Modified-Since` caching (distinguishes full oblast alert vs partial district alert)
and also parses `/v1/alerts/active.json` payloads.

Requires ALERTS_IN_UA_TOKEN in .env (NEEDS_DENIS N-07). When the token is absent, StubAlertsClient
is used. The token is never logged or exposed in responses.
"""

from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Protocol

import httpx

from server.config import KYIV_TZ

logger = logging.getLogger(__name__)

AlertLevel = Literal["full", "partial"]

ALERTS_IOT_URL = "https://api.alerts.in.ua/v2/iot/active_air_raid_alerts_by_oblast.json"
ALERTS_ACTIVE_URL = "https://api.alerts.in.ua/v1/alerts/active.json"

# Fixed 27-character oblast order of /v1/iot and /v2/iot active_air_raid_alerts_by_oblast.json
# (index 18 is Sevastopol, which has no separate region entry in server/regions.py).
IOT_OBLAST_ORDER: tuple[str | None, ...] = (
    "crimea",
    "volyn",
    "vinnytsia",
    "dnipropetrovsk",
    "donetsk",
    "zhytomyr",
    "zakarpattia",
    "zaporizhzhia",
    "ivano-frankivsk",
    "kyiv-city",
    "kyiv-oblast",
    "kirovohrad",
    "luhansk",
    "lviv",
    "mykolaiv",
    "odesa",
    "poltava",
    "rivne",
    None,
    "sumy",
    "ternopil",
    "kharkiv",
    "kherson",
    "khmelnytskyi",
    "cherkasy",
    "chernivtsi",
    "chernihiv",
)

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
    region_alerts: dict[str, AlertLevel] = field(default_factory=dict)
    fetched_at: datetime = field(default_factory=lambda: _now())
    is_stub: bool = False
    available: bool = True

    @property
    def active_regions(self) -> frozenset[str]:
        return frozenset(self.region_alerts)


class AlertsClient(Protocol):
    async def snapshot(self) -> AlertSnapshot: ...
    async def aclose(self) -> None: ...


def _now() -> datetime:
    return datetime.now(KYIV_TZ).replace(microsecond=0)


def parse_iot_alerts_string(raw: str) -> dict[str, AlertLevel]:
    """Parse the 27-character v1/v2 IoT string into {region: 'full' | 'partial'}."""
    cleaned = raw.strip()
    if len(cleaned) != len(IOT_OBLAST_ORDER):
        raise ValueError(f"expected {len(IOT_OBLAST_ORDER)} alert chars, got {len(cleaned)}")
    out: dict[str, AlertLevel] = {}
    for ch, region in zip(cleaned, IOT_OBLAST_ORDER, strict=True):
        if region is None:
            continue
        code = ch.upper()
        if code in {"A", "R"}:
            out[region] = "full"
        elif code in {"P", "Y"}:
            out[region] = "partial"
    return out


def parse_alerts_payload(payload: Any) -> dict[str, AlertLevel]:
    """Parse either the 27-char IoT JSON string or /v1/alerts/active.json into {region: level}."""
    if isinstance(payload, str):
        return parse_iot_alerts_string(payload)

    if isinstance(payload, dict):
        items = payload.get("alerts", [])
    elif isinstance(payload, list):
        items = payload
    else:
        return {}

    active: dict[str, AlertLevel] = {}
    for alert in items:
        if not isinstance(alert, dict):
            continue
        alert_type = str(alert.get("alert_type") or "air_raid").strip().lower()
        if alert_type != "air_raid":
            continue

        matched: str | None = None
        for uid in (alert.get("location_oblast_uid"), alert.get("location_uid")):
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
            loc_type = str(alert.get("location_type") or "oblast").strip().lower()
            level: AlertLevel = "full" if (loc_type == "oblast" or matched == "kyiv-city") else "partial"
            if active.get(matched) != "full":
                active[matched] = level
    return active


class StubAlertsClient:
    """Offline/no-token fallback returning a configurable alert map."""

    def __init__(
        self,
        active_regions: set[str] | frozenset[str] | None = None,
        *,
        partial_regions: set[str] | frozenset[str] | None = None,
        available: bool = True,
    ) -> None:
        alerts: dict[str, AlertLevel] = {r: "partial" for r in (partial_regions or ())}
        for r in active_regions or ():
            alerts[r] = "full"
        self._alerts = alerts
        self._available = available

    def set_active(
        self,
        regions: set[str] | frozenset[str],
        *,
        partial_regions: set[str] | frozenset[str] | None = None,
    ) -> None:
        alerts: dict[str, AlertLevel] = {r: "partial" for r in (partial_regions or ())}
        for r in regions:
            alerts[r] = "full"
        self._alerts = alerts

    async def snapshot(self) -> AlertSnapshot:
        return AlertSnapshot(
            region_alerts=dict(self._alerts),
            fetched_at=_now(),
            is_stub=True,
            available=self._available,
        )

    async def aclose(self) -> None:
        return None


class AlertsInUaClient:
    """Polite cached client for https://api.alerts.in.ua/v2/iot/active_air_raid_alerts_by_oblast.json."""

    def __init__(
        self,
        token: str,
        *,
        url: str = ALERTS_IOT_URL,
        cache_ttl_seconds: float = 15.0,
        timeout: float = 10.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if not token.strip():
            raise ValueError("alerts.in.ua token must not be empty")
        self._token = token.strip()
        self._url = url
        # Soft rate limit of alerts.in.ua is 8-10 req/min; 15s floor caps us at 4 req/min.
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
            response = await self._client.get(self._url, headers=headers)
            if response.status_code == 304 and self._cached is not None:
                snap = AlertSnapshot(
                    region_alerts=dict(self._cached[1].region_alerts),
                    fetched_at=_now(),
                    is_stub=False,
                    available=True,
                )
                self._cached = (now_mono, snap)
                return snap
            response.raise_for_status()
            if lm := response.headers.get("Last-Modified"):
                self._last_modified = lm
            region_alerts = parse_alerts_payload(response.json())
            snap = AlertSnapshot(
                region_alerts=region_alerts,
                fetched_at=_now(),
                is_stub=False,
                available=True,
            )
            self._cached = (now_mono, snap)
            return snap
        except (httpx.HTTPError, ValueError) as exc:
            # Never log headers or token; keep cached snapshot if we have one, else report unavailable.
            logger.warning("alerts.in.ua fetch failed: %s", type(exc).__name__)
            if self._cached is not None:
                return self._cached[1]
            return AlertSnapshot(region_alerts={}, fetched_at=_now(), is_stub=False, available=False)


def build_alerts_client(
    token: str | None = None,
    *,
    cache_ttl_seconds: float = 15.0,
    transport: httpx.AsyncBaseTransport | None = None,
) -> AlertsClient:
    resolved = token if token is not None else os.environ.get("ALERTS_IN_UA_TOKEN", "")
    if resolved.strip():
        return AlertsInUaClient(resolved, cache_ttl_seconds=cache_ttl_seconds, transport=transport)
    return StubAlertsClient()
