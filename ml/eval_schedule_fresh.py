"""T-096: score Model 3 once on the D3-fresh holdout (images no tuning step has seen).

Points eval_schedule_parser / eval_schedule_seg at data/schedule_images/fresh and
ml/datasets/schedule_images/manifest_fresh.csv (every row split=test) and runs exactly the mode the server uses,
chosen on D3 train+val (runs/_export/seg_mode_choice.meta.json). No code of those scripts is changed; no choice is
made on this set.

Usage (from ml/):
    .venv/Scripts/python.exe -X utf8 eval_schedule_fresh.py --out ../data/_review/t096/fresh_eval.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ML = Path(__file__).resolve().parent
ROOT = ML.parent
sys.path.insert(0, str(ML))

import eval_schedule_parser as E  # noqa: E402

E.RAW = ROOT / "data" / "schedule_images" / "fresh"
E.MANIFEST = ROOT / "ml" / "datasets" / "schedule_images" / "manifest_fresh.csv"
E.ANNOTATIONS = ROOT / "ml" / "datasets" / "schedule_images" / "annotations_fresh"

import eval_schedule_seg as S  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    meta = json.loads((ML / "runs" / "_export" / "seg_mode_choice.meta.json").read_text(encoding="utf-8"))
    mode = meta["chosen_mode"]
    print(f"mode chosen on D3 train+val: {mode} (code_head {meta.get('code_head')})", flush=True)
    sys.argv = ["eval_schedule_seg.py", "--seg", "models/table_seg.onnx", "--mode", mode, "--splits", "test"]
    if a.out:
        sys.argv += ["--out", a.out]
    S.main()


if __name__ == "__main__":
    main()
