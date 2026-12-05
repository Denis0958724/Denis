"""Checks for the device catalog (T-042, owner opencode-v3k8 from 2026-12-03).

The catalog is served to the app through GET /catalog/devices and feeds the priors of
personal_energy, so the rules from docs/DATA_CATALOG.md are enforced here: every entry needs a
source and a check date, no estimates (null instead), types limited to the model 1 classes, and
status must match the number of entries.
"""
from __future__ import annotations

import json
import re
from datetime import date
from urllib.parse import urlparse

import pytest

from server.api import DEVICE_CATALOG_PATH

# Canonical classes of model 1: ml/DATA_CONTRACT.md, app/src/domain/types.ts, docs/CONTRACTS.md.
TYPES = {
    "powerbank",
    "power_station",
    "laptop",
    "smartphone",
    "tablet",
    "router",
    "ups",
    "rechargeable_lamp",
    "battery_12v",
    "other",
}
# Manufacturer domains only: the catalog cites the official product support pages.
OFFICIAL_DOMAINS = {
    "logicpower.ua",
    "tp-link.com",
    "anker.com",
    "mi.com",
    "bluettipower.com",
    "ecoflow.com",
    "jackery.com",
    "baseus.com",
    "ugreen.com",
}
# Text of the fields the API returns to the app: no internal identifiers, review history or AI wording.
FORBIDDEN_PRODUCT_TEXT = [
    re.compile(r"T-\d{3}"),  # task ids
    re.compile(r"\b(q7d2|b6k2|h7w2|c5r1|claude|deepseek|opencode|antigravity)\b", re.IGNORECASE),
    re.compile(r"(ревью|исправлен|раньше)", re.IGNORECASE),
    re.compile(r"\bsmart\b", re.IGNORECASE),
    re.compile(r"\b(AI|ML)\b"),
    re.compile(r"[\U0001F300-\U0001FAFF]"),  # emoji
]
NUM_FIELDS = ("capacity_mah", "capacity_wh", "input_max_w", "output_max_w", "ac_output_w",
              "ac_output_peak_w", "led_count")
SLUG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
PRODUCT_TEXT_FIELDS = ("brand", "model", "notes")


def load() -> dict:
    return json.loads(DEVICE_CATALOG_PATH.read_text(encoding="utf-8"))


def test_file_shape() -> None:
    data = load()
    assert isinstance(data.get("schema_version"), int)
    assert data.get("status") in {"partial", "complete"}, "status must say partial or complete"
    assert isinstance(data.get("items"), list) and data["items"], "the catalog has no entries"


def test_every_entry_is_well_formed() -> None:
    items = load()["items"]
    seen: set[str] = set()
    for it in items:
        i = it.get("id")
        assert isinstance(i, str) and SLUG.match(i), f"id {i!r} is not a slug"
        assert i not in seen, f"duplicate id {i}"
        seen.add(i)
        for field in ("brand", "model", "type", "source_url", "source_checked", "notes"):
            assert isinstance(it.get(field), str) and it[field].strip(), f"{i}: {field} is empty"
        assert it["type"] in TYPES, f"{i}: type {it['type']!r} is not a model 1 class"
        for field in NUM_FIELDS:
            value = it.get(field)
            assert value is None or (isinstance(value, (int, float)) and not isinstance(value, bool)), \
                f"{i}: {field} is neither null nor a number"
        assert it["capacity_wh"] is None or it["capacity_wh"] > 0, f"{i}: capacity_wh is not positive"
        assert it["capacity_mah"] is None or it["capacity_mah"] > 0, f"{i}: capacity_mah is not positive"
        assert it["led_count"] is None or 2 <= it["led_count"] <= 5, f"{i}: led_count must be 2..5 or null"
        assert it["input_max_w"] is None or it["input_max_w"] > 0, f"{i}: input_max_w is not positive"
        assert it["output_max_w"] is None or it["output_max_w"] > 0, f"{i}: output_max_w is not positive"
        if it["ac_output_peak_w"] is not None:
            assert it["ac_output_w"] is not None and it["ac_output_peak_w"] >= it["ac_output_w"], \
                f"{i}: the AC peak is below the rated AC output"


def test_every_entry_has_an_official_source_and_a_recent_check() -> None:
    for it in load()["items"]:
        url = it["source_url"]
        assert url.startswith("https://"), f"{it['id']}: source_url {url!r} is not https"
        host = (urlparse(url).hostname or "").lower()
        assert any(host == d or host.endswith("." + d) for d in OFFICIAL_DOMAINS), \
            f"{it['id']}: source host {host!r} is not a manufacturer domain"
        checked = it["source_checked"]
        assert re.match(r"^\d{4}-\d{2}-\d{2}$", checked), f"{it['id']}: source_checked {checked!r}"
        day = date.fromisoformat(checked)
        assert day >= date(2026, 11, 1), f"{it['id']}: source_checked {checked} is older than the project"


def test_the_api_returns_no_internal_or_forbidden_product_text() -> None:
    """The user-facing projection of the live GET /v1/catalog/devices answer reads as product facts only.

    brand, model and notes are text the app can show; id (catalogId stored with a device) and source_url are
    technical fields that are never displayed, so they keep the manufacturer's slugs (docs/DATA_CATALOG.md).
    """
    from fastapi.testclient import TestClient

    from server.main import create_app

    with TestClient(create_app()) as client:
        r = client.get("/v1/catalog/devices")
    assert r.status_code == 200, r.text
    body = r.json()
    texts = [str(body.get("status_note") or "")]
    texts += [str(it.get(field) or "") for it in body["items"] for field in PRODUCT_TEXT_FIELDS]
    for text in texts:
        for pattern in FORBIDDEN_PRODUCT_TEXT:
            match = pattern.search(text)
            assert match is None, f"product-facing text {text!r} contains {match.group(0)!r}"


def test_output_max_w_is_one_port_not_the_sum() -> None:
    """output_max_w is the most powerful single USB/DC output; a total named as such never fills it."""
    total = re.compile(r"суммарно\s+(\d+(?:[.,]\d+)?)\s*Вт", re.IGNORECASE)
    for it in load()["items"]:
        value = it.get("output_max_w")
        if value is None:
            continue
        for m in total.finditer(it["notes"]):
            assert float(m.group(1).replace(",", ".")) != float(value), \
                f"{it['id']}: output_max_w {value} equals the total named in notes"


def test_status_matches_the_number_of_entries() -> None:
    data = load()
    if data["status"] == "complete":
        assert len(data["items"]) >= 60, f"status complete but {len(data['items'])} entries"
    else:
        assert len(data["items"]) < 60


def test_api_returns_what_the_file_holds() -> None:
    from fastapi.testclient import TestClient

    from server.main import create_app

    data = load()
    with TestClient(create_app()) as client:
        r = client.get("/v1/catalog/devices")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["items"] == data["items"], "the endpoint does not return the file contents"
    assert body["schema_version"] == data["schema_version"]
    assert body["updated_at"], "the endpoint must report the file time"


@pytest.mark.parametrize("field", NUM_FIELDS)
def test_a_number_field_is_null_or_a_number(field: str) -> None:
    """Pins the rule that estimates never enter the catalog: null, not a guessed number."""
    for it in load()["items"]:
        value = it.get(field)
        assert value is None or isinstance(value, (int, float)), f"{it['id']}: {field} = {value!r}"
