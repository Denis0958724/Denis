"""Khmelnytskyi Oblast: Khmelnytskoblenergo official HTML outage page.

Endpoint: https://hoe.com.ua/page/pogodinni-vidkljuchennja (robots.txt returns 404).
The page lists reverse-chronological schedule blocks:
- Base daily blocks: "За розпорядженням НЕК «Укренерго» DD.MM.YYYY р. ... Години відсутності електроенергії:"
- Additive partial updates: "оновлено графік ... на D місяця ... Додаткові години відсутності електроенергії:"
  which add extra outage intervals on top of the base schedule for that date.
- Replacement updates ("оновлено графік ..." without "Додаткові години") override the mentioned
  subqueues on top of the base schedule for that date.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date as date_type
from datetime import datetime
from typing import Literal

from server.config import KYIV_TZ
from server.models import DaySchedule, ScheduleKind, ScheduleStatus, SlotState, normalize_slots
from server.parsers._text_utils import (
    STANDARD_12_QUEUES,
    detect_special_day_notice,
    extract_intervals,
    html_to_lines,
    parse_uk_date,
)
from server.parsers.base import ParseError, SourceInfo, SourceParser

INFO = SourceInfo(
    source_id="khmelnytskyi_hoe",
    region="khmelnytskyi",
    provider="oblenergo-khmelnytskyi",
    provider_name_uk="Хмельницькобленерго",
    provider_name_en="Khmelnytskoblenergo",
    url="https://hoe.com.ua/page/pogodinni-vidkljuchennja",
    public_url="https://hoe.com.ua/page/pogodinni-vidkljuchennja",
    label_uk="Хмельницькобленерго",
    label_en="Khmelnytskoblenergo",
    poll_minutes=15,
)

_BLOCK_HEADER_RE = re.compile(
    r"(?:за\s+розпорядженням|графік\w*\s+погодинних\s+відключень|\bгпв\b)",
    re.IGNORECASE,
)
_QUEUE_LINE_RE = re.compile(r"^\s*(?:підчерга|черга)?\s*([1-6]\.[12])\s*[:\-–—]\s*(.+)$", re.IGNORECASE)
_SECOND_QUEUE_RE = re.compile(r"(?<!\d)[1-6]\.[12](?!\d)")
_ADDITIVE_RE = re.compile(r"додатков\w*\s+годин", re.IGNORECASE)
_UPDATE_RE = re.compile(r"оновлен", re.IGNORECASE)
_NO_OUTAGE_HINTS = (
    "не вимикається",
    "без відключень",
    "відключень не планується",
    "відключень немає",
    "не планується",
    "світло є",
)


@dataclass
class _Block:
    day: date_type
    is_additive: bool = False
    is_update: bool = False
    special: Literal["emergency", "gpv_cancelled"] | None = None
    queues: dict[str, list[tuple[int, int]]] = field(default_factory=dict)


def _coalesce_off_intervals(intervals: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Merge overlapping or adjacent off intervals cleanly (used when combining base + additive updates)."""
    if not intervals:
        return []
    ordered = sorted(intervals)
    merged: list[tuple[int, int]] = [ordered[0]]
    for start, end in ordered[1:]:
        prev_start, prev_end = merged[-1]
        if start <= prev_end:
            merged[-1] = (prev_start, max(prev_end, end))
        else:
            merged.append((start, end))
    return merged


def _extract_blocks(lines: list[str], ref_date: date_type, source_id: str) -> list[_Block]:
    blocks: list[_Block] = []
    current: _Block | None = None

    for line in lines:
        queue_match = _QUEUE_LINE_RE.match(line)
        if queue_match and current is not None:
            queue = queue_match.group(1)
            rest = queue_match.group(2).strip()
            if _SECOND_QUEUE_RE.search(rest):
                raise ParseError(f"{source_id}: merged line with multiple queues starting at {queue}: {line!r}")
            lower = rest.lower()
            if ":" in rest:
                try:
                    intervals = extract_intervals(rest)
                except ValueError as exc:
                    raise ParseError(f"{source_id}: bad time interval for queue {queue}: {exc}") from exc
                if not intervals:
                    raise ParseError(f"{source_id}: unparseable time text for queue {queue}: {rest!r}")
                current.queues[queue] = intervals
            elif any(hint in lower for hint in _NO_OUTAGE_HINTS):
                current.queues[queue] = []
            continue

        if _ADDITIVE_RE.search(line) and current is not None and not current.queues:
            current.is_additive = True
            continue

        notice = detect_special_day_notice(line)
        if _BLOCK_HEADER_RE.search(line) or notice is not None:
            day = parse_uk_date(line, ref_date)
            if day is None and notice is not None and not blocks:
                day = ref_date
            if day is not None:
                current = _Block(
                    day=day,
                    is_additive=bool(_ADDITIVE_RE.search(line)),
                    is_update=bool(_UPDATE_RE.search(line)),
                    special=notice,
                )
                blocks.append(current)

    return [b for b in blocks if b.queues or b.special is not None]


