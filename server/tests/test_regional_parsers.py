"""Fixture and edge-case tests for regional parsers (T-025)."""

from __future__ import annotations

import json
from datetime import date

import httpx
import pytest

from server.config import Settings
from server.http_client import PoliteFetcher
from server.ingest import ingest, poll_source
from server.models import ScheduleStatus, SlotState, covers_whole_day
from server.parsers import (
    cherkasy_oblenergo,
    chernivtsi_cv,
    ivano_frankivsk_oe,
    kharkiv_rss,
    khmelnytskyi_hoe,
    kyiv_oblast_dtek,
    lviv_loe,
    mykolaiv_mk,
    odesa_dtek,
    rivne_roe,
    zaporizhzhia_zoe,
)
from server.parsers._text_utils import (
    STANDARD_12_QUEUES,
    detect_special_day_notice,
    extract_intervals,
    infer_year,
    parse_uk_date,
)
from server.parsers.base import ParseError, SourceParser
from server.regions import REGIONS_BY_ID
from server.storage import Storage
from server.tests.helpers import FIXTURES, kyiv

FETCHED = kyiv(2026, 12, 2, 23, 40)

ALL_REGIONAL_PARSERS: list[tuple[SourceParser, str]] = [
    (kyiv_oblast_dtek.parser, "kyiv-oblast/dtek_mirror_20261202.json"),
    (odesa_dtek.parser, "odesa/dtek_mirror_20261202.json"),
    (lviv_loe.parser, "lviv/loe_menus_20261202.json"),
    (kharkiv_rss.parser, "kharkiv/rss_20261202.xml"),
    (zaporizhzhia_zoe.parser, "zaporizhzhia/zoe_outage_20261202.html"),
    (mykolaiv_mk.parser, "mykolaiv/active_20261202.json"),
    (rivne_roe.parser, "rivne/roe_disconnections_20261202.html"),
    (chernivtsi_cv.parser, "chernivtsi/cv_shutdowns_20261202.html"),
    (khmelnytskyi_hoe.parser, "khmelnytskyi/hoe_page_20261202.html"),
    (cherkasy_oblenergo.parser, "cherkasy/post_dec3_20261202.json"),
]


def _by_day_queue(schedules):
    return {(s.date, s.queue): s for s in schedules}


@pytest.mark.parametrize(("parser", "fixture_rel"), ALL_REGIONAL_PARSERS)
def test_fixture_parses_valid_schedules_and_ingests(
    parser: SourceParser,
    fixture_rel: str,
    storage: Storage,
) -> None:
    assert parser.info.region in REGIONS_BY_ID
    raw = (FIXTURES / fixture_rel).read_bytes()
    schedules = parser.parse(raw, FETCHED)
    assert len(schedules) >= 12

    seen_keys: set[tuple[date, str]] = set()
    for item in schedules:
        assert item.region == parser.info.region
        assert item.provider == parser.info.provider
        assert item.status == ScheduleStatus.schedule
        assert covers_whole_day(item.slots)
        assert item.version_hash.startswith("sha256:")
        key = (item.date, item.queue)
        assert key not in seen_keys, f"duplicate schedule for {key}"
        seen_keys.add(key)

    count, events = ingest(parser, raw, FETCHED, storage)
    assert count == len(schedules)
    assert len(events) == len(schedules)

    # Re-ingesting identical raw bytes produces zero change events.
    count2, events2 = ingest(parser, raw, FETCHED, storage)
    assert count2 == len(schedules)
    assert events2 == []


def test_kyiv_oblast_dtek_exact_slots() -> None:
    raw = (FIXTURES / "kyiv-oblast/dtek_mirror_20261202.json").read_bytes()
    schedules = _by_day_queue(kyiv_oblast_dtek.parser.parse(raw, FETCHED))
    assert len(schedules) == 24  # 12 queues x 2 days

    q11 = schedules[(date(2026, 12, 2), "1.1")]
    # Hour 3 = "second" -> 02:30-03:00 off; hours 4..7 = "no" -> 03:00-07:00 off => merged 02:30-07:00
    # Hour 14 = "second" -> 13:30-14:00 off; hours 15..21 = "no" -> 14:00-21:00 off => merged 13:30-21:00
    off = [(s.start, s.end) for s in q11.slots if s.state == SlotState.off]
    assert off == [("02:30", "07:00"), ("13:30", "21:00")]
    assert q11.source_updated_at == kyiv(2026, 12, 2, 22, 7)


def test_dtek_mirror_unknown_cell_becomes_maybe_never_on() -> None:
    payload = {
        "lastUpdated": "2026-12-02T20:00:00Z",
        "fact": {
            "update": "02.12.2026 22:00",
            "data": {
                "1796162400": {
                    "GPV1.1": {
                        "1": "first",
                        "2": "mfirst",
                        "3": "msecond",
                        "4": "brand_new_code",
                        **{str(h): "yes" for h in range(5, 25)},
                    }
                }
            },
        },
    }
    res = odesa_dtek.parser.parse(json.dumps(payload).encode("utf-8"), FETCHED)
    assert len(res) == 1
    slots = [(s.start, s.end, s.state) for s in res[0].slots]
    assert slots[:6] == [
        ("00:00", "00:30", SlotState.off),
        ("00:30", "01:00", SlotState.on),
        ("01:00", "01:30", SlotState.maybe),
        ("01:30", "02:30", SlotState.on),
        ("02:30", "04:00", SlotState.maybe),
        ("04:00", "24:00", SlotState.on),
    ]


def test_odesa_dtek_exact_counts() -> None:
    raw = (FIXTURES / "odesa/dtek_mirror_20261202.json").read_bytes()
    schedules = _by_day_queue(odesa_dtek.parser.parse(raw, FETCHED))
    assert len(schedules) == 24
    assert (date(2026, 12, 2), "6.2") in schedules
    assert (date(2026, 12, 3), "1.1") in schedules
    assert schedules[(date(2026, 12, 2), "1.1")].source_updated_at == kyiv(2026, 12, 2, 22, 56)


