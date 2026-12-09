"""Merge processed D1 sources into ml/datasets/device_type/manifest.csv.

Sources (each is a CSV with the manifest columns, produced by the source scripts):
    data/_meta/openimages/processed.csv   (oi_build.py process)
    data/_meta/commons/processed.csv      (wm_process.py)
    data/_meta/own_photos/processed.csv   (own_photos.py, when Denis adds photos)
    ml/datasets/device_type/manifest_*.csv (manifests of other workers, for example image-hunter)
Review decisions (in git, auditable): ml/datasets/device_type/review.csv
    columns: file,decision,new_class,reviewer,reason   decision = keep | reject | relabel

Steps: apply review -> drop missing files -> exact (sha256) and near (pHash <= 6) duplicates,
keeping the higher-priority source (own > commons > openimages) -> split 70/15/15 by group
(sha1(group) mod 100; own photos: test first) -> write manifest and print a report.

Usage: ml/.venv/Scripts/python.exe -I ml/datasets/device_type/scripts/build_manifest.py
"""
import csv
import hashlib
import sys
from collections import Counter, defaultdict
from pathlib import Path

import imagehash
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[4]
DS = ROOT / "ml" / "datasets" / "device_type"
SOURCES = [  # priority order: earlier wins on duplicates
    ROOT / "data" / "_meta" / "own_photos" / "processed.csv",
    ROOT / "data" / "_meta" / "commons" / "processed.csv",
    ROOT / "data" / "_meta" / "openimages" / "processed.csv",
    ROOT / "data" / "_meta" / "openimages" / "il_processed.csv",
]
COLS = ["file", "source_url", "license", "author", "collected_at", "class", "annotation_file",
        "split", "is_synthetic", "notes", "group"]
CLASSES = ["powerbank", "power_station", "laptop", "smartphone", "tablet", "router", "ups",
           "rechargeable_lamp", "battery_12v", "other"]
PHASH_MAX = 6


def split_for(group: str) -> str:
    if group.startswith("own:"):
        v = int(hashlib.sha1(group.encode("utf-8")).hexdigest(), 16) % 100
        return "test" if v < 50 else ("val" if v < 70 else "train")
    v = int(hashlib.sha1(group.encode("utf-8")).hexdigest(), 16) % 100
    return "train" if v < 70 else ("val" if v < 85 else "test")


def rebalance_rare(rows, max_total: int = 100, share: float = 0.15) -> None:
    """For rare classes the hash split can leave test or val almost empty (few authors). Move whole groups
    (all their rows, every class) from train to test, then to val, in sha1 order, until the class has about
    `share` of its real images in each. Groups are never split, so there is no leakage between splits."""
    import math

    by_class = defaultdict(list)
    for r in rows:
        by_class[r["class"]].append(r)
    group_rows = defaultdict(list)
    for r in rows:
        group_rows[r["group"]].append(r)
    rare = {c for c, lst in by_class.items() if len(lst) < max_total}

    def keeps_train(g) -> bool:
        # moving group g must leave every rare class with at least half of its real images in train
        for k in {x["class"] for x in group_rows[g]} & rare:
            real_k = [r for r in by_class[k] if r["is_synthetic"] != "1"]
            moved_k = sum(1 for x in group_rows[g] if x["class"] == k and x["is_synthetic"] != "1")
            if sum(1 for r in real_k if r["split"] == "train") - moved_k < len(real_k) / 2:
                return False
        return True

    for c in sorted(rare, key=lambda k: len(by_class[k])):
        real = [r for r in by_class[c] if r["is_synthetic"] != "1"]
        if not real:
            continue
        need = max(1, math.ceil(share * len(real)))
        groups = sorted({r["group"] for r in real}, key=lambda g: hashlib.sha1(("rare:" + g).encode()).hexdigest())
        for target in ("test", "val"):
            have = sum(1 for r in real if r["split"] == target)
            for g in groups:
                if have >= need:
                    break
                if all(x["split"] == "train" for x in group_rows[g]) and keeps_train(g):
                    moved = sum(1 for x in group_rows[g] if x["class"] == c and x["is_synthetic"] != "1")
                    for x in group_rows[g]:
                        x["split"] = target
                    have += moved


def note_get(notes: str, key: str):
    for kv in notes.split(";"):
        if kv.startswith(key + "="):
            return kv[len(key) + 1:]
    return None


