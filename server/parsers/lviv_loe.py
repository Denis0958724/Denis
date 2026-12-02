"""Lviv Oblast: Lvivoblenergo official public JSON-LD endpoint.

Endpoint: https://api.loe.lviv.ua/api/menus?page=1&type=photo-grafic
`hydra:member[0].menuItems` contains Today and Tomorrow items whose `rawHtml` lists outage
windows per subqueue ("Група 1.1. Електроенергії немає з 17:00 до 18:00.").
"""

from __future__ import annotations

import json
import re
from datetime import date as date_type
from datetime import datetime
from typing import Any

from server.config import KYIV_TZ
from server.models import DaySchedule, ScheduleKind, ScheduleStatus, SlotState, normalize_slots
from server.parsers._text_utils import (
    STANDARD_12_QUEUES,
    detect_special_day_notice,
    extract_intervals,
    html_to_lines,
    parse_kyiv_dmy_hm,
    parse_uk_date,
)
from server.parsers.base import ParseError, SourceInfo, SourceParser

INFO = SourceInfo(
    source_id="lviv_loe",
    region="lviv",
    provider="oblenergo-lviv",
    provider_name_uk="Львівобленерго",
    provider_name_en="Lvivoblenergo",
    url="https://api.loe.lviv.ua/api/menus?page=1&type=photo-grafic",
    public_url="https://poweron.loe.lviv.ua/",
    label_uk="Львівобленерго",
    label_en="Lvivoblenergo",
    poll_minutes=10,
)

_UPDATED_RE = re.compile(r"станом\s+на\s+(\d{1,2}:\d{2})\s+(\d{2}\.\d{2}\.\d{4})", re.IGNORECASE)
_GROUP_LINE_RE = re.compile(r"^\s*Група\s+(\d+(?:\.\d+)?)\s*[\.:]?\s*(.*)$", re.IGNORECASE)
_NO_OUTAGE_HINTS = ("електроенергія є", "відключень не заплановано", "не вимикається", "без відключень")
_EMERGENCY_RE = re.compile(
    r"(?:аварійн\w*\s+відключ\w*|екстрен\w*\s+відключ\w*|(?<![\w])гав(?![\w]))",
    re.IGNORECASE,
)
_CANCELLED_RE = re.compile(r"скасован", re.IGNORECASE)


def _parse_menu_html(
    raw_html: str,
    info: SourceInfo,
    fetched_at: datetime,
) -> list[DaySchedule]:
    lines = html_to_lines(raw_html)
    if not lines:
        return []

    full_text = "\n".join(lines)
    ref_date = fetched_at.astimezone(KYIV_TZ).date()
    # Read schedule date strictly from the heading line (never from "станом на ...").
    day = parse_uk_date(lines[0], ref_date) if "станом на" not in lines[0].lower() else None
    if day is None:
        return []

    source_updated_at: datetime | None = None
    upd = _UPDATED_RE.search(full_text)
    if upd:
        source_updated_at = parse_kyiv_dmy_hm(upd.group(2), upd.group(1))

    schedules: list[DaySchedule] = []
    for line in lines:
        match = _GROUP_LINE_RE.match(line)
        if not match:
            continue
        queue = match.group(1)
        rest = match.group(2)
        lower = rest.lower()

        raw_slots: list[tuple[int, int, SlotState]] = []
        if "немає" in lower or "відключ" in lower or re.search(r"\d{1,2}:\d{2}", rest):
            try:
                intervals = extract_intervals(rest)
            except ValueError as exc:
                raise ParseError(f"{info.source_id}: bad time interval for group {queue}: {exc}") from exc
            if intervals:
                raw_slots = [(start, end, SlotState.off) for start, end in intervals]
            elif not any(hint in lower for hint in _NO_OUTAGE_HINTS):
                # Line mentioned group without parseable intervals and without explicit no-outage phrase.
                raw_slots = [(0, 24 * 60, SlotState.maybe)]
        elif not any(hint in lower for hint in _NO_OUTAGE_HINTS):
            raw_slots = [(0, 24 * 60, SlotState.maybe)]

        # Lvivoblenergo lists only outage hours ("Електроенергії немає з ... до ..."), the rest is power on.
        slots = normalize_slots(raw_slots, fill=SlotState.on)
        schedules.append(
            DaySchedule(
                region=info.region,
                provider=info.provider,
                queue=queue,
                date=day,
                status=ScheduleStatus.schedule,
                slots=slots,
                source_url=info.url,
                fetched_at=fetched_at,
                kind=ScheduleKind.official,
                source_updated_at=source_updated_at,
            )
        )

    if not schedules:
        is_emergency = bool(_EMERGENCY_RE.search(full_text) and not _CANCELLED_RE.search(full_text))
        if is_emergency:
            for queue in STANDARD_12_QUEUES:
                schedules.append(
                    DaySchedule(
                        region=info.region,
                        provider=info.provider,
                        queue=queue,
                        date=day,
                        status=ScheduleStatus.emergency,
                        slots=[],
                        source_url=info.url,
                        fetched_at=fetched_at,
                        kind=ScheduleKind.official,
                        source_updated_at=source_updated_at,
                    )
                )
        elif detect_special_day_notice(full_text) == "gpv_cancelled":
            full_on = normalize_slots([], fill=SlotState.on)
            for queue in STANDARD_12_QUEUES:
                schedules.append(
                    DaySchedule(
                        region=info.region,
                        provider=info.provider,
                        queue=queue,
                        date=day,
                        status=ScheduleStatus.schedule,
                        slots=full_on,
                        source_url=info.url,
                        fetched_at=fetched_at,
                        kind=ScheduleKind.official,
                        source_updated_at=source_updated_at,
                    )
                )
    return schedules


class LvivLoeParser(SourceParser):
    info = INFO

    def parse(self, raw: bytes, fetched_at: datetime) -> list[DaySchedule]:
        try:
            data = json.loads(raw)
        except (ValueError, UnicodeDecodeError) as exc:
            raise ParseError(f"{self.info.source_id}: response is not JSON: {exc}") from exc

        members: list[Any]
        if isinstance(data, dict) and isinstance(data.get("hydra:member"), list):
            members = data["hydra:member"]
        elif isinstance(data, list):
            members = data
        else:
            raise ParseError(f"{self.info.source_id}: missing hydra:member list")

        by_key: dict[tuple[date_type, str], DaySchedule] = {}
        for member in members:
            if not isinstance(member, dict):
                continue
            menu_items = member.get("menuItems")
            if not isinstance(menu_items, list):
                continue
            for item in menu_items:
                if not isinstance(item, dict):
                    continue
                name = str(item.get("name") or "").strip().lower()
                if name in {"arhiv", "archive"}:
                    continue
                raw_html = item.get("rawHtml") or item.get("rawMobileHtml")
                if not isinstance(raw_html, str) or not raw_html.strip():
                    continue
                for schedule in _parse_menu_html(raw_html, self.info, fetched_at):
                    key = (schedule.date, schedule.queue)
                    existing = by_key.get(key)
                    if existing is None or (
                        schedule.source_updated_at
                        and (
                            existing.source_updated_at is None
                            or schedule.source_updated_at > existing.source_updated_at
                        )
                    ):
                        by_key[key] = schedule

        if not by_key:
            raise ParseError(f"{self.info.source_id}: no active schedules found in menuItems")
        return sorted(by_key.values(), key=lambda s: (s.date, s.queue))


parser = LvivLoeParser()
