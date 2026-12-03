"""Record visual review decisions for one contact sheet (owner: claude-h7w2, T-064).

Every image on the sheet gets one row in ml/datasets/scraping/review.csv (file is the key,
a later decision replaces an earlier one). Images not listed in any option are kept in the sheet's class.

    ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/review.py giz__other__00 \
        --reject 3,5,17 --reason-reject "not a device" \
        --move router:8,9 --move other:12 \
        --studio 1,2,14 --dark 20 \
        --d2 led_indicator:4,6 --d2 display_percent:30 \
        --d2only 40

Options:
  --reject N,..        drop (wrong object, collage, drawing, watermark, text-only), reason from --reason-reject
  --people N,..        drop: person, face or body part in frame
  --dup N,..           drop: same object as another kept image (another view or crop)
  --bad N,..           drop: partial, sliver, blurred or too small
  --move CLASS:N,..    keep, but in another class (D1 class name)
  --studio N,..        plain or white background (product shot)
  --dark N,..          dark scene or flashlight light
  --d2 KIND:N,..       also a good candidate for D2 (led_indicator or display_percent), stays in D1
  --d2only N,..        D2 candidate only, not a D1 sample (for led_indicator/display_percent sheets: kept by default)
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import DATA, now_kyiv  # noqa: E402

REVIEW = Path(__file__).resolve().parent / "review.csv"
FIELDS = ["file", "source", "sheet_class", "decision", "class", "studio", "light", "d2", "reason", "reviewer", "reviewed_at"]
D1 = ["powerbank", "power_station", "laptop", "smartphone", "tablet", "router", "ups", "rechargeable_lamp",
      "battery_12v", "other"]
D2 = ["led_indicator", "display_percent"]
REVIEWER = "claude-h7w2"


def nums(s: str) -> list[int]:
    out = []
    for part in s.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-")
            out.extend(range(int(a), int(b) + 1))
        else:
            out.append(int(part))
    return out


def load() -> dict[str, dict]:
    if not REVIEW.exists():
        return {}
    with REVIEW.open(encoding="utf-8", newline="") as f:
        return {r["file"]: r for r in csv.DictReader(f)}


def save(rows: dict[str, dict]) -> None:
    tmp = REVIEW.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        for k in sorted(rows):
            w.writerow({c: rows[k].get(c, "") for c in FIELDS})
    tmp.replace(REVIEW)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("sheet")
    ap.add_argument("--reject", default="")
    ap.add_argument("--reason-reject", default="wrong object or unusable")
    ap.add_argument("--reject2", default="")
    ap.add_argument("--reason-reject2", default="wrong object or unusable")
    ap.add_argument("--people", default="", help="reject: person, face or body part in frame")
    ap.add_argument("--dup", default="", help="reject: same object as another kept image")
    ap.add_argument("--bad", default="", help="reject: partial, sliver, blurred or too small crop")
    ap.add_argument("--private", default="", help="reject: document, name badge, password or network key, serial label")
    ap.add_argument("--packaging", default="", help="reject: product box, advert or printed packaging instead of the device")
    ap.add_argument("--move", action="append", default=[])
    ap.add_argument("--studio", default="")
    ap.add_argument("--dark", default="")
    ap.add_argument("--d2", action="append", default=[])
    ap.add_argument("--d2only", default="")
    ap.add_argument("--notd2", default="", help="on D2 sheets: moved images are D1 samples only")
    a = ap.parse_args()

    idx_path = DATA / "_review" / f"{a.sheet}.json"
    index = {int(k): v for k, v in json.loads(idx_path.read_text(encoding="utf-8")).items()}
    source, sheet_class, _nn = a.sheet.split("__")
    rows = load()
    reasons: dict[int, str] = {}
    for opt, why in ((a.reject, a.reason_reject), (a.reject2, a.reason_reject2), (a.bad, "partial, sliver, blurred or too small"),
                     (a.dup, "same object as another kept image"), (a.people, "person, face or body part in frame"),
                     (a.private, "document, badge, network key or serial label in frame"),
                     (a.packaging, "product box, advert or packaging")):
        for n in nums(opt):
            reasons[n] = why
    reject = set(reasons)
    studio = set(nums(a.studio))
    dark = set(nums(a.dark))
    d2only = set(nums(a.d2only))
    notd2 = set(nums(a.notd2))
    moves: dict[int, str] = {}
    for m in a.move:
        cls, _, ns = m.partition(":")
        if cls not in D1:
            ap.error(f"unknown class {cls}")
        for n in nums(ns):
            moves[n] = cls
    d2: dict[int, str] = {}
    for m in a.d2:
        kind, _, ns = m.partition(":")
        if kind not in D2:
            ap.error(f"unknown D2 kind {kind}")
        for n in nums(ns):
            d2[n] = kind
    for n in reject | set(moves) | studio | dark | set(d2) | d2only:
        if n not in index:
            ap.error(f"number {n} is not on sheet {a.sheet}")
    is_d2_sheet = sheet_class in D2
    for n, f in index.items():
        row = {"file": f, "source": source, "sheet_class": sheet_class, "reviewer": REVIEWER, "reviewed_at": now_kyiv(),
               "studio": "1" if n in studio else "0", "light": "dark" if n in dark else "normal", "d2": "",
               "reason": ""}
        if n in reject:
            row.update(decision="reject", **{"class": ""}, reason=reasons[n])
        elif is_d2_sheet:
            # D2 sheets: kept images are D2 candidates; --move also makes them a D1 sample of that class;
            # --notd2 keeps a moved image for D1 only (no indicator or display to annotate)
            row.update(decision="keep", **{"class": moves.get(n, "")}, d2="" if n in notd2 else sheet_class)
        elif n in d2only:
            row.update(decision="keep", **{"class": ""}, d2=d2.get(n, "led_indicator"))
        else:
            row.update(decision="keep", **{"class": moves.get(n, sheet_class)}, d2=d2.get(n, ""))
        rows[f] = row
    save(rows)
    kept = sum(1 for n in index if n not in reject)
    print(f"{a.sheet}: {len(index)} images, kept {kept}, rejected {len(reject)}, moved {len(moves)}, "
          f"studio {len(studio)}, d2 {len(d2) + len(d2only)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
