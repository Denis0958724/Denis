"""T-115: how often Model 3 gets the schedule date right, on the path the server runs.

Every image of the chosen splits goes through schedparse.pipeline.parse_schedule_photo, then
through the server's year check (schedparse.text.photo_date_plausible) against the request date.
The request date is the post's published_at: a user imports a fresh post. The result is compared
with schedule_date from the image's JSON:
  ok    - the date the picture shows;
  wrong - another date, and the user is not warned (the worst case);
  none  - no date: the server answers with the request date and the note date_from_fetch.
Only dates are scored here; cells and queues are eval_schedule_seg.py's job.
Images flagged excluded in the manifest are skipped, as in eval_schedule_parser.py.

Usage (from ml/):
    CUDA_VISIBLE_DEVICES= .venv/Scripts/python.exe -X utf8 eval_schedule_dates.py --splits train,val
    CUDA_VISIBLE_DEVICES= .venv/Scripts/python.exe -X utf8 eval_schedule_dates.py --set fresh --out x.json
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

ML = Path(__file__).resolve().parent
ROOT = ML.parent
sys.path.insert(0, str(ML))

import eval_schedule_parser as E  # noqa: E402
from schedparse.pipeline import parse_schedule_photo  # noqa: E402
from schedparse.text import photo_date_plausible  # noqa: E402

KINDS = ("ok", "wrong", "none")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=("d3", "fresh"), default="d3")
    ap.add_argument("--splits", default="train,val", help="d3 only; D3-fresh is all test")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    if a.set == "fresh":
        E.RAW = ROOT / "data" / "schedule_images" / "fresh"
        E.MANIFEST = ROOT / "ml" / "datasets" / "schedule_images" / "manifest_fresh.csv"
        want = {"test"}
    else:
        want = {s for s in a.splits.split(",") if s}
    models = ML / "models"
    splits = E.manifest_splits()
    skip = E.excluded_files()
    per: dict[str, dict[str, int]] = defaultdict(lambda: dict.fromkeys(KINDS, 0))
    rows = []
    for side_path in sorted(E.RAW.glob("*/*.json")):
        side = json.loads(side_path.read_text(encoding="utf-8"))
        img_path = side_path.with_name(side.get("file_name", side_path.stem + ".png"))
        if not img_path.exists() or img_path.name in skip or splits.get(img_path.name) not in want:
            continue
        truth, published = side.get("schedule_date"), side.get("published_at")
        if not truth or not published:
            continue
        request = dt.date.fromisoformat(published[:10])
        res = parse_schedule_photo(np.asarray(Image.open(img_path).convert("RGB")), models)
        got = res.date if res.date is not None and photo_date_plausible(res.date, request) else None
        kind = "none" if got is None else ("ok" if got == truth else "wrong")
        prov = side_path.parent.name
        per[prov][kind] += 1
        rows.append({"image": img_path.name, "split": splits.get(img_path.name), "provider": prov,
                     "layout": res.layout, "truth": truth, "read": res.date, "got": got, "kind": kind,
                     "date_notes": [n for n in res.notes if n.startswith("date")]})
        if kind != "ok":
            print(f"{kind:5s} {img_path.stem} truth={truth} read={res.date} {rows[-1]['date_notes']}", flush=True)
    total = {k: sum(c[k] for c in per.values()) for k in KINDS}
    n = sum(total.values())
    print(f"\n{'provider':24s}   ok wrong none")
    for prov, c in sorted(per.items()):
        print(f"{prov:24s} {c['ok']:4d} {c['wrong']:5d} {c['none']:4d}")
    print(f"{'ALL':24s} {total['ok']:4d} {total['wrong']:5d} {total['none']:4d}  "
          f"(n={n}, ok={total['ok'] / max(1, n):.4f}, wrong={total['wrong'] / max(1, n):.4f})")
    if a.out:
        Path(a.out).write_text(json.dumps({"set": a.set, "splits": sorted(want), "per_provider": per,
                                           "total": total, "rows": rows}, ensure_ascii=False, indent=1),
                               encoding="utf-8")


if __name__ == "__main__":
    main()
