"""Turn read-off outage intervals into D3 label JSON (ml/DATA_CONTRACT.md format).

Input JSONL (one line per image), written by a person or agent who read the image:
    {"image": "data/schedule_images/raw/sumyoblenergo/sumyoblenergo_20261203_1.png",
     "queues": {"1.1": [["08:00", "12:00"], ["16:00", "20:00"]], "1.2": [], ...},
     "maybe": {"1.1": [["20:00", "22:00"]]},          # optional
     "unreadable": ["3.2"],                             # optional
     "reader": "vision:<agent-id>", "notes": "..."}
Intervals are outage intervals (no power), times HH:MM on a 30 min grid, end may be 24:00.

Usage: intervals_to_label.py <input.jsonl> [--provider sumyoblenergo]
Writes ml/datasets/schedule_images/annotations/<image-stem>.json, refuses bad input.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _d3common import ANN  # noqa: E402  (D3_ANN, T-096)

QUEUES = [f"{q}.{s}" for q in range(1, 7) for s in (1, 2)]
REGION = {"sumyoblenergo": "sumy", "chernihivoblenergo": "chernihiv", "khmelnytskoblenergo": "khmelnytskyi",
          "zakarpattiaoblenergo": "zakarpattia", "volynoblenergo": "volyn"}
RE_T = re.compile(r"^([01]\d|2[0-4]):(00|30)$")


def slot(t: str) -> int:
    m = RE_T.match(t)
    if not m:
        raise ValueError(f"bad time {t!r} (need HH:00 or HH:30)")
    v = int(m.group(1)) * 2 + (1 if m.group(2) == "30" else 0)
    if v > 48:
        raise ValueError(f"time after 24:00: {t}")
    return v


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    a = ap.parse_args()
    ok, errs = 0, []
    for ln, line in enumerate(Path(a.input).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        d = json.loads(line)
        img = ROOT / d["image"]
        try:
            if not img.exists():
                raise ValueError(f"image not found {d['image']}")
            side = json.loads(img.with_suffix(".json").read_text(encoding="utf-8"))
            provider = side["provider"]
            unread = set(d.get("unreadable", []))
            cells = {}
            for q in QUEUES:
                if q in unread:
                    continue
                if q not in d["queues"]:
                    raise ValueError(f"queue {q} missing (list it as [] if no outages, or in unreadable)")
                row = ["on"] * 48
                for kind, src in (("off", d["queues"]), ("maybe", d.get("maybe", {}))):
                    for s, e in src.get(q, []):
                        s0, e0 = slot(s), slot(e)
                        if e0 <= s0:
                            raise ValueError(f"{q}: empty or reversed interval {s}-{e}")
                        for k in range(s0, e0):
                            row[k] = kind
                cells[q] = row
            label = {"provider": provider, "region": REGION.get(provider, side.get("region")),
                     "date": side["schedule_date"], "slot_minutes": 30,
                     "queues": [q for q in QUEUES if q not in unread], "cells": cells, "table_bbox": None,
                     "layout_note": d.get("notes", ""), "label_source": f"read-intervals:{d.get('reader', 'unknown')}"}
            if unread:
                label["unreadable"] = sorted(unread)
            ANN.mkdir(parents=True, exist_ok=True)
            (ANN / f"{img.stem}.json").write_text(json.dumps(label, ensure_ascii=False, indent=1), encoding="utf-8")
            ok += 1
        except (ValueError, KeyError) as e:
            errs.append(f"line {ln} {d.get('image')}: {e}")
    for e in errs:
        print("ERROR", e)
    print(f"written {ok}, errors {len(errs)}")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
