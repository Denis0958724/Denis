"""Record visual review decisions made on contact sheets into a dataset review.csv.

Example (from project root):
    review_add.py --sheets data/_review/device_type/oi_laptop --sheet 0 \
        --reject 4,28 --relabel 29:tablet,43:tablet --keep-rest \
        --reviewer claude-d7n4 --reason-reject "ambiguous or not a user scenario" \
        --review-csv ml/datasets/device_type/review.csv

Rows already present for a file are replaced (last decision wins). Columns:
file,decision,new_class,reviewer,reason
"""
import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
COLS = ["file", "decision", "new_class", "reviewer", "reason"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheets", required=True)
    ap.add_argument("--sheet", type=int, required=True)
    ap.add_argument("--reject", default="")
    ap.add_argument("--relabel", default="", help="cell:class,cell:class")
    ap.add_argument("--keep-rest", action="store_true")
    ap.add_argument("--reviewer", required=True)
    ap.add_argument("--reason-reject", default="")
    ap.add_argument("--reason-relabel", default="")
    ap.add_argument("--review-csv", required=True)
    a = ap.parse_args()

    with (ROOT / a.sheets / "index.csv").open(encoding="utf-8") as f:
        cells = {int(r["cell"]): r["file"] for r in csv.DictReader(f) if int(r["sheet"]) == a.sheet}
    rej = {int(x) for x in a.reject.split(",") if x.strip()}
    rel = {}
    for x in a.relabel.split(","):
        if x.strip():
            c, k = x.split(":")
            rel[int(c)] = k.strip()
    new = {}
    for c, f in cells.items():
        if c in rej:
            new[f] = {"file": f, "decision": "reject", "new_class": "", "reviewer": a.reviewer, "reason": a.reason_reject}
        elif c in rel:
            new[f] = {"file": f, "decision": "relabel", "new_class": rel[c], "reviewer": a.reviewer,
                      "reason": a.reason_relabel}
        elif a.keep_rest:
            new[f] = {"file": f, "decision": "keep", "new_class": "", "reviewer": a.reviewer, "reason": ""}
    unknown = (rej | set(rel)) - set(cells)
    if unknown:
        print(f"unknown cells on sheet {a.sheet}: {sorted(unknown)}")
        return 1
    path = ROOT / a.review_csv
    old = []
    if path.exists():
        with path.open(encoding="utf-8") as f:
            old = [r for r in csv.DictReader(f) if r["file"] not in new]
    rows = sorted(old + list(new.values()), key=lambda r: r["file"])
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"sheet {a.sheet}: reject {len(rej)}, relabel {len(rel)}, keep {len(new) - len(rej) - len(rel)}; "
          f"review.csv rows {len(rows)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
