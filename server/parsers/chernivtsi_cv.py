"""Chernivtsi Oblast: Chernivtsioblenergo official HTML half-hour schedule grid.

Endpoints:
- https://oblenergo.cv.ua/shutdowns/ (today)
- https://oblenergo.cv.ua/shutdowns/?next (tomorrow when published; otherwise repeats today)
Groups are numbered 1..12 in `<div id="inf1" data-id="1">...</div>` with 48 half-hour tags:
  <u>з</u>  -> power on ("Заживлені")
  <o>в</o>  -> power off ("Відключені")
  <s>мз</s> -> maybe ("Можливо заживлені")
"""

from __future__ import annotations

import logging
import re
from datetime import date as date_type
from datetime import datetime

from server.config import KYIV_TZ
from server.models import DaySchedule, ScheduleKind, ScheduleStatus, SlotState, normalize_slots
from server.parsers._text_utils import DMY_DATE_RE, parse_kyiv_dmy_hm
from server.parsers.base import ParseError, SourceInfo, SourceParser

logger = logging.getLogger(__name__)

NEXT_URL = "https://oblenergo.cv.ua/shutdowns/?next"

INFO = SourceInfo(
    source_id="chernivtsi_cv",
    region="chernivtsi",
    provider="oblenergo-chernivtsi",
    provider_name_uk="Чернівціобленерго",
    provider_name_en="Chernivtsioblenergo",
    url="https://oblenergo.cv.ua/shutdowns/",
    public_url="https://oblenergo.cv.ua/shutdowns/",
    label_uk="Чернівціобленерго",
    label_en="Chernivtsioblenergo",
    poll_minutes=10,
    default_queues=tuple(str(i) for i in range(1, 13)),
)

# Active date tab inside <div id="gsv_t">: <b>02.12.2026</b> (inactive tab is an <a> link).
_ACTIVE_TAB_DATE_RE = re.compile(
    r'<div\s+id="gsv_t"[^>]*>(?:(?!<div\s+id=).){0,300}?<b>\s*(\d{2}\.\d{2}\.\d{4})\s*</b>',
    re.IGNORECASE | re.DOTALL,
)
_SCHEDULE_DATE_RE = re.compile(
    r"Графік\s+погодинних\s+відключень\s*(?:<[^>]+>\s*)*(\d{2}\.\d{2}\.\d{4})",
    re.IGNORECASE,
)
_UPDATED_TIME_RE = re.compile(r"актуальний\s+станом\s+на\s*(?:<[^>]+>\s*)*(\d{1,2}:\d{2})", re.IGNORECASE)
_GROUP_DIV_RE = re.compile(r'<div\s+id="inf(\d+)"[^>]*>(.*?)</div>', re.IGNORECASE | re.DOTALL)
_CELL_RE = re.compile(r"<([a-z]+)\b[^>]*>(.*?)</\1>", re.IGNORECASE | re.DOTALL)

_CELL_STATES: dict[str, SlotState] = {
    "з": SlotState.on,
    "в": SlotState.off,
    "мз": SlotState.maybe,
    "мв": SlotState.maybe,
}


class ChernivtsiCvParser(SourceParser):
    info = INFO

    def urls(self) -> list[str]:
        return [self.info.url, NEXT_URL]

    def _parse_page(self, raw: bytes, fetched_at: datetime, *, source_url: str) -> list[DaySchedule]:
        html_text = raw.decode("utf-8", errors="replace")

        date_match = _ACTIVE_TAB_DATE_RE.search(html_text) or _SCHEDULE_DATE_RE.search(html_text)
        if not date_match:
            # Fallback to first DD.MM.YYYY date before the grid itself.
            grid_pos = html_text.find('id="inf1"')
            prefix = html_text[:grid_pos] if grid_pos != -1 else html_text
            date_match = DMY_DATE_RE.search(prefix)
        if not date_match:
            raise ParseError(f"{self.info.source_id}: schedule date not found on page")

        day_str = date_match.group(1) if date_match.lastindex else date_match.group(0)
        day_dt = parse_kyiv_dmy_hm(day_str, "00:00")
        if day_dt is None:
            raise ParseError(f"{self.info.source_id}: invalid date {day_str!r}")
        day = day_dt.date()

        source_updated_at: datetime | None = None
        upd = _UPDATED_TIME_RE.search(html_text)
        if upd:
            ref_date_str = fetched_at.astimezone(KYIV_TZ).strftime("%d.%m.%Y")
            source_updated_at = parse_kyiv_dmy_hm(ref_date_str, upd.group(1))

        groups = _GROUP_DIV_RE.findall(html_text)
        if not groups:
            raise ParseError(f"{self.info.source_id}: no <div id='infN'> schedule blocks found")

        schedules: list[DaySchedule] = []
        for group_id, body in groups:
            cells = _CELL_RE.findall(body)
            if len(cells) != 48:
                raise ParseError(f"{self.info.source_id}: group {group_id} has {len(cells)} cells, expected 48")

            raw_slots: list[tuple[int, int, SlotState]] = []
            for idx, (_tag, raw_val) in enumerate(cells):
                token = raw_val.strip().lower()
                state = _CELL_STATES.get(token)
                if state is None:
                    logger.warning(
                        "%s: unknown cell token %r in group %s slot %s, treating as maybe",
                        self.info.source_id,
                        raw_val,
                        group_id,
                        idx,
                    )
                    state = SlotState.maybe
                raw_slots.append((idx * 30, (idx + 1) * 30, state))

            slots = normalize_slots(raw_slots, fill=SlotState.maybe)
            schedules.append(
                DaySchedule(
                    region=self.info.region,
                    provider=self.info.provider,
                    queue=group_id,
                    date=day,
                    status=ScheduleStatus.schedule,
                    slots=slots,
                    source_url=source_url,
                    fetched_at=fetched_at,
                    kind=ScheduleKind.official,
                    source_updated_at=source_updated_at,
                )
            )

        return schedules

    def parse(self, raw: bytes, fetched_at: datetime) -> list[DaySchedule]:
        return self._parse_page(raw, fetched_at, source_url=self.info.url)

    def parse_many(self, responses: list[tuple[str, bytes]], fetched_at: datetime) -> list[DaySchedule]:
        if not responses:
            raise ParseError(f"{self.info.source_id}: empty responses list")
        schedules: list[DaySchedule] = []
        seen: set[tuple[date_type, str]] = set()
        for url, raw in responses:
            for sched in self._parse_page(raw, fetched_at, source_url=url):
                key = (sched.date, sched.queue)
                if key in seen:
                    # When tomorrow is not published yet, ?next repeats today's schedule.
                    continue
                seen.add(key)
                schedules.append(sched)
        return schedules


parser = ChernivtsiCvParser()
