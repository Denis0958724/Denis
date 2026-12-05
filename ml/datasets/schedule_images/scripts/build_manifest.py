"""Write ml/datasets/schedule_images/manifest.csv from the sidecars in data/schedule_images/raw/*/.

Columns (ml/DATA_CONTRACT.md): file,source_url,license,author,collected_at,class,annotation_file,split,
is_synthetic,notes,group
- license "public-notice" (official public notices of the utilities; the DTEK images of the MIT repo too, with
  "via=uapowerguardkit/outage-data-ua (MIT)" in notes);
- class = provider id; group = provider + "_" + schedule date (all versions of one day stay in one split);
- split from sha1(group) mod 100: < 70 train, < 85 val, else test;
- notes: key=value pairs separated by ";" (region=..., schedule_date=..., label=paired|none, ...).
Also prints a summary per provider.

Usage: ml/.venv/Scripts/python.exe -I ml/datasets/schedule_images/scripts/build_manifest.py
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _d3common import ANN, PROVIDERS, RAW  # noqa: E402
from _polite import ROOT  # noqa: E402

# T-096: D3_MANIFEST writes another manifest (e.g. manifest_fresh.csv for the fresh holdout read via D3_RAW/D3_ANN);
# D3_FORCE_SPLIT=test puts every row in one split (the holdout is never trained or tuned on).
_DEFAULT_OUT = ROOT / "ml" / "datasets" / "schedule_images" / "manifest.csv"
OUT = (ROOT / os.environ["D3_MANIFEST"]) if os.environ.get("D3_MANIFEST") else _DEFAULT_OUT
FORCE_SPLIT = os.environ.get("D3_FORCE_SPLIT", "")
COLS = ["file", "source_url", "license", "author", "collected_at", "class", "annotation_file", "split",
        "is_synthetic", "notes", "group"]


def split_for(group: str) -> str:
    v = int(hashlib.sha1(group.encode("utf-8")).hexdigest(), 16) % 100
    return "train" if v < 70 else ("val" if v < 85 else "test")


def label_kind(ann: Path) -> str:
    if not ann.exists():
        return "none"
    src = json.loads(ann.read_text(encoding="utf-8")).get("label_source", "paired")
    return src.split(":", 1)[0]


def clean(v) -> str:
    return str(v).replace(";", ",").replace("\n", " ").strip()


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    rows = []
    excl_path = ROOT / "ml" / "datasets" / "schedule_images" / "exclude.csv"
    excluded = {}
    if excl_path.exists():
        with excl_path.open(encoding="utf-8") as fh:
            excluded = {r["file"]: r["reason"] for r in csv.DictReader(fh)}
    for side in sorted(RAW.glob("*/*.json")):
        m = json.loads(side.read_text(encoding="utf-8"))
        img = side.with_name(m["file_name"])
        if not img.exists():
            continue
        if img.relative_to(ROOT).as_posix() in excluded:
            continue
        provider = m["provider"]
        region, author = PROVIDERS[provider]
        ann = ANN / (img.stem + ".json")
        group = f"{provider}_{m['schedule_date']}"
        notes = [f"region={region}", f"schedule_date={m['schedule_date']}", f"size={m['width']}x{m['height']}",
                 f"sha256={m['sha256'][:16]}", f"label={label_kind(ann)}"]
        for key in ("date_basis", "variant", "version_pick", "repo_image"):
            if m.get(key):
                notes.append(f"{key}={clean(m[key])}")
        if m.get("published_at"):
            notes.append(f"published_at={clean(m['published_at'])}")
        if m.get("page_url"):
            notes.append(f"page_url={clean(m['page_url'])}")
        if provider.startswith("dtek-"):
            notes.append("via=uapowerguardkit/outage-data-ua (MIT)")
            notes.append("rendered_by=repo template, not official DTEK artwork")
            notes.append("third_party_render=1")
            if m.get("height") == 395:
                notes.append("content=no-data box ('Помилка: відсутні дані на обрану дату')")
        if provider == "chernihivoblenergo":
            notes.append("via=Telegram public preview t.me/s (reduced size)")
        rows.append({
            "file": img.relative_to(ROOT).as_posix(),
            "source_url": m["source_url"],
            "license": "public-notice",
            "author": author,
            "collected_at": m["fetched_at"],
            "class": provider,
            "annotation_file": ann.relative_to(ROOT).as_posix() if ann.exists() else "",
            # third-party renders never go to test: test = official images of the utilities only
            "split": FORCE_SPLIT or ("train" if provider.startswith("dtek-") else split_for(group)),
            "is_synthetic": 0,
            "notes": ";".join(notes),
            "group": group,
        })
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)
    by = defaultdict(Counter)
    for r in rows:
        by[r["class"]]["images"] += 1
        by[r["class"]]["labeled"] += bool(r["annotation_file"])
        by[r["class"]][r["split"]] += 1
    dates = defaultdict(list)
    for r in rows:
        dates[r["class"]].append(r["group"].rsplit("_", 1)[1])
    print(f"manifest: {OUT.relative_to(ROOT).as_posix()} rows={len(rows)}")
    for c in sorted(by):
        print(f"  {c:22s} images={by[c]['images']:3d} labeled={by[c]['labeled']:3d} "
              f"train/val/test={by[c]['train']}/{by[c]['val']}/{by[c]['test']} "
              f"dates {min(dates[c])}..{max(dates[c])} ({len(set(dates[c]))} days)")
    tot = Counter(r["split"] for r in rows)
    print(f"  total images={len(rows)} labeled={sum(1 for r in rows if r['annotation_file'])} splits={dict(tot)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