def main() -> int:
    review = {}
    rp = DS / "review.csv"
    if rp.exists():
        with rp.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                review[r["file"]] = r
    rows, drops = [], Counter()
    # manifests of other workers (for example image-hunter: manifest_<source>.csv), same columns
    extra = sorted(DS.glob("manifest_*.csv"))
    for src in SOURCES[:2] + extra + SOURCES[2:]:
        if not src.exists():
            continue
        with src.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                rv = review.get(r["file"])
                if "needs_review=1" in r.get("notes", "") and not rv:
                    drops["needs_review_unreviewed"] += 1
                    continue
                if rv:
                    if rv["decision"] == "reject":
                        drops["review_reject"] += 1
                        continue
                    if rv["decision"] == "relabel":
                        r["class"] = rv["new_class"]
                    r["notes"] = (r["notes"] + f";reviewed={rv['reviewer']}").strip(";")
                if r["class"] not in CLASSES:
                    drops["unknown_class"] += 1
                    continue
                if not (ROOT / r["file"]).exists():
                    drops["missing_file"] += 1
                    continue
                rows.append(r)

    # rows already in the manifest go first, so a newly added near-duplicate never pushes an existing row out
    # (own photos still win: they are the best test material); the sort is stable inside each tier
    incumbent = {}
    if (DS / "manifest.csv").exists():
        with (DS / "manifest.csv").open(encoding="utf-8") as f:
            incumbent = {r["file"]: r["split"] for r in csv.DictReader(f)}
    rows.sort(key=lambda r: 0 if r["group"].startswith("own:") else (1 if r["file"] in incumbent else 2))

    # exact duplicates
    seen, uniq = set(), []
    for r in rows:
        d = hashlib.sha256((ROOT / r["file"]).read_bytes()).hexdigest()
        if d in seen:
            drops["dup_exact"] += 1
            continue
        seen.add(d)
        uniq.append(r)
    rows = uniq

    # near duplicates by pHash
    hashes = []
    for r in rows:
        ph = note_get(r["notes"], "phash")
        if not ph:
            ph = str(imagehash.phash(Image.open(ROOT / r["file"]).convert("RGB")))
            r["notes"] = (r["notes"] + f";phash={ph}").strip(";")
        hashes.append(int(ph, 16))
    arr = np.array(hashes, dtype=np.uint64)
    bits = np.unpackbits(arr.view(np.uint8).reshape(-1, 8), axis=1)
    keep = np.ones(len(rows), dtype=bool)
    for i in range(len(rows)):
        if not keep[i]:
            continue
        dist = np.count_nonzero(bits[i + 1:] != bits[i], axis=1)
        dup = np.nonzero(dist <= PHASH_MAX)[0] + i + 1
        for j in dup:
            if keep[j]:
                keep[j] = False
                drops["dup_phash"] += 1
    rows = [r for r, k in zip(rows, keep) if k]

    for r in rows:
        r["split"] = split_for(r["group"])
        if r["is_synthetic"] == "1" and r["split"] == "test":
            r["split"] = "train"
    # own photos: test first. Shoots in sha1 order, the first half (at least one shoot) goes to test, the rest
    # follows split_for. They are kept out of rebalance_rare, so adding a shoot never moves other rows.
    own_groups = sorted({r["group"] for r in rows if r["group"].startswith("own:")},
                        key=lambda g: hashlib.sha1(g.encode("utf-8")).hexdigest())
    own_test = set(own_groups[:(len(own_groups) + 1) // 2])
    for r in rows:
        if r["group"] in own_test:
            r["split"] = "test"
    rebalance_rare([r for r in rows if not r["group"].startswith("own:")])
    moved = [r["file"] for r in rows if r["file"] in incumbent and incumbent[r["file"]] != r["split"]]
    lost = set(incumbent) - {r["file"] for r in rows}
    print(f"existing rows: {len(incumbent)}, split changed: {len(moved)}, dropped: {len(lost)}")
    for f_ in moved[:20]:
        print("  split changed:", f_, incumbent[f_])
    for f_ in sorted(lost)[:20]:
        print("  dropped:", f_)

    rows.sort(key=lambda r: (CLASSES.index(r["class"]), r["file"]))
    out = DS / "manifest.csv"
    with out.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in COLS})

    table = defaultdict(Counter)
    for r in rows:
        table[r["class"]][r["split"]] += 1
    print(f"{'class':18s} {'train':>6s} {'val':>6s} {'test':>6s} {'total':>6s}")
    totals = {}
    for c in CLASSES:
        t = table[c]
        totals[c] = sum(t.values())
        print(f"{c:18s} {t['train']:6d} {t['val']:6d} {t['test']:6d} {totals[c]:6d}")
    nz = [v for v in totals.values() if v]
    if nz and max(nz) > 3 * min(nz):
        print(f"WARNING: class imbalance > 3x (max {max(nz)}, min {min(nz)})")
    print("licenses:", dict(Counter(r["license"] for r in rows)))
    print("dropped:", dict(drops))
    print(f"wrote {out} ({len(rows)} rows)")
    write_stats(rows, drops)
    return 0


def write_stats(rows, drops) -> None:
    """ml/datasets/device_type/STATS.md: numbers for the dataset card, regenerated every build."""
    from datetime import datetime, timedelta, timezone

    def source_of(r):
        # data/device_type/<raw|processed>/<source>/<class>/<file>
        parts = r["file"].split("/")
        return parts[3] if len(parts) > 4 else (note_get(r["notes"], "source") or "other")

    now = datetime.now(timezone(timedelta(hours=2))).strftime("%Y-%m-%d %H:%M")
    by_cs = defaultdict(Counter)
    by_src = defaultdict(Counter)
    groups = defaultdict(set)
    for r in rows:
        by_cs[r["class"]][r["split"]] += 1
        by_src[r["class"]][source_of(r)] += 1
        groups[r["split"]].add(r["group"])
    srcs = sorted({s for c in by_src.values() for s in c})
    L = ["# D1 device_type: статистика", "",
         f"Генерируется `scripts/build_manifest.py`. Обновлено: {now} (Киев). Всего: {len(rows)}.", "",
         "| Класс | train | val | test | всего | " + " | ".join(srcs) + " |",
         "|---|---|---|---|---|" + "---|" * len(srcs)]
    for c in CLASSES:
        t = by_cs[c]
        L.append(f"| {c} | {t['train']} | {t['val']} | {t['test']} | {sum(t.values())} | "
                 + " | ".join(str(by_src[c][s]) for s in srcs) + " |")
    L += ["", "Групп (авторов или съёмок) по сплитам: "
          + ", ".join(f"{k} {len(v)}" for k, v in sorted(groups.items())), "",
          "Лицензии: " + ", ".join(f"{k} {v}" for k, v in sorted(Counter(r['license'] for r in rows).items())), "",
          "Отброшено при сборке: " + (", ".join(f"{k} {v}" for k, v in sorted(drops.items())) or "ничего"), ""]
    (DS / "STATS.md").write_text("\n".join(L), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    sys.exit(main())
