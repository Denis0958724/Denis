from __future__ import annotations

from collections.abc import Iterator
from datetime import date

import pytest
from fastapi.testclient import TestClient
from helpers import FIXTURES, kyiv

from server.config import Settings
from server.ingest import ingest
from server.main import create_app
from server.parsers import dnipropetrovsk_yasno, kyiv_yasno
from server.storage import Storage

KYIV_DIR = FIXTURES / "kyiv-city"
DNIPRO_DIR = FIXTURES / "dnipropetrovsk"


@pytest.fixture
def client(storage: Storage) -> Iterator[TestClient]:
    ingest(
        kyiv_yasno.parser,
        (KYIV_DIR / "kyiv_yasno_20261202_2327_emergency_reconstructed.json").read_bytes(),
        kyiv(2026, 12, 2, 23, 27),
        storage,
    )
    ingest(
        kyiv_yasno.parser,
        (KYIV_DIR / "kyiv_yasno_20261202_2342.json").read_bytes(),
        kyiv(2026, 12, 2, 23, 42),
        storage,
    )
    ingest(
        dnipropetrovsk_yasno.cek_parser,
        (DNIPRO_DIR / "dnipropetrovsk_yasno_cek_20261202_2342.json").read_bytes(),
        kyiv(2026, 12, 2, 23, 42),
        storage,
    )
    storage.log_fetch("kyiv_yasno", kyiv(2026, 12, 2, 23, 42), ok=True, http_status=200, schedules=120)
    app = create_app(Settings(scheduler_enabled=False), storage=storage)
    with TestClient(app) as test_client:
        yield test_client


def test_health(client: TestClient) -> None:
    body = client.get("/v1/health").json()
    assert body["status"] == "ok"
    assert body["version"]
    assert body["time"].endswith(("+02:00", "+03:00"))


def test_regions_list(client: TestClient) -> None:
    body = client.get("/v1/regions").json()
    regions = {region["id"]: region for region in body["regions"]}
    assert len(regions) == 26
    assert body["regions"][0]["id"] == "kyiv-city"
    assert "updated_at" in body

    kyiv_city = regions["kyiv-city"]
    assert kyiv_city["coverage"] == "auto"
    assert kyiv_city["name_uk"] == "м. Київ"
    assert len(kyiv_city["queues"]) == 60
    assert kyiv_city["queues"][:3] == ["1.1", "2.1", "3.1"]
    provider = kyiv_city["providers"][0]
    assert provider["id"] == "dtek-kyiv"
    assert provider["source_label_uk"] == "ДТЕК Київські електромережі, дані YASNO"
    assert provider["updated_at"] == "2026-12-02T23:42:00+02:00"

    dnipro = regions["dnipropetrovsk"]
    assert [p["id"] for p in dnipro["providers"]] == ["dtek-dnipropetrovsk", "cek-dnipropetrovsk"]
    assert dnipro["providers"][1]["queues"][:2] == ["1.1", "1.2"]

    assert regions["kherson"]["coverage"] == "manual"
    assert regions["kherson"]["providers"] == []
    assert regions["lviv"]["coverage"] == "auto"
    assert regions["lviv"]["providers"][0]["id"] == "oblenergo-lviv"
    auto = sorted(region["id"] for region in body["regions"] if region["coverage"] == "auto")
    assert auto == [
        "cherkasy",
        "chernivtsi",
        "dnipropetrovsk",
        "ivano-frankivsk",
        "kharkiv",
        "khmelnytskyi",
        "kyiv-city",
        "lviv",
        "mykolaiv",
        "rivne",
        "zaporizhzhia",
    ]
    assert regions["crimea"]["available"] is False


def test_regions_default_queues_on_empty_db(storage: Storage) -> None:
    app = create_app(Settings(scheduler_enabled=False), storage=storage)
    with TestClient(app) as empty_client:
        body = empty_client.get("/v1/regions").json()
    regions = {region["id"]: region for region in body["regions"]}
    assert len(regions["kyiv-city"]["queues"]) == 60
    assert regions["kyiv-city"]["queues"][0] == "1.1"
    assert regions["kyiv-city"]["queues"][-1] == "60.1"
    dnipro_providers = {p["id"]: p for p in regions["dnipropetrovsk"]["providers"]}
    assert len(dnipro_providers["dtek-dnipropetrovsk"]["queues"]) == 18
    assert dnipro_providers["dtek-dnipropetrovsk"]["queues"][-1] == "18.1"
    assert len(dnipro_providers["cek-dnipropetrovsk"]["queues"]) == 12
    assert dnipro_providers["cek-dnipropetrovsk"]["queues"][:2] == ["1.1", "1.2"]
    assert regions["chernivtsi"]["queues"] == [str(i) for i in range(1, 13)]
    for rid in ("cherkasy", "ivano-frankivsk", "kharkiv", "khmelnytskyi", "lviv", "mykolaiv", "rivne", "zaporizhzhia"):
        assert len(regions[rid]["queues"]) == 12
        assert regions[rid]["queues"][0] == "1.1"
        assert regions[rid]["queues"][-1] == "6.2"
        assert regions[rid]["providers"][0]["queues"] == regions[rid]["queues"]


