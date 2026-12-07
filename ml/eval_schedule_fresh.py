"""T-096 / T-114: score Model 3 once on an untouched holdout set (D3-fresh or D3-fresh2).

Points eval_schedule_parser / eval_schedule_seg at the chosen holdout (images, manifest, annotations) and runs
exactly the mode the server uses, chosen on D3 train+val (runs/_export/seg_mode_choice.meta.json). No code of those
scripts is changed; no choice is made on this set. One run per set - the number it gives is the honest one.

Usage (from ml/):
    .venv/Scripts/python.exe -X utf8 eval_schedule_fresh.py --out ../data/_review/t096/fresh_eval.json
    .venv/Scripts/python.exe -X utf8 eval_schedule_fresh.py --set fresh2 --check    # validate the set, run no model
    .venv/Scripts/python.exe -X utf8 eval_schedule_fresh.py --set fresh2 --out ../data/_review/t114/fresh2_eval.json
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ML = Path(__file__).resolve().parent
ROOT = ML.parent
sys.path.insert(0, str(ML))

import eval_schedule_parser as E  # noqa: E402

DATASETS = ROOT / "ml" / "datasets" / "schedule_images"
SETS = {
    "fresh": {
        "raw": ROOT / "data" / "schedule_images" / "fresh",
        "manifest": DATASETS / "manifest_fresh.csv",
        "annotations": DATASETS / "annotations_fresh",
    },
    "fresh2": {
        "raw": ROOT / "data" / "schedule_images" / "fresh2",
        "manifest": DATASETS / "manifest_fresh2.csv",
        "annotations": DATASETS / "annotations_fresh2",
    },
}


def apply_set(name: str) -> dict:
    paths = SETS[name]
    E.RAW = paths["raw"]
    E.MANIFEST = paths["manifest"]
    E.ANNOTATIONS = paths["annotations"]
    return paths


def check_set(name: str) -> int:
    """Validate manifest and annotations without running the parser (T-114 pre-run check)."""
    paths = apply_set(name)
    problems: list[str] = []
    counts: dict[str, int] = {}
    labels: dict[str, int] = {}
    with open(paths["manifest"], encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for row in rows:
        rel = row["file"]
        provider = row.get("class", "")
        counts[provider] = counts.get(provider, 0) + 1
        if row.get("split") != "test":
            problems.append(f"{rel}: split is {row.get('split')!r}, expected test")
        image = ROOT / rel
        if not image.is_file():
            problems.append(f"{rel}: image file missing")
            continue
        ann_rel = (row.get("annotation_file") or "").strip()
        ann_path = (ROOT / ann_rel) if ann_rel else paths["annotations"] / (image.stem + ".json")
        if not ann_path.is_file():
            problems.append(f"{rel}: annotation missing ({ann_path})")
            continue
        try:
            ann = json.loads(ann_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            problems.append(f"{rel}: annotation is not valid JSON ({exc})")
            continue
        cells = E.normalize_gt_cells(ann)
        if cells is None:
            problems.append(f"{rel}: cells do not normalise to 48 slots for every queue")
            continue
        if len(cells) != 12:
            problems.append(f"{rel}: {len(cells)} queues in GT, expected 12")
        source = str(ann.get("label_source") or "unknown").split(":")[0]
        labels[source] = labels.get(source, 0) + 1
    print(f"set {name}: manifest {paths['manifest'].name}, images dir {paths['raw'].name}")
    print(f"rows {len(rows)}, by provider {counts}")
    print(f"label sources {labels}")
    print(f"checked {len(rows)} rows, problems {len(problems)}")
    for p in problems[:20]:
        print("  -", p)
    return 0 if not problems else 1


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=sorted(SETS), default="fresh")
    ap.add_argument("--out", default="")
    ap.add_argument("--check", action="store_true", help="validate the set and exit without running the model")
    a = ap.parse_args()
    if a.check:
        raise SystemExit(check_set(a.set))
    apply_set(a.set)
    meta = json.loads((ML / "runs" / "_export" / "seg_mode_choice.meta.json").read_text(encoding="utf-8"))
    mode = meta["chosen_mode"]
    print(f"set {a.set}; mode chosen on D3 train+val: {mode} (code_head {meta.get('code_head')})", flush=True)
    sys.argv = ["eval_schedule_seg.py", "--seg", "models/table_seg.onnx", "--mode", mode, "--splits", "test"]
    if a.out:
        sys.argv += ["--out", a.out]
    import eval_schedule_seg as S  # noqa: E402  (imported late: only the real run needs onnxruntime)

    S.main()


if __name__ == "__main__":
    main()
