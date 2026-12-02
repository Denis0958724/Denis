"""DISABLED by team decision D-013 (DECISIONS.md, 2026-12-03): data of the uapowerguardkit/outage-data-ua
mirror was obtained by passing DTEK bot protection, so it is not used. Kept only for the record; do not run.
"""
"""Labels for the DTEK images of uapowerguardkit/outage-data-ua from data/<region>.json of the SAME commit.

Input: sidecars in data/schedule_images/raw/dtek-*/ written by fetch_dtek_repo.py (repo_commit, repo_image,
paired_json_url). The JSON is read from the fetch cache (no new request if fetch_dtek_repo.py already ran).
Output: ml/datasets/schedule_images/annotations/<image-stem>.json, label_source "paired-json:<owner/repo>@<commit>".

JSON: fact.data[<unix ts of 00:00 Kyiv>]["GPV<q>"][<hour 1..24>] in
  yes -> on,on | no -> off,off | first -> off,on | second -> on,off | maybe -> maybe,maybe
  mfirst -> maybe,on | msecond -> on,maybe            (two 30-minute cells per hour)
Checks: gpv-all-today.png needs fact.today == the schedule date; gpv-all-tomorrow.png needs fact.today == the day
before and the schedule date present in fact.data; every group has 24 known hour codes; at least one group.
Rows: as in the repo template (schedule-shared.js buildGroups): union of preset.data and fact groups sorted
numerically; groups without fact data show "Дані графіка відсутні" (listed in "no_data_rows", no cells). Image check: height = 338 + 57 * rows (1325 px wide template);
a 395 px image is the "Помилка: відсутні дані на обрану дату" box and gets no label.

Usage: ml/.venv/Scripts/python.exe -I ml/datasets/schedule_images/scripts/pair_labels_dtek.py
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _polite import KYIV, Fetcher  # noqa: E402
from _d3common import RAW, make_label, write_label  # noqa: E402

RE_GPV = re.compile(r"^GPV\d+\.\d+$")
RE_NUM = re.compile(r"\d+")
CODE = {"yes": ("on", "on"), "no": ("off", "off"), "first": ("off", "on"), "second": ("on", "off"),
        "maybe": ("maybe", "maybe"), "mfirst": ("maybe", "on"), "msecond": ("on", "maybe")}


def kyiv_midnight_ts(d: date) -> int:
    return int(datetime(d.year, d.month, d.day, tzinfo=KYIV).timestamp())


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    f = Fetcher()
    ok = rejected = 0
    for side in sorted(RAW.glob("dtek-*/*.json")):
        meta = json.loads(side.read_text(encoding="utf-8"))
        img = side.with_name(meta["file_name"])
        try:
            d = date.fromisoformat(meta["schedule_date"])
            r = f.get(meta["paired_json_url"])
            if r.status != 200:
                raise ValueError(f"json HTTP {r.status}")
            data = r.json()
            fact = data.get("fact") or {}
            today_ts = int(fact.get("today") or 0)
            want = kyiv_midnight_ts(d)
            if meta["repo_image"] == "gpv-all-today.png":
                if today_ts != want:
                    raise ValueError(f"fact.today {today_ts} != {want}")
            else:
                if today_ts != kyiv_midnight_ts(d - timedelta(days=1)):
                    raise ValueError("tomorrow image but fact.today is not the previous day")
            day = (fact.get("data") or {}).get(str(want))
            if not day:
                raise ValueError("no fact data for the schedule date")
            preset = data.get("preset") or {}
            sch_names = preset.get("sch_names") or {}
            # Same row rule as the repo template (templates/html/schedule-shared.js, buildGroups): rows are the
            # union of preset.data groups and the day's fact groups, sorted numerically; a group without fact data
            # is drawn as "Дані графіка відсутні" (listed in "no_data_rows", no cells).
            keys = {k for k in list(preset.get("data") or {}) + list(day) if RE_GPV.match(k)}
            drawn = sorted(keys, key=lambda k: tuple(int(x) for x in RE_NUM.findall(k)))
            order = [g for g in drawn if g in day]
            no_data = [g.replace("GPV", "") for g in drawn if g not in day]
            cells: dict[str, list[str]] = {}
            unknown: list[str] = []
            for g in order:
                hours = day[g]
                row: list[str] = []
                for h in range(1, 25):
                    code = str(hours.get(str(h), "")).strip().lower()
                    if code not in CODE:
                        unknown.append(f"{g}:{h}={code}")
                        break
                    row.extend(CODE[code])
                if len(row) == 48:
                    cells[g.replace("GPV", "")] = row
            if unknown:
                raise ValueError(f"unknown codes {unknown[:3]}")
            if not cells:
                raise ValueError("no groups")
            # Image-side check: the template is 1325 px wide, 338 px of title/header/legend plus 57 px per group
            # row (verified on 12/24/36/60/66-row images). A 395 px image is the "no data for this date" box.
            h = int(meta["height"])
            if meta["width"] != 1325 or (h - 338) % 57:
                raise ValueError(f"unexpected image size {meta['width']}x{h}")
            row_rule = "union(preset.data, fact) sorted numerically"
            if (h - 338) // 57 != len(drawn):
                # Older template (seen on images before ~2026-10-30): only the day's fact groups, same sorting,
                # row labels "Черга N.M". Accept it only when the image row count matches exactly.
                fact_only = sorted((k for k in day if RE_GPV.match(k)),
                                   key=lambda k: tuple(int(x) for x in RE_NUM.findall(k)))
                if (h - 338) // 57 != len(fact_only):
                    raise ValueError(f"image has {(h - 338) // 57} rows, JSON gives {len(drawn)} drawn rows")
                drawn, no_data, row_rule = fact_only, [], "fact groups only, sorted numerically (older template)"
                order = list(fact_only)
            layout = (f"repo template (not official DTEK artwork): title 'Графік відключень на <date> по всіх групах', "
                      f"{len(drawn)} group rows x 24 hour columns (00-01..23-24, vertical header text), half-hour "
                      f"states drawn as half cells; legend at the bottom")
            label = make_label(meta["provider"], d.isoformat(), 30, cells, layout,
                               f"paired-json:{meta['via'].split(' ')[0]}@{meta['repo_commit']}",
                               {"row_order": [g.replace("GPV", "") for g in drawn],
                                "no_data_rows": no_data,
                                "row_rule": row_rule,
                                "paired_json_url": meta["paired_json_url"],
                                "source_updated": fact.get("update"),
                                "attention": (data.get("attention") or {}).get("text") if isinstance(
                                    data.get("attention"), dict) else None,
                                "label_note": "cells from fact.data of the JSON committed together with the image"})
            write_label(img, label)
            ok += 1
        except (ValueError, KeyError) as ex:
            rejected += 1
            print("reject", img.name, ex)
    print(f"labels written: {ok}, rejected: {rejected}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