class KhmelnytskyiHoeParser(SourceParser):
    info = INFO

    def parse(self, raw: bytes, fetched_at: datetime) -> list[DaySchedule]:
        html_text = raw.decode("utf-8", errors="replace")
        lines = html_to_lines(html_text)
        if not lines:
            raise ParseError(f"{self.info.source_id}: empty HTML document")

        ref_date = fetched_at.astimezone(KYIV_TZ).date()
        blocks = _extract_blocks(lines, ref_date, self.info.source_id)
        if not blocks:
            raise ParseError(f"{self.info.source_id}: no GPV schedule blocks found")

        # Blocks appear newest-first on the page; replay oldest-first per day so updates layer on base.
        by_day_blocks: dict[date_type, list[_Block]] = {}
        for block in reversed(blocks):
            by_day_blocks.setdefault(block.day, []).append(block)

        schedules: list[DaySchedule] = []
        for day in sorted(by_day_blocks):
            day_blocks = by_day_blocks[day]
            latest = day_blocks[-1]
            if not latest.queues and latest.special == "emergency":
                schedules.extend(
                    DaySchedule(
                        region=self.info.region,
                        provider=self.info.provider,
                        queue=queue,
                        date=day,
                        status=ScheduleStatus.emergency,
                        slots=[],
                        source_url=self.info.url,
                        fetched_at=fetched_at,
                        kind=ScheduleKind.official,
                    )
                    for queue in STANDARD_12_QUEUES
                )
                continue
            if not latest.queues and latest.special == "gpv_cancelled":
                full_on = normalize_slots([], fill=SlotState.on)
                schedules.extend(
                    DaySchedule(
                        region=self.info.region,
                        provider=self.info.provider,
                        queue=queue,
                        date=day,
                        status=ScheduleStatus.schedule,
                        slots=full_on,
                        source_url=self.info.url,
                        fetched_at=fetched_at,
                        kind=ScheduleKind.official,
                    )
                    for queue in STANDARD_12_QUEUES
                )
                continue

            # Require at least one full/non-additive base block before applying partial additive patches.
            base_idx = next((i for i, b in enumerate(day_blocks) if not b.is_additive and len(b.queues) >= 6), None)
            if base_idx is None:
                continue

            merged_queues: dict[str, list[tuple[int, int]]] = {
                q: list(intervals) for q, intervals in day_blocks[base_idx].queues.items()
            }
            for patch in day_blocks[base_idx + 1 :]:
                if not patch.queues:
                    continue
                if patch.is_additive:
                    for queue, extra in patch.queues.items():
                        base_intervals = merged_queues.get(queue, [])
                        merged_queues[queue] = _coalesce_off_intervals(base_intervals + extra)
                elif len(patch.queues) >= 6 and not patch.is_update:
                    merged_queues = {q: list(intervals) for q, intervals in patch.queues.items()}
                else:
                    for queue, replacement in patch.queues.items():
                        merged_queues[queue] = list(replacement)

            for queue in sorted(merged_queues):
                coalesced = _coalesce_off_intervals(merged_queues[queue])
                raw_slots = [(s, e, SlotState.off) for s, e in coalesced]
                slots = normalize_slots(raw_slots, fill=SlotState.on)
                schedules.append(
                    DaySchedule(
                        region=self.info.region,
                        provider=self.info.provider,
                        queue=queue,
                        date=day,
                        status=ScheduleStatus.schedule,
                        slots=slots,
                        source_url=self.info.url,
                        fetched_at=fetched_at,
                        kind=ScheduleKind.official,
                    )
                )

        if not schedules:
            raise ParseError(f"{self.info.source_id}: no complete base schedule found")
        return schedules


parser = KhmelnytskyiHoeParser()
