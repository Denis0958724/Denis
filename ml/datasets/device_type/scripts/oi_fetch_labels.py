"""Stream Open Images V7 human-verified image-level labels and keep only the labels we need.

One HTTP request per file (streamed, nothing large is stored). Output:
data/_meta/openimages/hil_filtered.csv with columns ImageID,Subset,LabelName,Confidence.

Usage (from project root):
    ml/.venv/Scripts/python.exe -I ml/datasets/device_type/scripts/oi_fetch_labels.py
"""
import csv
import io
import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
CLASS_MAP = ROOT / "ml" / "datasets" / "device_type" / "oi_class_map.json"
OUT_DIR = ROOT / "data" / "_meta" / "openimages"
UA = "SvitloPlanerData/0.1 (student hackathon project; dataset research)"
BASE = "https://storage.googleapis.com/openimages/v7/"
FILES = {
    "validation": "oidv7-val-annotations-human-imagelabels.csv",
    "test": "oidv7-test-annotations-human-imagelabels.csv",
    "train": "oidv7-train-annotations-human-imagelabels.csv",
}


def wanted_labels() -> set[str]:
    cfg = json.loads(CLASS_MAP.read_text(encoding="utf-8"))
    labels: set[str] = set()
    for c in cfg["classes"].values():
        labels.update(c["labels"].keys())
    labels.update(cfg["exclude_people"].keys())
    return labels


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    labels = wanted_labels()
    out_path = OUT_DIR / "hil_filtered.csv"
    tmp_path = out_path.with_suffix(".csv.part")
    kept = 0
    with tmp_path.open("w", encoding="utf-8", newline="") as fout:
        w = csv.writer(fout)
        w.writerow(["ImageID", "Subset", "LabelName", "Confidence"])
        for subset, name in FILES.items():
            req = urllib.request.Request(BASE + name, headers={"User-Agent": UA})
            t0 = time.time()
            n = 0
            with urllib.request.urlopen(req, timeout=120) as resp:
                text = io.TextIOWrapper(resp, encoding="utf-8", newline="")
                r = csv.reader(text)
                header = next(r)
                i_id, i_label, i_conf = header.index("ImageID"), header.index("LabelName"), header.index("Confidence")
                for row in r:
                    n += 1
                    if row[i_label] in labels and row[i_conf] == "1":
                        w.writerow([row[i_id], subset, row[i_label], row[i_conf]])
                        kept += 1
                    if n % 5_000_000 == 0:
                        print(f"{subset}: {n} rows, kept total {kept}, {time.time() - t0:.0f}s", flush=True)
            print(f"{subset}: done, {n} rows, kept total {kept}", flush=True)
            time.sleep(3)
    tmp_path.replace(out_path)
    print(f"wrote {out_path} ({kept} rows)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