def test_lviv_loe_exact_slots() -> None:
    raw = (FIXTURES / "lviv/loe_menus_20261202.json").read_bytes()
    schedules = _by_day_queue(lviv_loe.parser.parse(raw, FETCHED))
    assert len(schedules) == 24

    today_32 = schedules[(date(2026, 12, 2), "3.2")]
    assert [(s.start, s.end) for s in today_32.slots if s.state == SlotState.off] == [("15:30", "17:00")]
    assert today_32.source_updated_at == kyiv(2026, 12, 2, 19, 18)

    tomorrow_11 = schedules[(date(2026, 12, 3), "1.1")]
    assert [(s.start, s.end) for s in tomorrow_11.slots if s.state == SlotState.off] == [("08:00", "11:30")]
    assert tomorrow_11.source_updated_at == kyiv(2026, 12, 2, 20, 44)


def test_lviv_loe_emergency_and_no_outages() -> None:
    emergency_payload = {
        "hydra:member": [
            {
                "menuItems": [
                    {
                        "name": "Today",
                        "rawHtml": "<p>Графік на 03.12.2026</p><p>Застосовано аварійні відключення.</p>",
                    }
                ]
            }
        ]
    }
    res = lviv_loe.parser.parse(json.dumps(emergency_payload).encode("utf-8"), FETCHED)
    assert len(res) == 12
    assert all(s.status == ScheduleStatus.emergency and s.slots == [] for s in res)

    clear_payload = {
        "hydra:member": [
            {
                "menuItems": [
                    {
                        "name": "Today",
                        "rawHtml": "<p>Графік погодинних відключень на 03.12.2026</p>"
                        "<p>Група 1.1. Електроенергія є.</p>",
                    }
                ]
            }
        ]
    }
    res_clear = lviv_loe.parser.parse(json.dumps(clear_payload).encode("utf-8"), FETCHED)
    assert len(res_clear) == 1
    assert [(s.start, s.end, s.state) for s in res_clear[0].slots] == [("00:00", "24:00", SlotState.on)]


def test_kharkiv_rss_exact_slots() -> None:
    raw = (FIXTURES / "kharkiv/rss_20261202.xml").read_bytes()
    schedules = _by_day_queue(kharkiv_rss.parser.parse(raw, FETCHED))
    assert (date(2026, 12, 2), "1.1") in schedules
    assert (date(2026, 12, 3), "1.1") in schedules

    q11_dec3 = schedules[(date(2026, 12, 3), "1.1")]
    off = [(s.start, s.end) for s in q11_dec3.slots if s.state == SlotState.off]
    assert off == [("09:30", "12:00"), ("13:00", "20:00"), ("21:00", "24:00")]


def test_zaporizhzhia_zoe_picks_latest_update_per_day() -> None:
    raw = (FIXTURES / "zaporizhzhia/zoe_outage_20261202.html").read_bytes()
    schedules = _by_day_queue(zaporizhzhia_zoe.parser.parse(raw, FETCHED))
    days = {d for d, _ in schedules}
    assert date(2026, 12, 3) in days
    assert date(2026, 12, 2) in days
    assert len(days) <= 3

    # Dec 2 has 7 updates; the newest one (15:37) has queue 3.1: 00:00-00:30, 15:30-16:30, 20:30-24:00
    # (earlier 23:22 update had 11:30-16:30).
    dec2_31 = schedules[(date(2026, 12, 2), "3.1")]
    off = [(s.start, s.end) for s in dec2_31.slots if s.state == SlotState.off]
    assert off == [("00:00", "00:30"), ("15:30", "16:30"), ("20:30", "24:00")]
    assert dec2_31.source_updated_at == kyiv(2026, 12, 2, 15, 37)

    dec3_11 = schedules[(date(2026, 12, 3), "1.1")]
    off3 = [(s.start, s.end) for s in dec3_11.slots if s.state == SlotState.off]
    assert off3 == [("00:00", "00:30"), ("11:30", "16:30"), ("20:30", "24:00")]


def test_mykolaiv_mk_exact_slots_and_probably_off() -> None:
    raw = (FIXTURES / "mykolaiv/active_20261202.json").read_bytes()
    schedules = _by_day_queue(mykolaiv_mk.parser.parse(raw, FETCHED))
    assert len(schedules) == 24  # 12 queues x 2 active days (Dec 2, Dec 3)
    assert (date(2026, 12, 2), "3.2") in schedules
    assert (date(2026, 12, 3), "1.1") in schedules
    # Verify PROBABLY_OFF maps to maybe, not on or off.
    has_maybe = any(s.state == SlotState.maybe for item in schedules.values() for s in item.slots)
    has_off = any(s.state == SlotState.off for item in schedules.values() for s in item.slots)
    assert has_maybe and has_off


def test_rivne_roe_exact_slots() -> None:
    raw = (FIXTURES / "rivne/roe_disconnections_20261202.html").read_bytes()
    schedules = _by_day_queue(rivne_roe.parser.parse(raw, FETCHED))
    assert len(schedules) == 24

    dec2_11 = schedules[(date(2026, 12, 2), "1.1")]
    assert [(s.start, s.end) for s in dec2_11.slots if s.state == SlotState.off] == [("14:00", "18:00")]
    assert dec2_11.source_updated_at == kyiv(2026, 12, 2, 23, 30)

    dec3_52 = schedules[(date(2026, 12, 3), "5.2")]
    assert [(s.start, s.end) for s in dec3_52.slots if s.state == SlotState.off] == [("08:00", "12:00")]


