"""Labels for Lvivoblenergo images from the text version published with the same archive item (rawHtml).

Input: sidecars data/schedule_images/raw/loe-lviv/*.json written by fetch_loe.py (field "paired_text").
Output: ml/datasets/schedule_images/annotations/<image-stem>.json (D3 format + region + label_source).

Text format (one line per sub-queue):
  "Графік погодинних відключень на 03.12.2026" / "Інформація станом на 20:44 02.12.2026"
  "Група 1.1. Електроенергії немає з 08:00 до 11:30, з 18:00 до 21:00."  or  "Група 1.1. Електроенергія є."
Checks (a label is written only if all pass):
  - the date in the text equals the file's schedule date;
  - the archive "передано" date is the schedule date or the day before;
  - exactly the 12 sub-queues 1.1 .. 6.2, every line understood, no empty or backwards interval
    (the archive holds a test item with "з 00:00 до 00:00" everywhere; it is rejected).
The text has no "maybe" state; cells are on/off. "до 24:00" / "до 00:00" at the end means midnight.

Usage: ml/.venv/Scripts/python.exe -I ml/datasets/schedule_images/scripts/pair_labels_loe.py
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _d3common import RAW, STD_QUEUES, cells_from_off_intervals, hm_to_min, make_label, write_label  # noqa: E402

PROVIDER = "loe-lviv"
RE_HEAD = re.compile(r"Графік погодинних відключень на (\d\d)\.(\d\d)\.(\d{4})")
RE_ASOF = re.compile(r"станом на (\d{1,2}:\d\d) (\d\d\.\d\d\.\d{4})")
RE_LINE = re.compile(r"Група (\d+\.\d+)\.\s*(.*)")
RE_RANGE = re.compile(r"з (\d{1,2}:\d\d) до (\d{1,2}:\d\d)")


def parse(text: str) -> tuple[str, dict[str, list[tuple[int, int]]], str | None]:
    plain = re.sub(r"<[^>]+>", "\n", text)
    head = RE_HEAD.search(plain)
    if not head:
        raise ValueError("no date header")
    d = f"{head.group(3)}-{head.group(2)}-{head.group(1)}"
    asof = RE_ASOF.search(plain)
    groups: dict[str, list[tuple[int, int]]] = {}
    for line in (x.strip() for x in plain.splitlines()):
        m = RE_LINE.match(line)
        if not m:
            continue
        q, rest = m.group(1), m.group(2).strip()
        if q in groups:
            raise ValueError(f"duplicate group {q}")
        if re.fullmatch(r"Електроенергія є\.?", rest):
            groups[q] = []
            continue
        if not rest.startswith("Електроенергії немає"):
            raise ValueError(f"unknown phrase for {q}: {rest[:60]}")
        ranges = RE_RANGE.findall(rest)
        leftover = RE_RANGE.sub("", rest.replace("Електроенергії немає", "")).strip(" ,.")
        if not ranges or leftover:
            raise ValueError(f"cannot read ranges for {q}: {rest[:80]}")
        ivs = []
        for a_, b_ in ranges:
            a, b = hm_to_min(a_), hm_to_min(b_)
            if b == 0:
                b = 24 * 60
            if b <= a:
                raise ValueError(f"empty/backwards range {a_}-{b_} in {q}")
            ivs.append((a, b))
        groups[q] = ivs
    return d, groups, (f"{asof.group(2)} {asof.group(1)}" if asof else None)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ok = rejected = 0
    reasons: dict[str, int] = {}
    for side in sorted((RAW / PROVIDER).glob("*.json")):
        meta = json.loads(side.read_text(encoding="utf-8"))
        img = side.with_name(meta["file_name"])
        try:
            if not meta.get("paired_text"):
                raise ValueError("no paired text")
            d, groups, asof = parse(meta["paired_text"])
            if d != meta["schedule_date"]:
                raise ValueError(f"text date {d} != file date {meta['schedule_date']}")
            sent = date.fromisoformat(meta["published_at"][:10])
            if date.fromisoformat(d) not in (sent, sent + timedelta(days=1)):
                raise ValueError(f"schedule date {d} too far from transfer date {sent}")
            if sorted(groups) != sorted(STD_QUEUES):
                raise ValueError(f"queues {sorted(groups)}")
            bounds = [x for ivs in groups.values() for iv in ivs for x in iv]
            slot = 30 if all(b % 30 == 0 for b in bounds) else 15
            if any(b % slot for b in bounds):
                raise ValueError("boundaries not on a 15-minute grid")
            cells = {q: cells_from_off_intervals(groups[q], slot) for q in STD_QUEUES}
            variant = meta.get("variant", "desktop")
            layout = ("12 cards in 2 rows x 6 (desktop); per card: sub-queue badge, 'Електроенергії немає' and "
                      "off ranges 'з HH:MM по HH:MM' as text; no grid") if variant == "desktop" else \
                     ("12 cards in 6 rows x 2 (mobile); per card: sub-queue badge and off ranges as text; no grid")
            label = make_label(PROVIDER, d, slot, cells, layout,
                               f"paired-json:{meta['list_url']}#menu_items/{meta['archive_item_id']}",
                               {"source_as_of": asof, "variant": variant,
                                "label_note": "cells from the rawHtml text of the same archive item as the image"})
            write_label(img, label)
            ok += 1
        except (ValueError, KeyError) as ex:
            rejected += 1
            key = str(ex).split(":")[0][:50]
            reasons[key] = reasons.get(key, 0) + 1
            print("reject", img.name, ex)
    print(f"labels written: {ok}, rejected: {rejected}, reasons: {reasons}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
