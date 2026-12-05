"""Entry point of the schedule image parser.

parse_image(rgb) -> ParseResult with 48 half-hour states per queue, per-slot confidence and notes.
to_schedule_days(result, ...) -> list of ScheduleDay dicts (docs/CONTRACTS.md section 1, kind=photo).
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

import numpy as np

from schedparse import cells
from schedparse.grid import Grid, complete_rows, find_grids

SLOTS = 48


@dataclass
class ParseResult:
    queues: dict[str, list[str]] = field(default_factory=dict)        # queue -> 48 states
    confidence: dict[str, list[float]] = field(default_factory=dict)  # queue -> 48 values 0..1
    layout: str = "none"
    date: str | None = None
    notes: list[str] = field(default_factory=list)

    @property
    def cell_confidence_min(self) -> float:
        vals = [v for row in self.confidence.values() for v in row]
        return float(min(vals)) if vals else 0.0

    def to_json(self) -> dict:
        return {"layout": self.layout, "date": self.date, "slot_minutes": 30, "queues": self.queues,
                "cell_confidence_min": round(self.cell_confidence_min, 3), "notes": self.notes}


def default_queue_names(n_rows: int) -> list[str]:
    if n_rows == 12:
        return [f"{q}.{s}" for q in range(1, 7) for s in (1, 2)]
    if n_rows == 6:
        return [str(q) for q in range(1, 7)]
    return [f"{q}.1" for q in range(1, n_rows + 1)]


def _day_layout(grids: list[Grid]) -> tuple[list[tuple[Grid, int, int]], str]:
    """Pick the grids that make one day. Returns [(grid, slots_per_col, slot_offset)], layout name."""
    if not grids:
        return [], "none"
    g24 = [g for g in grids if g.n_cols == 24]
    if len(g24) >= 2:
        a, b = g24[0], g24[1]
        same_rows = a.n_rows == b.n_rows
        aligned = abs(a.xs[0] - b.xs[0]) < 0.05 * (a.xs[-1] - a.xs[0])
        if same_rows and aligned and b.ys[0] > a.ys[-1]:
            return [(a, 1, 0), (b, 1, 24)], "two_halves_30min"
    g = max(grids, key=lambda x: x.score)
    if g.n_cols == 48:
        return [(g, 1, 0)], "single_30min"
    if g.n_cols == 24:
        return [(g, 2, 0)], "single_hourly"
    if g.n_cols == 12:
        return [(g, 4, 0)], "single_2hour"
    return [], "unsupported"


def parse_text_image(img_rgb: np.ndarray, text_reader) -> ParseResult:
    """Fallback for list/card layouts (Chernihiv, Lviv, Sumy): text lines read by the digit CRNN.

    text_reader: callable(list of RGB crops) -> list[(text, conf)]. Returns queues as 48 slots.
    Slot confidence is the OCR confidence of the line the interval was read from: an unsure line
    never turns into a confident slot, and an unread value is never substituted.
    """
    from schedparse.text import (
        date_parts,
        detect_lines,
        intervals_to_slots,
        iso_date,
        parse_list_layout,
        read_lines,
    )

    res = ParseResult()
    res.layout = "text_list"
    lines = detect_lines(img_rgb)
    if not lines or text_reader is None:
        res.notes.append("no_text_lines")
        return res
    lines = read_lines(img_rgb, lines, text_reader)
    chosen_date: str | None = None
    chosen_text: str | None = None
    chosen_has_year = False
    for t in lines:
        if chosen_text is not None and chosen_has_year:
            break
        if t.conf < 0.7:
            continue
        parts = date_parts(t.text)
        if parts is None:
            continue
        day, month, year = parts
        iso = iso_date(day, month, year)
        if chosen_text is None or (not chosen_has_year and year is not None):
            chosen_date = iso
            chosen_text = t.text.strip()
            chosen_has_year = year is not None
    if chosen_text is not None:
        res.date = chosen_date
        res.notes.append(f"date_from_text={chosen_text}")
        if chosen_date is None:
            res.notes.append("date_year_missing")
    per_queue, conf_by_iv, notes = parse_list_layout(lines)
    res.notes.extend(notes)
    for q, ivs in per_queue.items():
        if not ivs:
            continue
        res.queues[q] = intervals_to_slots(ivs)
        # Slots outside the read intervals are "on" because those intervals were the only outages
        # in the row, so they inherit the weakest line of the queue instead of 0.0. A zero there
        # made cell_confidence_min always 0 for a text parse, and the app then warned "low
        # confidence" even on a clean read (the client shows the minimum, T-089a).
        q_conf = min(conf_by_iv.get((a, b), 0.0) for a, b in ivs)
        conf = [q_conf] * SLOTS
        for a, b in ivs:
            c = conf_by_iv.get((a, b), 0.0)
            for i in range(SLOTS):
                s0, s1 = i * 30, (i + 1) * 30
                if min(s1, b) - max(s0, a) >= 15:
                    conf[i] = max(conf[i], c)
        res.confidence[q] = [round(v, 3) for v in conf]
    if not res.queues:
        res.notes.append("no_queues_in_text")
    return res


def parse_image(img_rgb: np.ndarray, palette_model=None, text_reader=None) -> ParseResult:
    res = ParseResult()
    grids = find_grids(img_rgb)
    parts, layout = _day_layout(grids)
    if len(parts) == 1:  # one table for the whole day: a run of 8 or 13 rows means rows were lost or a band added
        g, note = complete_rows(img_rgb, parts[0][0])
        if note:
            parts = [(g, parts[0][1], parts[0][2])]
            res.notes.append(note)
    res.layout = layout
    if not parts:
        res.notes.append("table_not_found")
        if text_reader is not None:
            from schedparse.cards import read_card_grid
            from schedparse.rows import read_row_table

            cards = read_card_grid(img_rgb, text_reader)
            if cards is not None and len(cards.queues) >= 4:
                cards.notes.extend(res.notes)
                return cards
            rows = read_row_table(img_rgb, text_reader)
            if rows is not None and len(rows.queues) >= 4:
                rows.notes.extend(res.notes)
                return rows
            tr = parse_text_image(img_rgb, text_reader)
            if tr.queues:
                tr.notes.extend(res.notes)
                return tr
        return res
    n_rows = parts[0][0].n_rows
    lab = np.zeros((n_rows, SLOTS, 3), np.float32)
    tex = np.zeros((n_rows, SLOTS), np.float32)
    for g, spc, off in parts:
        s = cells.sample(img_rgb, g, spc)
        n = s.lab.shape[1]
        lab[:, off:off + n] = s.lab
        tex[:, off:off + n] = s.texture
    labels, centres = cells.cluster_colors(lab)
    if palette_model is not None:
        feats = cells.cluster_features(centres, labels, tex)
        probs = palette_model(feats)
        states, conf = probs.argmax(1), probs.max(1)
    else:
        states, conf = cells.rule_states(centres, labels, tex)
    slot_state = states[labels].reshape(n_rows, SLOTS)
    slot_conf = conf[labels].reshape(n_rows, SLOTS)
    names = default_queue_names(n_rows)
    for i, q in enumerate(names):
        res.queues[q] = [cells.STATES[int(v)] for v in slot_state[i]]
        res.confidence[q] = [round(float(v), 3) for v in slot_conf[i]]
    res.notes.append(f"clusters={len(centres)}")
    return res


def compress(states: list[str], slot_minutes: int = 30) -> list[dict]:
    out: list[dict] = []
    for i, s in enumerate(states):
        start = i * slot_minutes
        if out and out[-1]["state"] == s:
            out[-1]["_end"] = start + slot_minutes
        else:
            out.append({"_start": start, "_end": start + slot_minutes, "state": s})
    def fmt(m: int) -> str:
        return f"{m // 60:02d}:{m % 60:02d}"
    return [{"start": fmt(o["_start"]), "end": fmt(o["_end"]), "state": o["state"]} for o in out]


def to_schedule_days(res: ParseResult, region: str, provider: str, date: str, fetched_at: str,
                     source_url: str = "") -> list[dict]:
    days = []
    for q, states in res.queues.items():
        slots = compress(states)
        canon = json.dumps({"region": region, "provider": provider, "queue": q, "date": date,
                            "status": "schedule", "slots": slots}, sort_keys=True, ensure_ascii=False)
        days.append({"region": region, "provider": provider, "queue": q, "date": date, "status": "schedule",
                     "slots": slots, "source_url": source_url, "fetched_at": fetched_at,
                     "version_hash": "sha256:" + hashlib.sha256(canon.encode()).hexdigest(), "kind": "photo"})
    return days

def to_contract(res: ParseResult, region: str | None = None, provider: str | None = None,
                date: str | None = None, fetched_at: str = "", source_url: str = "") -> dict:
    """The CONTRACTS section 5 output of schedule_image_parser.

    {days (kind "photo"), cell_confidence_min, notes} plus region/provider/date as separate
    nullable fields: a photo does not know them, so the server never invents "photo" values -
    the client fills region/provider from its own selection (CONTRACTS 1) when it saves the day.
    """
    day_date = date or res.date
    days = []
    for q, states in res.queues.items():
        slots = compress(states)
        day = {"queue": q, "date": day_date, "status": "schedule", "slots": slots, "kind": "photo"}
        if region is not None:
            day["region"] = region
        if provider is not None:
            day["provider"] = provider
        if fetched_at:
            day["fetched_at"] = fetched_at
        if source_url:
            day["source_url"] = source_url
        days.append(day)
    return {"days": days, "region": region, "provider": provider, "date": day_date,
            "cell_confidence_min": round(res.cell_confidence_min, 3), "notes": list(res.notes)}