def test_chernivtsi_cv_exact_slots_and_unknown_token() -> None:
    raw = (FIXTURES / "chernivtsi/cv_shutdowns_20261202.html").read_bytes()
    schedules = _by_day_queue(chernivtsi_cv.parser.parse(raw, FETCHED))
    assert len(schedules) == 12

    g1 = schedules[(date(2026, 12, 2), "1")]
    # Group 1 starts with 16 x "з" (00:00-08:00 on), then 4 x "в" (08:00-10:00 off), then "мз" (10:00-10:30 maybe).
    assert [(s.start, s.end, s.state) for s in g1.slots[:3]] == [
        ("00:00", "08:00", SlotState.on),
        ("08:00", "10:00", SlotState.off),
        ("10:00", "10:30", SlotState.maybe),
    ]
    assert g1.source_updated_at == kyiv(2026, 12, 2, 23, 30)

    # Unknown token in HTML cell must map to maybe, never on.
    cells = "<u>з</u>" * 47 + "<span>?</span>"
    sample = (
        '<html><body>Графік погодинних відключень 03.12.2026'
        f'<div id="inf1" data-id="1">{cells}</div></body></html>'
    )
    res = chernivtsi_cv.parser.parse(sample.encode("utf-8"), FETCHED)
    assert res[0].slots[-1].state == SlotState.maybe
    assert (res[0].slots[-1].start, res[0].slots[-1].end) == ("23:30", "24:00")


@pytest.mark.parametrize(("parser", "_fixture_rel"), ALL_REGIONAL_PARSERS)
def test_parsers_reject_garbage_with_parse_error(parser: SourceParser, _fixture_rel: str) -> None:
    with pytest.raises(ParseError):
        parser.parse(b"<html>not a schedule</html>", FETCHED)


def test_text_utils_year_rollover_and_midnight() -> None:
    assert infer_year(1, 2, date(2026, 12, 31)) == date(2027, 1, 2)
    assert infer_year(12, 30, date(2027, 1, 1)) == date(2026, 12, 30)
    assert parse_uk_date("Графік на 3 Грудня", date(2026, 12, 2)) == date(2026, 12, 3)
    assert extract_intervals("21:00 - 00:00") == [(21 * 60, 24 * 60)]


def test_provider_ids_follow_oblenergo_region_scheme() -> None:
    expected = {
        lviv_loe.parser: "oblenergo-lviv",
        kharkiv_rss.parser: "oblenergo-kharkiv",
        zaporizhzhia_zoe.parser: "oblenergo-zaporizhzhia",
        mykolaiv_mk.parser: "oblenergo-mykolaiv",
        rivne_roe.parser: "oblenergo-rivne",
        chernivtsi_cv.parser: "oblenergo-chernivtsi",
        khmelnytskyi_hoe.parser: "oblenergo-khmelnytskyi",
        cherkasy_oblenergo.parser: "oblenergo-cherkasy",
    }
    for parser, provider_id in expected.items():
        assert parser.info.provider == provider_id


def test_cherkasy_slug_selection_and_partial_update_merge() -> None:
    raw_list = (FIXTURES / "cherkasy/posts_list_20261202.json").read_bytes()
    slugs = cherkasy_oblenergo.select_gpv_slugs(raw_list, max_posts=5)
    assert "hrafik-pohodynnykh-vidklyuchen-hpv-na-3-hrudnya" in slugs
    assert "onovleno-hrafik-pohodynnykh-vidklyuchen-hpv-na-2-hrudnya" in slugs
    assert all("potuzhnosti-hop" not in s for s in slugs)

    dec3 = json.loads((FIXTURES / "cherkasy/post_dec3_20261202.json").read_text("utf-8"))
    dec2_base = json.loads((FIXTURES / "cherkasy/post_dec2_base_20261202.json").read_text("utf-8"))
    dec2_upd = json.loads((FIXTURES / "cherkasy/post_dec2_update_20261202.json").read_text("utf-8"))
    bundle = json.dumps({"posts": [dec3, dec2_upd, dec2_base]}).encode()

    schedules = _by_day_queue(cherkasy_oblenergo.parser.parse(bundle, FETCHED))
    assert len(schedules) == 24  # 12 queues x 2 days

    # Dec 3 full schedule with split <span>00</span><span>:00</span> markup parsed cleanly.
    dec3_11 = schedules[(date(2026, 12, 3), "1.1")]
    assert [(s.start, s.end) for s in dec3_11.slots if s.state == SlotState.off] == [
        ("00:00", "02:00"),
        ("06:00", "08:00"),
        ("13:00", "16:00"),
        ("19:00", "22:00"),
    ]

    # Dec 2 queue 3.1 base: 10:00-13:00, 17:00-20:00 + 21:23 partial update: 22:00-24:00.
    dec2_31 = schedules[(date(2026, 12, 2), "3.1")]
    assert [(s.start, s.end) for s in dec2_31.slots if s.state == SlotState.off] == [
        ("10:00", "13:00"),
        ("17:00", "20:00"),
        ("22:00", "24:00"),
    ]
    assert dec2_31.source_updated_at == kyiv(2026, 12, 2, 21, 23)

    # Unmentioned queue 1.2 on Dec 2 retains base schedule.
    dec2_12 = schedules[(date(2026, 12, 2), "1.2")]
    assert [(s.start, s.end) for s in dec2_12.slots if s.state == SlotState.off] == [
        ("10:00", "13:00"),
        ("16:00", "19:00"),
    ]

    # Partial update alone without a base schedule must fail loudly with ParseError.
    with pytest.raises(ParseError):
        cherkasy_oblenergo.parser.parse((FIXTURES / "cherkasy/post_dec2_update_20261202.json").read_bytes(), FETCHED)