def test_schedule_for_queue(client: TestClient) -> None:
    params = {"region": "kyiv-city", "queue": "1.1", "from": "2026-12-02", "days": 2}
    response = client.get("/v1/schedule", params=params)
    assert response.status_code == 200
    body = response.json()
    assert body["region"] == "kyiv-city"
    assert body["provider"] == "dtek-kyiv"
    assert body["queue"] == "1.1"
    assert body["updated_at"] == "2026-12-02T23:42:00+02:00"
    assert body["version_hash"].startswith("sha256:")
    assert [day["date"] for day in body["days"]] == ["2026-12-02", "2026-12-03"]

    today = body["days"][0]
    assert today["status"] == "schedule"
    assert today["kind"] == "official"
    assert today["slots"][0] == {"start": "00:00", "end": "05:00", "state": "off"}
    assert today["slots"][-1] == {"start": "19:00", "end": "24:00", "state": "off"}
    assert today["fetched_at"] == "2026-12-02T23:42:00+02:00"
    assert today["version_hash"].startswith("sha256:")
    # The day was in emergency mode before: the client can show "змінено о 23:42".
    assert today["changed_at"] == "2026-12-02T23:42:00+02:00"
    assert today["previous_status"] == "emergency"
    assert today["previous_slots"] == []


def test_schedule_range_and_missing_days(client: TestClient) -> None:
    one = client.get("/v1/schedule", params={"region": "kyiv-city", "queue": "1.1", "from": "2026-12-03", "days": 1})
    assert [day["date"] for day in one.json()["days"]] == ["2026-12-03"]

    later = client.get("/v1/schedule", params={"region": "kyiv-city", "queue": "1.1", "from": "2026-12-20", "days": 3})
    assert later.status_code == 200
    assert later.json()["days"] == []
    assert later.json()["updated_at"] is None


def test_schedule_with_second_provider(client: TestClient) -> None:
    params = {"region": "dnipropetrovsk", "queue": "1.2", "from": "2026-12-02", "days": 2}
    default = client.get("/v1/schedule", params=params).json()
    assert default["provider"] == "dtek-dnipropetrovsk"
    assert default["days"] == []

    cek = client.get("/v1/schedule", params={**params, "provider": "cek-dnipropetrovsk"}).json()
    assert [day["status"] for day in cek["days"]] == ["schedule", "waiting"]
    assert cek["days"][1]["slots"] == []
    assert cek["days"][0]["changed_at"] is None


def test_history(client: TestClient) -> None:
    body = client.get(
        "/v1/schedule/history", params={"region": "kyiv-city", "queue": "1.1", "date": "2026-12-02"}
    ).json()
    assert [version["status"] for version in body["versions"]] == ["emergency", "schedule"]
    assert [version["is_current"] for version in body["versions"]] == [False, True]
    assert body["versions"][0]["fetched_at"] == "2026-12-02T23:27:00+02:00"
    assert body["date"] == "2026-12-02"


def test_errors_use_contract_shape(client: TestClient) -> None:
    unknown = client.get("/v1/schedule", params={"region": "atlantis", "queue": "1.1"})
    assert unknown.status_code == 404
    assert unknown.json() == {"error": {"code": "unknown_region", "message": "unknown region 'atlantis'"}}

    no_source = client.get("/v1/schedule", params={"region": "kherson", "queue": "1.1"})
    assert no_source.status_code == 404
    assert no_source.json()["error"]["code"] == "no_auto_source"

    wrong_provider = client.get("/v1/schedule", params={"region": "kyiv-city", "queue": "1.1", "provider": "cek"})
    assert wrong_provider.json()["error"]["code"] == "unknown_provider"

    missing = client.get("/v1/schedule", params={"region": "kyiv-city"})
    assert missing.status_code == 422
    assert missing.json()["error"]["code"] == "invalid_request"
    assert "queue" in missing.json()["error"]["message"]

    too_long = client.get("/v1/schedule", params={"region": "kyiv-city", "queue": "1.1", "days": 60})
    assert too_long.status_code == 422

    not_found = client.get("/v1/nothing")
    assert not_found.status_code == 404
    assert not_found.json()["error"]["code"] == "not_found"


