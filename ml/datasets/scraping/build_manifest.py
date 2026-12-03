"""Build the image-hunter manifests, attribution and report numbers (owner: claude-h7w2, T-064).

Input:  data/_meta/scraping/downloads.jsonl (registry of every source script)
        ml/datasets/scraping/review.csv (visual review: only reviewed "keep" rows are used)
Output: ml/datasets/device_type/manifest_hunter.csv   (D1, columns of ml/DATA_CONTRACT.md)
        ml/datasets/scraping/d2_candidates.csv        (D2 candidates for annotation)
        ml/datasets/scraping/rejected.csv             (what was dropped and why)
        docs/datasets/attribution_hunter.md           (author, license, link for every used image)
        data/_meta/scraping/report_numbers.json       (numbers for docs/datasets/images_report.md)

Steps: exact duplicates (sha256) and near duplicates (pHash Hamming <= 6) are removed, also against
images of other agents' sources already in data/device_type/raw/ (Open Images and Commons); the larger
image of a duplicate group is kept. Split by group (one author or one shooting session = one group),
sha1(group) mod 100: < 70 train, < 85 val, else test (same rule as the data agent).

    ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/build_manifest.py
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import DATA, META, ROOT, Registry, now_kyiv, split_for_group  # noqa: E402
from review import load as load_review  # noqa: E402

HERE = Path(__file__).resolve().parent
MANIFEST = ROOT / "ml" / "datasets" / "device_type" / "manifest_hunter.csv"
D2_OUT = HERE / "d2_candidates.csv"
REJ_OUT = HERE / "rejected.csv"
ATTR = ROOT / "docs" / "datasets" / "attribution_hunter.md"
NUMBERS = META / "report_numbers.json"
FIELDS = ["file", "source_url", "license", "author", "collected_at", "class", "annotation_file", "split",
          "is_synthetic", "notes", "group"]
D1_ORDER = ["powerbank", "power_station", "laptop", "smartphone", "tablet", "router", "ups", "rechargeable_lamp",
            "battery_12v", "other"]
PHASH_MAX = 6
OWN_SOURCES = {"giz", "hf", "flickr", "yfcc", "mgl", "ccr", "cc"}  # source folders written by image-hunter


FACE_MAX = 0.85  # YuNet score; second privacy barrier after the visual review


def face_score_cache():
    """Face score per file (OpenCV YuNet via ml/datasets/_tools/faces.py of the data agent), cached by sha256."""
    from PIL import Image

    sys.path.insert(0, str(ROOT / "ml" / "datasets" / "_tools"))
    from faces import max_face_score  # noqa: E402

    p = META / "face_scores.json"
    cache = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    def score(file: str, sha: str) -> float:
        if sha not in cache:
            cache[sha] = round(max_face_score(Image.open(ROOT / file)), 3)
        return cache[sha]

    score.save = lambda: p.write_text(json.dumps(cache), encoding="utf-8")
    return score


def hamming(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def studio_auto(path: Path) -> tuple[int, str]:
    """1 if the image border is nearly uniform (product shot on plain background); also a light label."""
    import numpy as np
    from PIL import Image

    im = np.asarray(Image.open(path).convert("L").resize((128, 128)), dtype=np.float32)
    b = 12
    border = np.concatenate([im[:b].ravel(), im[-b:].ravel(), im[:, :b].ravel(), im[:, -b:].ravel()])
    studio = int(border.std() < 14 and (border.mean() > 200 or border.std() < 8))
    mean = float(im.mean())
    light = "dark" if mean < 60 else ("bright" if mean > 200 else "normal")
    return studio, light


def foreign_hashes() -> list[tuple[str, str]]:
    """pHash of images of other agents' sources in data/device_type/{raw,processed} (cached by path and mtime)."""
    import imagehash
    from PIL import Image

    cache_p = META / "foreign_phash.json"
    cache = json.loads(cache_p.read_text(encoding="utf-8")) if cache_p.exists() else {}
    out = []
    changed = False
    files = []
    for top in (DATA / "device_type" / "raw", DATA / "device_type" / "processed"):
        if top.exists():
            files += [(top, p) for p in top.rglob("*")]
    for top, p in files:
        if not p.is_file() or p.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
            continue
        if p.relative_to(top).parts[0] in OWN_SOURCES:
            continue
        key = p.relative_to(ROOT).as_posix()
        stamp = f"{p.stat().st_mtime:.0f}"
        hit = cache.get(key)
        if hit and hit[0] == stamp:
            out.append((key, hit[1]))
            continue
        try:
            h = str(imagehash.phash(Image.open(p).convert("RGB")))
        except OSError:
            continue
        cache[key] = [stamp, h]
        changed = True
        out.append((key, h))
    if changed:
        cache_p.write_text(json.dumps(cache), encoding="utf-8")
    return out