def test_khmelnytskyi_hoe_base_and_additive_merge() -> None:
    raw = (FIXTURES / "khmelnytskyi/hoe_page_20261202.html").read_bytes()
    schedules = _by_day_queue(khmelnytskyi_hoe.parser.parse(raw, FETCHED))
    assert len(schedules) == 36  # 12 queues x 3 days (Dec 1, Dec 2, Dec 3)

    # Dec 3 base schedule
    dec3_11 = schedules[(date(2026, 12, 3), "1.1")]
    assert [(s.start, s.end) for s in dec3_11.slots if s.state == SlotState.off] == [
        ("08:00", "12:00"),
        ("15:00", "18:00"),
        ("22:00", "24:00"),
    ]

    # Dec 1 has an additive update ("Додаткові години") merged onto the base schedule:
    # 2.2 base: 08:00-10:00, 13:00-17:00, 21:00-24:00 + extra: 00:00-02:00
    dec1_22 = schedules[(date(2026, 12, 1), "2.2")]
    assert [(s.start, s.end) for s in dec1_22.slots if s.state == SlotState.off] == [
        ("00:00", "02:00"),
        ("08:00", "10:00"),
        ("13:00", "17:00"),
        ("21:00", "24:00"),
    ]
    # 6.1 base: 06:00-08:00, 18:00-21:00 + extra: 05:00-06:00 -> merged cleanly into 05:00-08:00, 18:00-21:00
    dec1_61 = schedules[(date(2026, 12, 1), "6.1")]
    assert [(s.start, s.end) for s in dec1_61.slots if s.state == SlotState.off] == [
        ("05:00", "08:00"),
        ("18:00", "21:00"),
    ]
    # Unchanged queue 1.1 on Dec 1 preserves base schedule intact.
    dec1_11 = schedules[(date(2026, 12, 1), "1.1")]
    assert [(s.start, s.end) for s in dec1_11.slots if s.state == SlotState.off] == [
        ("06:00", "08:00"),
        ("14:00", "18:00"),
        ("21:00", "23:00"),
    ]


def test_khmelnytskyi_hoe_rejects_partial_without_base_and_merged_lines() -> None:
    orphan_additive = (
        "<html><body>"
        "<p>За розпорядженням НЕК «Укренерго» оновлено графік погодинних відключень (ГПВ) на 4 грудня.</p>"
        "<p>Додаткові години відсутності електроенергії:</p>"
        "<p>Підчерга 2.2 - 00:00 - 02:00</p>"
        "</body></html>"
    )
    with pytest.raises(ParseError):
        khmelnytskyi_hoe.parser.parse(orphan_additive.encode(), FETCHED)

    merged_line = (
        "<html><body>"
        "<p>За розпорядженням НЕК «Укренерго» 04.12.2026 р. ГПВ.</p>"
        "<p>Підчерга 1.1 – 08:00-12:00 Підчерга 1.2 – 12:00-16:00</p>"
        "</body></html>"
    )
    with pytest.raises(ParseError, match="merged line"):
        khmelnytskyi_hoe.parser.parse(merged_line.encode(), FETCHED)


def test_mykolaiv_unknown_queue_id_raises_parse_error() -> None:
    payload = [
        {
            "id": 999,
            "from": "2026-12-02T22:00:00.000000Z",
            "to": "2026-12-03T21:59:00.000000Z",
            "series": [
                {"time_series_id": 1, "outage_queue_id": 9999, "type": "OFF"},
            ],
        }
    ]
    with pytest.raises(ParseError, match="unknown outage_queue_id"):
        mykolaiv_mk.parser.parse(json.dumps(payload).encode(), FETCHED)


def test_mykolaiv_unknown_slot_type_becomes_maybe_never_on() -> None:
    payload = [
        {
            "id": 998,
            "from": "2026-12-02T22:00:00.000000Z",
            "to": "2026-12-03T21:59:00.000000Z",
            "series": [
                {"time_series_id": 1, "outage_queue_id": 14, "type": "ENABLE"},
            ],
        }
    ]
    schedules = _by_day_queue(mykolaiv_mk.parser.parse(json.dumps(payload).encode(), FETCHED))
    q11 = schedules[(date(2026, 12, 3), "1.1")]
    assert (q11.slots[0].start, q11.slots[0].end, q11.slots[0].state) == ("00:00", "00:30", SlotState.maybe)


def test_rivne_intervals_beat_no_outage_words() -> None:
    html = (
        "<html><body><table>"
        "<tr><th>Підчерга</th><th>1.1</th><th>1.2</th><th>2.1</th>"
        "<th>2.2</th><th>3.1</th><th>3.2</th></tr>"
        "<tr><td>03.12.2026</td>"
        "<td>світла немає 14:00 - 18:00</td>"
        "<td>немає</td>"
        "<td>відключень не планується</td>"
        "<td>-</td><td>08:00 - 10:00</td><td>10:00 - 12:00</td>"
        "</tr></table></body></html>"
    )
    schedules = _by_day_queue(rivne_roe.parser.parse(html.encode(), FETCHED))
    # Explicit interval wins even though "немає" is in the cell.
    q11 = schedules[(date(2026, 12, 3), "1.1")]
    assert [(s.start, s.end) for s in q11.slots if s.state == SlotState.off] == [("14:00", "18:00")]
    # Ambiguous standalone "немає" without times must NOT become power on.
    q12 = schedules[(date(2026, 12, 3), "1.2")]
    assert [(s.start, s.end, s.state) for s in q12.slots] == [("00:00", "24:00", SlotState.maybe)]
    # Explicit full phrase means power on all day.
    q21 = schedules[(date(2026, 12, 3), "2.1")]
    assert [(s.start, s.end, s.state) for s in q21.slots] == [("00:00", "24:00", SlotState.on)]