def test_sources(client: TestClient) -> None:
    body = client.get("/v1/sources").json()
    by_id = {source["source_id"]: source for source in body["sources"]}
    assert by_id["kyiv_yasno"]["last_attempt_ok"] is True
    assert by_id["kyiv_yasno"]["last_success_at"] == "2026-12-02T23:42:00+02:00"
    assert by_id["dnipropetrovsk_yasno_cek"]["last_attempt_at"] is None


def test_push_subscribe_and_unsubscribe(client: TestClient, storage: Storage) -> None:
    expo = {
        "kind": "expo",
        "token": "ExponentPushToken[xxxxxxxxxxxxxxxxxxxxxx]",
        "region": "kyiv-city",
        "queue": "3.1",
        "lang": "en",
        "lead_minutes": 30,
    }
    assert client.post("/v1/push/subscribe", json=expo).status_code == 204
    subscriptions = storage.subscriptions_for("kyiv-city", "dtek-kyiv", "3.1")
    assert [(s.kind, s.lang) for s in subscriptions] == [("expo", "en")]

    web = {
        "kind": "webpush",
        "subscription": {
            "endpoint": "https://fcm.googleapis.com/fcm/send/abcdef0123456789",
            "keys": {"p256dh": "BPublicKeyExample0123456789", "auth": "authsecret0123"},
        },
        "region": "kyiv-city",
        "queue": "3.1",
    }
    assert client.post("/v1/push/subscribe", json=web).status_code == 204
    assert len(storage.subscriptions_for("kyiv-city", "dtek-kyiv", "3.1")) == 2

    removed = client.request("DELETE", "/v1/push/subscribe", json={"kind": "expo", "token": expo["token"]})
    assert removed.status_code == 204
    left = storage.subscriptions_for("kyiv-city", "dtek-kyiv", "3.1")
    assert [s.kind for s in left] == ["webpush"]
    assert left[0].keys == {"p256dh": "BPublicKeyExample0123456789", "auth": "authsecret0123"}


def test_push_subscribe_validation(client: TestClient) -> None:
    no_token = client.post("/v1/push/subscribe", json={"kind": "expo", "region": "kyiv-city", "queue": "3.1"})
    assert no_token.status_code == 422
    assert no_token.json()["error"]["code"] == "invalid_request"

    bad_region = client.post(
        "/v1/push/subscribe",
        json={"kind": "expo", "token": "ExponentPushToken[xxxxxxxx]", "region": "atlantis", "queue": "3.1"},
    )
    assert bad_region.status_code == 404

    insecure = client.post(
        "/v1/push/subscribe",
        json={
            "kind": "webpush",
            "subscription": {
                "endpoint": "http://push.example.org/send/abcdef0123456789",
                "keys": {"p256dh": "BPublicKeyExample0123456789", "auth": "authsecret0123"},
            },
            "region": "kyiv-city",
            "queue": "3.1",
        },
    )
    assert insecure.status_code == 422


def test_openapi_describes_the_contract(client: TestClient) -> None:
    schema = client.get("/openapi.json").json()
    assert set(schema["paths"]) >= {
        "/v1/health",
        "/v1/regions",
        "/v1/schedule",
        "/v1/schedule/history",
        "/v1/push/subscribe",
        "/v1/catalog/devices",
        "/v1/outage/status",
        "/v1/outage/report",
    }
    day = schema["components"]["schemas"]["ScheduleDay"]["properties"]
    contract_fields = {
        "region", "provider", "queue", "date", "status", "slots", "source_url", "fetched_at", "version_hash", "kind",
    }
    assert contract_fields <= set(day)


def test_device_catalog_endpoint(client: TestClient) -> None:
    res = client.get("/v1/catalog/devices")
    assert res.status_code == 200
    body = res.json()
    assert body["schema_version"] == 1
    assert isinstance(body["items"], list)
    assert len(body["items"]) >= 1
    assert "updated_at" in body
    first = body["items"][0]
    assert {"id", "brand", "model", "type", "source_url"} <= set(first)


def test_changes_today_counts_replacements(storage: Storage) -> None:
    today = kyiv(2026, 12, 2).date()
    assert today == date(2026, 12, 2)
    assert storage.changes_count("kyiv-city", "dtek-kyiv", "1.1", today) == 0