def main() -> int:
    reg = Registry()
    dls = [r for r in reg.rows.values() if r.get("ok")]
    review = load_review()

    rejected: list[dict] = []
    items = []
    unreviewed = Counter()
    for d in dls:
        rv = review.get(d["file"])
        if rv is None:
            unreviewed[d["source"]] += 1
            continue
        if rv["decision"] != "keep":
            rejected.append({"file": d["file"], "stage": "review", "reason": rv["reason"]})
            continue
        if not (ROOT / d["file"]).exists():
            rejected.append({"file": d["file"], "stage": "missing", "reason": "file not found"})
            continue
        items.append((d, rv))

    items.sort(key=lambda t: -(t[0]["width"] * t[0]["height"]))
    kept, seen_sha, kept_hashes = [], set(), []
    for d, rv in items:
        if d["sha256"] in seen_sha:
            rejected.append({"file": d["file"], "stage": "dedup", "reason": "exact duplicate"})
            continue
        dup = next((f for f, h in kept_hashes if hamming(h, d["phash"]) <= PHASH_MAX), None)
        if dup:
            rejected.append({"file": d["file"], "stage": "dedup", "reason": f"near duplicate of {dup}"})
            continue
        seen_sha.add(d["sha256"])
        kept_hashes.append((d["file"], d["phash"]))
        kept.append((d, rv))
    foreign = foreign_hashes()
    final = []
    face_scores = face_score_cache()
    for d, rv in kept:
        dup = next((f for f, h in foreign if f != d["file"] and hamming(h, d["phash"]) <= PHASH_MAX), None)
        if dup:
            rejected.append({"file": d["file"], "stage": "dedup", "reason": f"near duplicate of other source {dup}"})
            continue
        fs = face_scores(d["file"], d["sha256"])
        if fs >= FACE_MAX:
            rejected.append({"file": d["file"], "stage": "privacy", "reason": f"face detected {fs:.2f}"})
            continue
        final.append((d, rv))
    face_scores.save()

    d1_rows, d2_rows = [], []
    for d, rv in final:
        s_auto, light_auto = studio_auto(ROOT / d["file"])
        studio = 1 if (rv.get("studio") == "1" or s_auto) else 0
        light = "dark" if rv.get("light") == "dark" else light_auto
        notes = [
            f"src={d['source']}", f"img={d.get('image_url', '')}", f"license_url={d.get('license_url', '')}",
            f"sha256={d['sha256']}", f"phash={d['phash']}", f"w={d['width']}", f"h={d['height']}",
            f"studio={studio}", f"light={light}", f"blur={d.get('blur', '')}", "nc=0",
            f"query_class={d['query_class']}", f"reviewed={rv['reviewer']}",
        ]
        if d.get("extra"):
            notes.append(d["extra"])
        base = {
            "file": d["file"], "source_url": d.get("landing_url", ""), "license": d["license_code"],
            "author": d.get("author", ""), "collected_at": d["at"], "annotation_file": "", "is_synthetic": "0",
            "notes": ";".join(notes), "group": d["group"], "split": split_for_group(d["group"]),
        }
        if rv["class"]:
            d1_rows.append({**base, "class": rv["class"]})
        if rv["d2"]:
            d2_rows.append({**base, "class": rv["d2"]})

    for path, rows in ((MANIFEST, d1_rows), (D2_OUT, d2_rows)):
        path.parent.mkdir(parents=True, exist_ok=True)
        rows.sort(key=lambda r: (r["class"], r["file"]))
        with path.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    with REJ_OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["file", "stage", "reason"], lineterminator="\n")
        w.writeheader()
        w.writerows(sorted(rejected, key=lambda r: r["file"]))

    used = {r["file"]: r for r in d1_rows + d2_rows}
    by_file = {d["file"]: d for d in dls}
    lines = [
        "# Атрибуция: изображения, собранные image-hunter (T-064)",
        "",
        f"Сгенерировано `ml/datasets/scraping/build_manifest.py` {now_kyiv()}. Изображения используются для обучения "
        "моделей проекта. Изменения: вырезан фрагмент с устройством (если указан bbox), уменьшено до 1024 px по "
        "длинной стороне, пересохранено в JPEG без метаданных; при обучении - кадрирование и аугментации.",
        "",
        "| Файл | Название | Автор | Лицензия | Источник |",
        "|---|---|---|---|---|",
    ]
    for f, r in sorted(used.items()):
        d = by_file.get(f, {})
        title = (d.get("title") or "").replace("|", "/").replace("\n", " ")[:80]
        author = (r["author"] or "").replace("|", "/")
        lines.append(f"| {Path(f).name} | {title} | {author} | {r['license']} | {r['source_url']} |")
    ATTR.parent.mkdir(parents=True, exist_ok=True)
    ATTR.write_text("\n".join(lines) + "\n", encoding="utf-8")

    cls_counts = Counter(r["class"] for r in d1_rows)
    by_class_split = defaultdict(Counter)
    for r in d1_rows:
        by_class_split[r["class"]][r["split"]] += 1
    numbers = {
        "generated_at": now_kyiv(),
        "downloaded_ok_by_source": dict(Counter(d["source"] for d in dls)),
        "download_failed_by_source": dict(Counter(r["source"] for r in reg.rows.values() if not r.get("ok"))),
        "unreviewed_by_source": dict(unreviewed),
        "d1_by_class": {k: cls_counts[k] for k in D1_ORDER if cls_counts[k]},
        "d1_class_split": {k: dict(v) for k, v in by_class_split.items()},
        "d1_by_split": dict(Counter(r["split"] for r in d1_rows)),
        "d1_by_source": dict(Counter(r["notes"].split(";", 1)[0][4:] for r in d1_rows)),
        "d1_studio_by_class": {k: f"{sum(1 for r in d1_rows if r['class'] == k and 'studio=1' in r['notes'])}/{v}"
                               for k, v in cls_counts.items()},
        "d1_dark_by_class": {k: sum(1 for r in d1_rows if r["class"] == k and "light=dark" in r["notes"])
                             for k in cls_counts},
        "d2_by_kind": dict(Counter(r["class"] for r in d2_rows)),
        "by_license": dict(Counter(r["license"] for r in used.values())),
        "groups": len({r["group"] for r in used.values()}),
        "rejected_by_stage": dict(Counter(r["stage"] for r in rejected)),
        "rejected_by_reason": dict(Counter(r["reason"].split(" of ")[0] for r in rejected).most_common(12)),
    }
    NUMBERS.write_text(json.dumps(numbers, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(numbers, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