def test_kharkiv_merged_queue_line_raises_parse_error() -> None:
    rss = (
        '<?xml version="1.0" encoding="utf-8"?><rss version="2.0"><channel><item>'
        "<title>У Харківській області 3 грудня діятимуть графіки погодинних відключень</title>"
        "<pubDate>Wed, 02 Dec 2026 19:21:10 +0000</pubDate>"
        "<description><![CDATA["
        "<p>1.1 09:30-12:00 1.2 13:00-16:00</p>"
        "<p>2.1 13:00-16:30</p>"
        "<p>2.2 02:30-06:00</p>"
        "]]></description></item></channel></rss>"
    )
    with pytest.raises(ParseError, match="merged line"):
        kharkiv_rss.parser.parse(rss.encode(), FETCHED)


def test_zaporizhzhia_merged_queue_line_raises_parse_error() -> None:
    html = (
        "<html><body><article>"
        "<h2>3 ГРУДНЯ ПО ЗАПОРІЗЬКІЙ ОБЛАСТІ ДІЯТИМУТЬ ГПВ</h2>"
        "<p>1.1: 00:00 - 04:00 1.2: 08:00 - 12:00</p>"
        "<p>2.1: 05:30 - 10:30</p>"
        "<p>2.2: 04:00 - 09:00</p>"
        "</article></body></html>"
    )
    with pytest.raises(ParseError, match="merged line"):
        zaporizhzhia_zoe.parser.parse(html.encode(), FETCHED)


def test_lviv_ignores_status_date_when_heading_has_no_date_and_handles_cancelled_gav() -> None:
    # Missing date in heading: must NOT mistakenly parse "станом на 02.12.2026" as schedule date.
    bad_heading = {
        "hydra:member": [
            {
                "menuItems": [
                    {
                        "name": "Today",
                        "rawHtml": "<p>Графік погодинних відключень</p>"
                        "<p>Інформація станом на 19:18 02.12.2026</p>"
                        "<p>Група 1.1. Електроенергії немає з 17:00 до 18:00.</p>",
                    }
                ]
            }
        ]
    }
    with pytest.raises(ParseError):
        lviv_loe.parser.parse(json.dumps(bad_heading).encode(), FETCHED)

    # Word boundary + "скасовано" must NOT falsely trigger emergency mode.
    cancelled_gav = {
        "hydra:member": [
            {
                "menuItems": [
                    {
                        "name": "Today",
                        "rawHtml": "<p>Графік на 03.12.2026</p><p>Аварійні відключення (ГАВ) скасовано.</p>",
                    }
                ]
            }
        ]
    }
    with pytest.raises(ParseError):
        lviv_loe.parser.parse(json.dumps(cancelled_gav).encode(), FETCHED)


def test_detect_special_day_notice_real_utility_phrasings() -> None:
    # Real ZOE emergency bulletin (Zaporizhzhyaoblenergo_news/3682).
    assert (
        detect_special_day_notice(
            "УВАГА! По Запорізькій області запроваджено графіки аварійних відключень (ГАВ)."
        )
        == "emergency"
    )
    # Real Ukrenergo emergency bulletin (Ukrenergo/5705).
    assert (
        detect_special_day_notice(
            "Станом на цю годину у столиці вимушено запроваджені аварійні відключення електроенергії."
        )
        == "emergency"
    )
    # Real ZOE restoration (GAV cancelled, GPV continues -> NOT emergency and NOT GPV cancel).
    assert (
        detect_special_day_notice(
            "За вказівкою НЕК «Укренерго» графіки аварійних відключень (ГАВ) скасовані у повному обсязі. "
            "Продовжують діяти графіки погодинних відключень (ГПВ)."
        )
        is None
    )
    # Real Cherkasy chatbot promo post mentioning emergency outages -> must NOT trigger emergency.
    assert (
        detect_special_day_notice(
            "За допомогою чат-ботів споживачі можуть оперативно отримувати інформацію про аварійні відключення."
        )
        is None
    )
    # GPV explicitly cancelled without emergency -> gpv_cancelled.
    assert detect_special_day_notice("Графіки погодинних відключень (ГПВ) на 3 грудня скасовано.") == "gpv_cancelled"
    # Combined "GPV cancelled + emergency active" -> emergency ALWAYS wins (fail closed).
    assert (
        detect_special_day_notice("ГПВ скасовано, по області застосовано аварійні відключення (ГАВ).") == "emergency"
    )
    # Real Ukrenergo/Cherkasy emergency bulletin ending with future-tense "будуть скасовані"
    # MUST still detect active emergency (not treat future-tense promise as cancellation!).
    assert (
        detect_special_day_notice(
            "Застосовані графіки аварійних відключень (ГАВ). "
            "Аварійні відключення будуть скасовані після стабілізації ситуації в енергосистемі."
        )
        == "emergency"
    )
    # Real DTEK notice with "тимчасово не діють" -> emergency.
    assert detect_special_day_notice("Графіки тимчасово не діють.") == "emergency"
    # Real FAQ / hypothetical phrasing must NOT trigger emergency.
    assert (
        detect_special_day_notice(
            "Чому у сусіда є світло? Під час аварійних відключень погодинні графіки не діють. "
            "В області можуть бути застосовані графіки аварійних відключень."
        )
        is None
    )
    # Real ZOE "ГПВ не заплановано" -> gpv_cancelled; "відміна дії графіку ГАВ" -> None (back to GPV).
    assert (
        detect_special_day_notice("Застосування графіків погодинних відключень (ГПВ) не заплановано.")
        == "gpv_cancelled"
    )
    assert detect_special_day_notice("В 14:05 відміна дії графіку ГАВ.") is None


