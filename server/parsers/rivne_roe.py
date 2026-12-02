"""Rivne Oblast: Rivneoblenergo official HTML schedule table.

Endpoint: https://www.roe.vsei.ua/disconnections (allowed by robots.txt).
Contains a clean HTML table with subqueue header row ("Підчерга | 1.1 | 1.2 | ... | 6.2") and
rows keyed by date ("02.12.2026 | 14:00 - 18:00 | ...").
"""

from __future__ import annotations

import re
from datetime import datetime
from html.parser import HTMLParser

from server.models import DaySchedule, ScheduleKind, ScheduleStatus, SlotState, normalize_slots
from server.parsers._text_utils import DMY_DATE_RE, extract_intervals, parse_kyiv_dmy_hm
from server.parsers.base import ParseError, SourceInfo, SourceParser

INFO = SourceInfo(
    source_id="rivne_roe",
    region="rivne",
    provider="oblenergo-rivne",
    provider_name_uk="Рівнеобленерго",
    provider_name_en="Rivneoblenergo",
    url="https://www.roe.vsei.ua/disconnections",
    public_url="https://www.roe.vsei.ua/disconnections",
    label_uk="Рівнеобленерго",
    label_en="Rivneoblenergo",
    poll_minutes=15,
)

_QUEUE_RE = re.compile(r"^[1-6]\.[12]$")
_UPDATED_RE = re.compile(r"Оновлено:\s*(\d{2}\.\d{2}\.\d{4})\s+(\d{1,2}:\d{2})", re.IGNORECASE)
_NO_OUTAGE_HINTS = (
    "не вимикається",
    "без відключень",
    "відключень не планується",
    "відключень немає",
    "не планується",
    "світло є",
)


class _TableExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: list[list[list[str]]] = []
        self._table: list[list[str]] | None = None
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lower = tag.lower()
        if lower == "table":
            self._table = []
        elif lower == "tr" and self._table is not None:
            self._row = []
        elif lower in {"td", "th"} and self._row is not None:
            self._cell = []
        elif lower == "br" and self._cell is not None:
            self._cell.append(" ; ")

    def handle_endtag(self, tag: str) -> None:
        lower = tag.lower()
        if lower in {"td", "th"} and self._cell is not None and self._row is not None:
            text = re.sub(r"\s+", " ", "".join(self._cell).replace("\xa0", " ")).strip()
            self._row.append(text)
            self._cell = None
        elif lower in {"p", "div", "li"} and self._cell is not None:
            self._cell.append(" ; ")
        elif lower == "tr" and self._row is not None and self._table is not None:
            if any(self._row):
                self._table.append(self._row)
            self._row = None
        elif lower == "table" and self._table is not None:
            self.tables.append(self._table)
            self._table = None

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)


class RivneRoeParser(SourceParser):
    info = INFO

    def parse(self, raw: bytes, fetched_at: datetime) -> list[DaySchedule]:
        html_text = raw.decode("utf-8", errors="replace")

        source_updated_at: datetime | None = None
        upd = _UPDATED_RE.search(html_text)
        if upd:
            source_updated_at = parse_kyiv_dmy_hm(upd.group(1), upd.group(2))

        extractor = _TableExtractor()
        extractor.feed(html_text)
        extractor.close()

        schedules: list[DaySchedule] = []
        for table in extractor.tables:
            header_idx: int | None = None
            queue_cols: list[tuple[int, str]] = []
            for idx, row in enumerate(table):
                cols = [(col_i, cell.strip()) for col_i, cell in enumerate(row) if _QUEUE_RE.match(cell.strip())]
                if len(cols) >= 6:
                    header_idx = idx
                    queue_cols = cols
                    break
            if header_idx is None:
                continue

            for row in table[header_idx + 1 :]:
                if not row:
                    continue
                date_match = DMY_DATE_RE.search(row[0])
                if not date_match:
                    continue
                day_dt = parse_kyiv_dmy_hm(date_match.group(0), "00:00")
                if day_dt is None:
                    continue
                day = day_dt.date()

                for col_i, queue in queue_cols:
                    cell = row[col_i] if col_i < len(row) else ""
                    lower = cell.lower()
                    raw_slots: list[tuple[int, int, SlotState]] = []
                    # Check explicit time intervals FIRST so wording like "світла немає 14:00 - 18:00"
                    # is never mistaken for "no outages".
                    if ":" in cell:
                        try:
                            intervals = extract_intervals(cell)
                        except ValueError as exc:
                            raise ParseError(
                                f"{self.info.source_id}: bad cell {cell!r} for {queue} on {day}: {exc}"
                            ) from exc
                        if intervals:
                            raw_slots = [(s, e, SlotState.off) for s, e in intervals]
                        else:
                            raw_slots = [(0, 24 * 60, SlotState.maybe)]
                    elif cell and cell not in {"-", "—", "–"} and not any(h in lower for h in _NO_OUTAGE_HINTS):
                        # Non-empty unexpected wording without intervals: never assume power is on.
                        raw_slots = [(0, 24 * 60, SlotState.maybe)]

                    try:
                        slots = normalize_slots(raw_slots, fill=SlotState.on)
                    except ValueError as exc:
                        raise ParseError(f"{self.info.source_id}: bad slots for {queue} on {day}: {exc}") from exc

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
                            source_updated_at=source_updated_at,
                        )
                    )
            if schedules:
                break

        if not schedules:
            raise ParseError(f"{self.info.source_id}: no GPV schedule table rows found")
        return schedules


parser = RivneRoeParser()
