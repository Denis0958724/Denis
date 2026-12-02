"""Real seven-segment LCD photos for the digit reader test (owner: claude-h7w2, T-064, by request of r5t9).

Dataset: https://huggingface.co/datasets/chakibmed/bp-monitor-seven-segment (MIT). Config `readings`:
55 photos of one home blood-pressure monitor display (53 display crops about 160 px, 2 full photos),
labelled with systolic, diastolic and pulse. Not our device class: used only as an honest real-photo
test of seven-segment digit reading (models trained on synthetic digits). All rows go to split=test.

Output:
    data/charge_display/raw/hf_bp_monitor/<reading_id>.jpg          (original file, unchanged)
    ml/datasets/charge_display/annotations/hf_bp_monitor/<id>.json  (D2b JSON of ml/DATA_CONTRACT.md + lines)
    ml/datasets/charge_display/manifest_hunter.csv                  (D2b manifest rows of image-hunter)

`text` (the contract field) holds the first line (systolic); all three numbers are in `lines`, top to
bottom. display_bbox is the whole frame for the display crops, except three frames where the display
is only part of the photo: their boxes were drawn by hand (MANUAL_BOX).

    ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/hf_bp_monitor.py
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import DATA, ROOT, Fetcher, log, now_kyiv  # noqa: E402

REPO = "chakibmed/bp-monitor-seven-segment"
BASE = f"https://huggingface.co/datasets/{REPO}/resolve/main/"
LANDING = f"https://huggingface.co/datasets/{REPO}"
OUT_IMG = DATA / "charge_display" / "raw" / "hf_bp_monitor"
OUT_ANN = ROOT / "ml" / "datasets" / "charge_display" / "annotations" / "hf_bp_monitor"
MANIFEST = ROOT / "ml" / "datasets" / "charge_display" / "manifest_hunter.csv"
# Display boxes drawn by hand (claude-h7w2, 2026-12-03) where the frame is not just the display.
MANUAL_BOX = {"reading_044": [29, 23, 75, 74], "reading_054": [412, 520, 488, 598], "reading_055": [437, 555, 493, 600]}
FIELDS = ["file", "source_url", "license", "author", "collected_at", "class", "annotation_file", "split",
          "is_synthetic", "notes", "group"]


def main() -> int:
    from PIL import Image

    f = Fetcher(delay=1.5, timeout=60)
    rows_out = []
    for split in ("dev", "test"):
        r = f.get_bytes(BASE + f"readings/{split}/metadata.csv")
        if r.status != 200:
            log(f"metadata {split}: http {r.status}")
            return 1
        meta = list(csv.DictReader(io.StringIO(r.body.decode("utf-8-sig"))))
        log(f"{split}: {len(meta)} rows, columns {list(meta[0].keys())}")
        for m in meta:
            fname = m.get("file_name") or m.get("image") or ""
            rid = m.get("reading_id") or Path(fname).stem
            out = OUT_IMG / Path(fname).name
            if not out.exists():
                resp = f.get_bytes(BASE + f"readings/{split}/{Path(fname).name}")
                if resp.status != 200:
                    log(f"http {resp.status} {fname}")
                    continue
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(resp.body)
            im = Image.open(out)
            w, h = im.size
            kind = m.get("image_kind", "")
            ann = {
                "display_bbox": MANUAL_BOX.get(rid, [0, 0, w, h]),
                "text": str(m["systolic"]),
                "lines": [str(m["systolic"]), str(m["diastolic"]), str(m["pulse"])],
                "has_percent_sign": False,
                "display_type": "seven_segment",
                "device_class": "other",
                "source_split": split,
            }
            OUT_ANN.mkdir(parents=True, exist_ok=True)
            ann_p = OUT_ANN / f"{rid}.json"
            ann_p.write_text(json.dumps(ann, ensure_ascii=False, indent=1), encoding="utf-8")
            sha = hashlib.sha256(out.read_bytes()).hexdigest()
            notes = (f"bp monitor, not our device class;source_split={split};image_kind={kind};w={w};h={h};"
                     f"sha256={sha};lines=systolic/diastolic/pulse"
                     + (";display_bbox=manual claude-h7w2" if rid in MANUAL_BOX else ""))
            rows_out.append({
                "file": out.relative_to(ROOT).as_posix(), "source_url": LANDING, "license": "MIT",
                "author": "chakibmed (BP Log project)", "collected_at": now_kyiv(), "class": "display_percent",
                "annotation_file": ann_p.relative_to(ROOT).as_posix(), "split": "test", "is_synthetic": "0",
                "notes": notes, "group": "hf-bp-monitor",
            })
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    keep = []
    if MANIFEST.exists():
        with MANIFEST.open(encoding="utf-8", newline="") as fh:
            keep = [r for r in csv.DictReader(fh) if r["group"] != "hf-bp-monitor"]
    with MANIFEST.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(sorted(keep + rows_out, key=lambda r: r["file"]))
    log(f"done: {len(rows_out)} readings; requests {f.requests}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