def test_text_parsers_handle_emergency_and_gpv_cancellation() -> None:
    # 1. Zaporizhzhia: top undated emergency banner overrides older same-day GPV.
    zoe_em = (
        "<html><body>"
        "<article><h2>ЗАСТОСОВАНО ГРАФІКИ АВАРІЙНИХ ВІДКЛЮЧЕНЬ! (оновлено о 10:49)</h2>"
        "<p>По Запорізькій області запроваджено графіки аварійних відключень (ГАВ).</p></article>"
        "<article><h2>2 ГРУДНЯ ПО ЗАПОРІЗЬКІЙ ОБЛАСТІ ДІЯТИМУТЬ ГПВ</h2>"
        "<p>1.1: 08:00 - 12:00</p><p>1.2: 12:00 - 16:00</p><p>2.1: 16:00 - 20:00</p></article>"
        "</body></html>"
    )
    zoe_res = _by_day_queue(zaporizhzhia_zoe.parser.parse(zoe_em.encode(), FETCHED))
    assert len(zoe_res) == 12
    assert all(s.status == ScheduleStatus.emergency and s.slots == [] for s in zoe_res.values())

    # 2. Kharkiv RSS: newer emergency item overrides older GPV item for Dec 3; promo item does not.
    kh_rss = (
        '<?xml version="1.0" encoding="utf-8"?><rss version="2.0"><channel>'
        "<item><title>Чат-бот Харківобленерго</title>"
        "<pubDate>Wed, 02 Dec 2026 22:00:00 +0000</pubDate>"
        "<description>Отримуйте інформацію про аварійні відключення в чат-боті.</description></item>"
        "<item><title>У Харківській області 3 грудня запроваджено аварійні відключення</title>"
        "<pubDate>Wed, 02 Dec 2026 21:00:00 +0000</pubDate>"
        "<description>За командою Укренерго діють графіки аварійних відключень (ГАВ).</description></item>"
        "<item><title>У Харківській області 3 грудня діятимуть графіки погодинних відключень</title>"
        "<pubDate>Wed, 02 Dec 2026 19:00:00 +0000</pubDate>"
        "<description><![CDATA[<p>1.1 09:00-12:00</p><p>1.2 12:00-15:00</p><p>2.1 15:00-18:00</p>]]></description>"
        "</item></channel></rss>"
    )
    kh_res = _by_day_queue(kharkiv_rss.parser.parse(kh_rss.encode(), FETCHED))
    assert len(kh_res) == 12
    assert all(s.status == ScheduleStatus.emergency and s.slots == [] for s in kh_res.values())

    # 3. Khmelnytskyi HOE: newer GPV-cancelled block overrides earlier base schedule -> 24h on.
    hoe_cancel = (
        "<html><body>"
        "<p>За розпорядженням НЕК «Укренерго» графіки погодинних відключень (ГПВ) на 03.12.2026 скасовано.</p>"
        "<p>За розпорядженням НЕК «Укренерго» 03.12.2026 р. ГПВ.</p>"
        "<p>Підчерга 1.1 - 08:00-12:00</p><p>Підчерга 1.2 - 08:00-12:00</p>"
        "<p>Підчерга 2.1 - 08:00-12:00</p><p>Підчерга 2.2 - 08:00-12:00</p>"
        "<p>Підчерга 3.1 - 08:00-12:00</p><p>Підчерга 3.2 - 08:00-12:00</p>"
        "</body></html>"
    )
    hoe_res = _by_day_queue(khmelnytskyi_hoe.parser.parse(hoe_cancel.encode(), FETCHED))
    assert len(hoe_res) == 12
    assert all(
        s.status == ScheduleStatus.schedule
        and [(sl.start, sl.end, sl.state) for sl in s.slots] == [("00:00", "24:00", SlotState.on)]
        for s in hoe_res.values()
    )

    # 4. Cherkasy: newer emergency post overrides earlier Dec 3 base schedule.
    dec3_base = json.loads((FIXTURES / "cherkasy/post_dec3_20261202.json").read_text("utf-8"))
    dec3_em = {
        "data": {
            "title": "По Черкаській області застосовано графіки аварійних відключень (ГАВ)",
            "slug": "gav-3-hrudnya",
            "publishedAt": "2026-12-03T07:30:00",
            "content": "<p>3 грудня з 07:25 по Черкаській області застосовані графіки аварійних відключень (ГАВ).</p>",
        }
    }
    ck_raw = json.dumps({"posts": [dec3_base, dec3_em]}).encode()
    ck_res = _by_day_queue(cherkasy_oblenergo.parser.parse(ck_raw, FETCHED))
    assert len(ck_res) == 12
    assert all(s.status == ScheduleStatus.emergency and s.slots == [] for s in ck_res.values())


def test_ivano_frankivsk_live_fixtures_and_parse_many() -> None:
    p = ivano_frankivsk_oe.parser
    assert p.info.region == "ivano-frankivsk"
    assert p.info.provider == "oblenergo-ivano-frankivsk"
    assert p.info.poll_minutes == 15
    urls = p.urls()
    assert len(urls) == 12
    assert urls[0].endswith("?queue=1.1")
    assert urls[-1].endswith("?queue=6.2")

    fixture_pairs = [
        ("1.1", "ivano-frankivsk/queue_1_1_20261202.json"),
        ("1.2", "ivano-frankivsk/queue_1_2_20261202.json"),
        ("3.1", "ivano-frankivsk/queue_3_1_20261202.json"),
        ("6.2", "ivano-frankivsk/queue_6_2_20261202.json"),
    ]
    responses = [
        (ivano_frankivsk_oe.BASE_URL.format(queue=q), (FIXTURES / rel).read_bytes()) for q, rel in fixture_pairs
    ]
    schedules = _by_day_queue(p.parse_many(responses, FETCHED))
    assert len(schedules) == 4

    q11 = schedules[(date(2026, 12, 3), "1.1")]
    assert [(s.start, s.end) for s in q11.slots if s.state == SlotState.off] == [
        ("08:00", "11:00"),
        ("20:00", "21:00"),
    ]
    assert covers_whole_day(q11.slots)
    assert q11.source_updated_at == kyiv(2026, 12, 2, 22, 50)
    assert q11.source_url.endswith("?queue=1.1")

    q12 = schedules[(date(2026, 12, 3), "1.2")]
    assert [(s.start, s.end) for s in q12.slots if s.state == SlotState.off] == [("11:00", "15:00")]

    q31 = schedules[(date(2026, 12, 3), "3.1")]
    assert [(s.start, s.end) for s in q31.slots if s.state == SlotState.off] == [("15:00", "18:00")]

    q62 = schedules[(date(2026, 12, 3), "6.2")]
    assert [(s.start, s.end) for s in q62.slots if s.state == SlotState.off] == [("18:00", "20:00")]


