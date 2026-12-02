from __future__ import annotations

import logging
from collections.abc import Iterator
from typing import Any
from urllib.parse import quote

import httpx
import pytest
from fastapi.testclient import TestClient

from server.address import YasnoAddressLookup, area_for, clean_query, split_id
from server.config import Settings
from server.http_client import PoliteFetcher, SourceBusy
from server.main import create_app
from server.storage import Storage

KYIV = {"region": "kyiv-city"}
DNIPRO = {"region": "dnipropetrovsk", "provider": "dtek-dnipropetrovsk"}


class FakeYasno:
    """Answers like the YASNO address directory did on 3 December 2026 (shapes checked live)."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.fail_with: int | None = None
        self.group_answer: Any = {"group": 13, "subgroup": 1}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.fail_with is not None:
            return httpx.Response(self.fail_with)
        name = request.url.path.rsplit("/", 1)[-1]
        params = request.url.params
        if name == "cities":
            cities = [{"id": 4, "value": "м. Верхньодніпровськ"}, {"id": 6, "value": "м. Дніпро"}]
            return httpx.Response(200, json=cities)
        if name == "streets":
            if "cityId" in params:
                return httpx.Response(200, json=[{"id": 916, "value": "вул. Набережна"}])
            return httpx.Response(
                200,
                json=[{"id": 561, "value": "вул. Набережно-Хрещатицька"}, {"id": 907, "value": "вул. Хрещатик"}],
                headers={"ETag": '"abc"'},
            )
        if name == "houses":
            return httpx.Response(200, json=[{"id": 41682, "value": "1"}, {"id": 41683, "value": "1/2"}])
        if name == "group":
            return httpx.Response(200, json=self.group_answer)
        return httpx.Response(404)

    def paths(self) -> list[str]:
        return [request.url.path.rsplit("/", 1)[-1] for request in self.requests]


@pytest.fixture
def yasno() -> FakeYasno:
    return FakeYasno()


def _make_client(storage: Storage, yasno: FakeYasno, **overrides: Any) -> Iterator[TestClient]:
    values: dict[str, Any] = {"scheduler_enabled": False, "min_host_interval": 0.0, "respect_robots": False}
    settings = Settings(**{**values, **overrides})
    fetcher = PoliteFetcher(settings, transport=httpx.MockTransport(yasno))
    app = create_app(settings, storage=storage, fetcher=fetcher)
    with TestClient(app) as client:
        yield client


@pytest.fixture
def client(storage: Storage, yasno: FakeYasno) -> Iterator[TestClient]:
    yield from _make_client(storage, yasno)


# ---- Kyiv: streets -> houses -> group --------------------------------------


def test_kyiv_chain(client: TestClient, yasno: FakeYasno) -> None:
    streets = client.post("/v1/address/search", json={**KYIV, "q": "Хрещ"})
    assert streets.status_code == 200
    assert streets.json()["streets"] == [
        {"id": "561", "name": "вул. Набережно-Хрещатицька"},
        {"id": "907", "name": "вул. Хрещатик"},
    ]
    assert "updated_at" in streets.json()

    houses = client.post("/v1/address/houses", json={**KYIV, "street_id": "907"})
    assert houses.json()["houses"] == [
        {"building_id": "907-41682", "number": "1"},
        {"building_id": "907-41683", "number": "1/2"},
    ]

    group = client.post("/v1/address/group", json={**KYIV, "building_id": "907-41682"})
    body = group.json()
    assert body["building_id"] == "907-41682"
    assert body["provider"] == "dtek-kyiv"
    assert [day["queue"] for day in body["days"]] == ["13.1"]
    assert body["days"][0]["date"] == body["updated_at"][:10]

    sent = [dict(request.url.params) for request in yasno.requests]
    assert sent[0] == {"regionId": "25", "dsoId": "902", "query": "Хрещ"}
    assert sent[1] == {"regionId": "25", "dsoId": "902", "streetId": "907"}
    assert sent[2] == {"regionId": "25", "dsoId": "902", "streetId": "907", "houseId": "41682"}
    assert all(request.method == "GET" for request in yasno.requests)
    assert all("SvitloPlaner" in request.headers["User-Agent"] for request in yasno.requests)


def test_house_filter_is_passed_on(client: TestClient, yasno: FakeYasno) -> None:
    client.post("/v1/address/houses", json={**KYIV, "street_id": "907", "q": " 10 "})
    assert dict(yasno.requests[0].url.params)["query"] == "10"


# ---- Dnipropetrovsk: cities first ------------------------------------------


def test_dnipro_chain_needs_city(client: TestClient, yasno: FakeYasno) -> None:
    cities = client.post("/v1/address/cities", json={**DNIPRO, "q": "Дніп"})
    assert {"id": "6", "name": "м. Дніпро"} in cities.json()["cities"]

    without_city = client.post("/v1/address/search", json={**DNIPRO, "q": "Набер"})
    assert without_city.status_code == 422
    assert without_city.json()["error"]["code"] == "city_required"

    streets = client.post("/v1/address/search", json={**DNIPRO, "q": "Набер", "city_id": "6"})
    assert streets.json()["streets"] == [{"id": "6-916", "name": "вул. Набережна"}]

    houses = client.post("/v1/address/houses", json={**DNIPRO, "street_id": "6-916"})
    assert houses.json()["houses"][0] == {"building_id": "6-916-41682", "number": "1"}

    group = client.post("/v1/address/group", json={**DNIPRO, "building_id": "6-916-41682"})
    assert group.json()["days"][0]["queue"] == "13.1"
    assert group.json()["provider"] == "dtek-dnipropetrovsk"

    assert dict(yasno.requests[-1].url.params) == {
        "regionId": "3", "dsoId": "301", "cityId": "6", "streetId": "916", "houseId": "41682",
    }


def test_cities_only_where_operator_has_them(client: TestClient) -> None:
    response = client.post("/v1/address/cities", json={**KYIV, "q": "Київ"})
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "no_cities"


def test_second_operator_of_dnipro_uses_its_own_directory(client: TestClient, yasno: FakeYasno) -> None:
    body = {"region": "dnipropetrovsk", "provider": "cek-dnipropetrovsk", "q": "Дніп"}
    assert client.post("/v1/address/cities", json=body).status_code == 200
    assert dict(yasno.requests[0].url.params)["dsoId"] == "303"


# ---- what is cached and what is not ----------------------------------------


def test_directories_are_cached_and_group_is_always_asked(client: TestClient, yasno: FakeYasno) -> None:
    for _ in range(3):
        client.post("/v1/address/search", json={**KYIV, "q": "Хрещ"})
        client.post("/v1/address/search", json={**KYIV, "q": "  хрещ "})
        client.post("/v1/address/houses", json={**KYIV, "street_id": "907"})
    assert yasno.paths() == ["streets", "houses"]

    for _ in range(2):
        client.post("/v1/address/group", json={**KYIV, "building_id": "907-41682"})
    assert yasno.paths() == ["streets", "houses", "group", "group"]


def test_group_change_is_seen_on_next_request(client: TestClient, yasno: FakeYasno) -> None:
    """The operator can move a building to another group overnight."""
    first = client.post("/v1/address/group", json={**KYIV, "building_id": "907-41682"}).json()
    yasno.group_answer = {"group": 27, "subgroup": 1}
    second = client.post("/v1/address/group", json={**KYIV, "building_id": "907-41682"}).json()
    assert (first["days"][0]["queue"], second["days"][0]["queue"]) == ("13.1", "27.1")


@pytest.mark.anyio
async def test_fetcher_keeps_nothing_about_lookup_requests(yasno: FakeYasno) -> None:
    settings = Settings(min_host_interval=0.0, respect_robots=False)
    fetcher = PoliteFetcher(settings, transport=httpx.MockTransport(yasno))
    lookup = YasnoAddressLookup(fetcher)
    area = area_for("kyiv-city", "dtek-kyiv")
    assert area is not None
    await lookup.streets(area, "Хрещ", None)
    await fetcher.aclose()
    # The fake answers with an ETag; a schedule poll would remember it, a lookup must not.
    assert fetcher._validators == {} and fetcher._cached_body == {}


# ---- validation and failures ------------------------------------------------


@pytest.mark.parametrize("query", ["", "Хр", "  a ", "\t\n\x00ab"])
def test_short_query_is_refused_without_asking_the_source(client: TestClient, yasno: FakeYasno, query: str) -> None:
    response = client.post("/v1/address/search", json={**KYIV, "q": query})
    assert response.status_code == 422
    assert yasno.requests == []


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/v1/address/houses", {**KYIV, "street_id": "907; DROP"}),
        ("/v1/address/houses", {**KYIV, "street_id": "6-916"}),
        ("/v1/address/group", {**KYIV, "building_id": "907"}),
        ("/v1/address/group", {**KYIV, "building_id": "1-2-3-4"}),
        ("/v1/address/group", {**KYIV, "building_id": "../../etc"}),
        ("/v1/address/group", {**DNIPRO, "building_id": "916-41682"}),
        ("/v1/address/search", {**DNIPRO, "q": "Набер", "city_id": "6&dsoId=1"}),
    ],
)
def test_bad_ids_never_reach_the_source(client: TestClient, yasno: FakeYasno, path: str, body: dict) -> None:
    response = client.post(path, json=body)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"
    assert yasno.requests == []


def test_regions_without_lookup(client: TestClient) -> None:
    lviv = client.post("/v1/address/search", json={"region": "lviv", "q": "Шевченка"})
    assert lviv.status_code == 404 and lviv.json()["error"]["code"] == "no_address_lookup"
    kherson = client.post("/v1/address/search", json={"region": "kherson", "q": "Шевченка"})
    assert kherson.status_code == 404 and kherson.json()["error"]["code"] == "no_auto_source"
    unknown = client.post("/v1/address/search", json={"region": "atlantis", "q": "Шевченка"})
    assert unknown.status_code == 404 and unknown.json()["error"]["code"] == "unknown_region"


@pytest.mark.parametrize("status", [403, 500, 503])
def test_source_failure_is_reported_without_the_typed_text(client: TestClient, yasno: FakeYasno, status: int) -> None:
    yasno.fail_with = status
    response = client.post("/v1/address/search", json={**KYIV, "q": "Хрещатик"})
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "lookup_failed"
    assert "Хрещатик" not in response.text and quote("Хрещатик") not in response.text


@pytest.mark.parametrize(
    "answer",
    [{"group": None, "subgroup": None}, {}, [], {"group": "13", "subgroup": 1}, {"group": 0}],
)
def test_building_without_group_is_a_failed_lookup(client: TestClient, yasno: FakeYasno, answer: Any) -> None:
    yasno.group_answer = answer
    response = client.post("/v1/address/group", json={**KYIV, "building_id": "907-41682"})
    assert response.status_code == 502


def test_group_without_subgroup(client: TestClient, yasno: FakeYasno) -> None:
    yasno.group_answer = {"group": 4, "subgroup": None}
    body = client.post("/v1/address/group", json={**KYIV, "building_id": "907-41682"}).json()
    assert body["days"][0]["queue"] == "4"


def test_get_is_not_allowed(client: TestClient) -> None:
    response = client.get("/v1/address/search", params={"region": "kyiv-city", "q": "Хрещатик"})
    assert response.status_code == 405
    assert response.json()["error"]["code"] == "method_not_allowed"


def test_rate_limit_per_client(storage: Storage, yasno: FakeYasno) -> None:
    client = next(_make_client(storage, yasno, address_limit=3))
    codes = [client.post("/v1/address/search", json={**KYIV, "q": "Хрещ"}).status_code for _ in range(5)]
    assert codes == [200, 200, 200, 429, 429]


# ---- politeness to the source -----------------------------------------------


@pytest.mark.anyio
async def test_lookup_is_refused_when_the_queue_is_too_long() -> None:
    settings = Settings(min_host_interval=30.0, respect_robots=False)
    fetcher = PoliteFetcher(settings, transport=httpx.MockTransport(lambda request: httpx.Response(200, json=[])))
    await fetcher.get("https://example.org/a")
    with pytest.raises(SourceBusy):
        await fetcher.get("https://example.org/b", conditional=False, max_wait=10.0)
    # Another host is not affected.
    assert (await fetcher.get("https://other.example.net/b", max_wait=10.0)).status == 200
    await fetcher.aclose()


def test_busy_source_gives_503(storage: Storage, yasno: FakeYasno) -> None:
    client = next(_make_client(storage, yasno, min_host_interval=30.0))
    assert client.post("/v1/address/search", json={**KYIV, "q": "Хрещ"}).status_code == 200
    busy = client.post("/v1/address/houses", json={**KYIV, "street_id": "907"})
    assert busy.status_code == 503
    assert busy.json()["error"]["code"] == "lookup_busy"
    assert yasno.paths() == ["streets"]


# ---- privacy ----------------------------------------------------------------


def test_typed_address_never_reaches_the_log(client: TestClient, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    client.post("/v1/address/search", json={**KYIV, "q": "Хрещатик"})
    client.post("/v1/address/houses", json={**KYIV, "street_id": "907", "q": "25А"})
    client.post("/v1/address/group", json={**KYIV, "building_id": "907-41682"})
    text = caplog.text
    for secret in ("Хрещатик", quote("Хрещатик"), "25А", "907-41682", "houseId", "streetId"):
        assert secret not in text, secret


def test_typed_address_is_not_stored(client: TestClient, storage: Storage) -> None:
    client.post("/v1/address/search", json={**KYIV, "q": "Хрещатик"})
    client.post("/v1/address/group", json={**KYIV, "building_id": "907-41682"})
    dump = "\n".join(storage._conn.iterdump())
    assert "Хрещатик" not in dump and "907-41682" not in dump and "41682" not in dump


# ---- flags for the client ---------------------------------------------------


def test_regions_tell_where_lookup_exists(client: TestClient) -> None:
    regions = {region["id"]: region for region in client.get("/v1/regions").json()["regions"]}
    assert regions["kyiv-city"]["address_lookup"] is True
    assert regions["kyiv-city"]["providers"][0]["address_needs_city"] is False
    assert regions["dnipropetrovsk"]["address_lookup"] is True
    assert all(provider["address_needs_city"] for provider in regions["dnipropetrovsk"]["providers"])
    assert regions["lviv"]["address_lookup"] is False
    assert regions["kherson"]["address_lookup"] is False


def test_helpers() -> None:
    assert clean_query("  вул.\tХрещатик \n") == "вул. Хрещатик"
    assert len(clean_query("я" * 500)) == 60
    assert split_id("6-916-41682", 3) == [6, 916, 41682]
    for bad in ("", "a-1", "1--2", "1-2-3-4", " 1", "1 "):
        with pytest.raises(ValueError):
            split_id(bad, 2)
    with pytest.raises(ValueError):
        split_id("907", 2)