def test_ivano_frankivsk_edge_cases_and_fail_closed_guards() -> None:
    p = ivano_frankivsk_oe.parser

    # Empty queue list with valid eventDate -> NO_SCHEDULE_PLANNED -> full day power on.
    # Midnight "to": "00:00" -> "24:00"; single-digit hour "8:00" -> "08:00".
    # Unknown status code (2, 0, True) -> SlotState.maybe, NEVER SlotState.on.
    payload = [
        {
            "eventDate": "03.12.2026",
            "queues": {
                "1.1": [
                    {"from": "8:00", "to": "10:00", "status": 1},
                    {"from": "14:00", "to": "16:00", "status": 2},
                    {"from": "22:00", "to": "00:00", "status": 1},
                ],
                "1.2": [],
            },
            "createdAt": "02.12.2026 21:40",
        }
    ]
    res = _by_day_queue(p.parse(json.dumps(payload).encode(), FETCHED))
    q11 = res[(date(2026, 12, 3), "1.1")]
    assert [(s.start, s.end, s.state) for s in q11.slots] == [
        ("00:00", "08:00", SlotState.on),
        ("08:00", "10:00", SlotState.off),
        ("10:00", "14:00", SlotState.on),
        ("14:00", "16:00", SlotState.maybe),
        ("16:00", "22:00", SlotState.on),
        ("22:00", "24:00", SlotState.off),
    ]
    assert q11.source_updated_at == kyiv(2026, 12, 2, 21, 40)

    q12 = res[(date(2026, 12, 3), "1.2")]
    assert [(s.start, s.end, s.state) for s in q12.slots] == [("00:00", "24:00", SlotState.on)]

    # Boolean True must not masquerade as int 1 -> mapped to maybe.
    bool_status = [{"eventDate": "03.12.2026", "queues": {"1.1": [{"from": "08:00", "to": "10:00", "status": True}]}}]
    q_bool = p.parse(json.dumps(bool_status).encode(), FETCHED)[0]
    assert any(s.state == SlotState.maybe for s in q_bool.slots)

    # Mismatched expected queue in parse_many -> ParseError (fail closed).
    wrong_q = (FIXTURES / "ivano-frankivsk/queue_1_1_20261202.json").read_bytes()
    with pytest.raises(ParseError, match="expected queue '1.2'"):
        p.parse_many([(ivano_frankivsk_oe.BASE_URL.format(queue="1.2"), wrong_q)], FETCHED)

    # Empty JSON array -> ParseError.
    with pytest.raises(ParseError):
        p.parse(b"[]", FETCHED)

    # Overlapping intervals -> ParseError.
    overlap = [
        {
            "eventDate": "03.12.2026",
            "queues": {
                "1.1": [
                    {"from": "08:00", "to": "11:00", "status": 1},
                    {"from": "10:00", "to": "12:00", "status": 1},
                ]
            },
        }
    ]
    with pytest.raises(ParseError):
        p.parse(json.dumps(overlap).encode(), FETCHED)


@pytest.mark.anyio
async def test_ivano_frankivsk_poll_source_12_urls_and_atomic_failure(storage: Storage) -> None:
    p = ivano_frankivsk_oe.parser
    fail_queue: str | None = None

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            # Real be-svitlo.oe.if.ua returns 403 on robots.txt (allowed per RFC 9309).
            return httpx.Response(403)
        q = request.url.params.get("queue", "")
        if fail_queue and q == fail_queue:
            return httpx.Response(500)
        body = [
            {
                "eventDate": "03.12.2026",
                "queues": {q: [{"from": "08:00", "to": "10:00", "status": 1}]},
                "scheduleApprovedSince": "02.12.2026 22:50",
            },
            {
                "eventDate": "04.12.2026",
                "queues": {q: []},
                "scheduleApprovedSince": "02.12.2026 22:50",
            },
        ]
        return httpx.Response(200, json=body)

    fetcher = PoliteFetcher(
        Settings(min_host_interval=0.0, respect_robots=True),
        transport=httpx.MockTransport(handler),
    )
    try:
        # If one of 12 URLs fails, the whole poll fails atomically and stores nothing.
        fail_queue = "4.2"
        failed = await poll_source(p, fetcher, storage)
        assert failed.ok is False
        assert storage.known_queues("ivano-frankivsk", "oblenergo-ivano-frankivsk") == []

        # When all 12 succeed, 24 schedules (12 queues x 2 days) are stored cleanly.
        fail_queue = None
        ok = await poll_source(p, fetcher, storage)
        assert ok.ok is True
        assert ok.schedules == 24
        assert len(ok.events) == 24
        assert storage.known_queues("ivano-frankivsk", "oblenergo-ivano-frankivsk") == list(STANDARD_12_QUEUES)

        # Identical second poll produces zero change events.
        ok2 = await poll_source(p, fetcher, storage)
        assert ok2.ok is True
        assert ok2.events == []
    finally:
        await fetcher.aclose()


def test_chernivtsi_next_day_tab_and_duplicate_dedup() -> None:
    p = chernivtsi_cv.parser
    assert p.urls() == ["https://oblenergo.cv.ua/shutdowns/", "https://oblenergo.cv.ua/shutdowns/?next"]

    today_raw = (FIXTURES / "chernivtsi/cv_shutdowns_20261202.html").read_bytes()
    # When tomorrow is not yet published, ?next repeats today's page -> deduplicated cleanly to 12 schedules.
    deduped = p.parse_many([(p.info.url, today_raw), (chernivtsi_cv.NEXT_URL, today_raw)], FETCHED)
    assert len(deduped) == 12
    assert {s.date for s in deduped} == {date(2026, 12, 2)}

    # When tomorrow IS published, ?next shows <a>02.12.2026</a><b>03.12.2026</b> -> active <b> date must win!
    tomorrow_raw = today_raw.replace(
        b'<b>02.12.2026</b><a href="/shutdowns/?next">03.12.2026</a>',
        b'<a href="/shutdowns/">02.12.2026</a><b>03.12.2026</b>',
    )
    both = _by_day_queue(p.parse_many([(p.info.url, today_raw), (chernivtsi_cv.NEXT_URL, tomorrow_raw)], FETCHED))
    assert len(both) == 24
    assert {d for d, _ in both} == {date(2026, 12, 2), date(2026, 12, 3)}
    assert both[(date(2026, 12, 3), "1")].source_url == chernivtsi_cv.NEXT_URL


def test_rivne_multi_paragraph_cell_and_lviv_gpv_cancelled() -> None:
    # Rivne: multiple <p> intervals inside one <td> must not concatenate digits across tags.
    html = (
        "<html><body><table>"
        "<tr><th>Підчерга</th><th>1.1</th><th>1.2</th><th>2.1</th><th>2.2</th><th>3.1</th><th>3.2</th></tr>"
        "<tr><td>03.12.2026</td>"
        "<td><p>08:00-11:00</p><p>15:00-18:00</p></td>"
        "<td>10:00 - 12:00<br>18:00 - 20:00</td>"
        "<td>без відключень</td><td>-</td><td></td><td>06:00-08:00</td></tr>"
        "</table></body></html>"
    )
    rivne = _by_day_queue(rivne_roe.parser.parse(html.encode(), FETCHED))
    q11_off = [(s.start, s.end) for s in rivne[(date(2026, 12, 3), "1.1")].slots if s.state == SlotState.off]
    assert q11_off == [("08:00", "11:00"), ("15:00", "18:00")]
    q12_off = [(s.start, s.end) for s in rivne[(date(2026, 12, 3), "1.2")].slots if s.state == SlotState.off]
    assert q12_off == [("10:00", "12:00"), ("18:00", "20:00")]

    # Lviv: explicit GPV cancellation on Today card -> 12 queues all 00:00-24:00 on.
    lviv_cancel = {
        "hydra:member": [
            {
                "menuItems": [
                    {
                        "name": "Today",
                        "rawHtml": "<p>Графік на 03.12.2026</p>"
                        "<p>Графіки погодинних відключень (ГПВ) на 03.12.2026 скасовано.</p>",
                    }
                ]
            }
        ]
    }
    lviv_res = _by_day_queue(lviv_loe.parser.parse(json.dumps(lviv_cancel).encode(), FETCHED))
    assert len(lviv_res) == 12
    assert all(
        s.status == ScheduleStatus.schedule
        and [(sl.start, sl.end, sl.state) for sl in s.slots] == [("00:00", "24:00", SlotState.on)]
        for s in lviv_res.values()
    )


@pytest.mark.anyio
async def test_cherkasy_two_step_poll_source(storage: Storage) -> None:
    p = cherkasy_oblenergo.parser
    list_raw = (FIXTURES / "cherkasy/posts_list_20261202.json").read_bytes()
    dec3_raw = (FIXTURES / "cherkasy/post_dec3_20261202.json").read_bytes()
    dec2_base_raw = (FIXTURES / "cherkasy/post_dec2_base_20261202.json").read_bytes()
    dec2_upd_raw = (FIXTURES / "cherkasy/post_dec2_update_20261202.json").read_bytes()

    by_slug = {
        "hrafik-pohodynnykh-vidklyuchen-hpv-na-3-hrudnya": dec3_raw,
        "onovleno-hrafik-pohodynnykh-vidklyuchen-hpv-na-2-hrudnya": dec2_upd_raw,
        "hrafik-pohodynnykh-vidklyuchen-hpv-na-2-hrudnya": dec2_base_raw,
    }
    seen_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        if request.url.path == "/api/v1/posts/main":
            return httpx.Response(200, content=list_raw)
        slug = request.url.path.rsplit("/", 1)[-1]
        if slug in by_slug:
            return httpx.Response(200, content=by_slug[slug])
        # Any older slug not in fixtures returns an empty non-GPV article JSON.
        return httpx.Response(200, json={"data": {"slug": slug, "title": "Новини", "content": "<p>Текст</p>"}})

    fetcher = PoliteFetcher(
        Settings(min_host_interval=0.0, respect_robots=True),
        transport=httpx.MockTransport(handler),
    )
    try:
        res = await poll_source(p, fetcher, storage)
        assert res.ok is True
        assert res.schedules >= 24
        assert storage.known_queues("cherkasy", "oblenergo-cherkasy") == list(STANDARD_12_QUEUES)
        assert any("/api/v1/posts/main" in u for u in seen_urls)
        assert any("hrafik-pohodynnykh-vidklyuchen-hpv-na-3-hrudnya" in u for u in seen_urls)
    finally:
        await fetcher.aclose()
