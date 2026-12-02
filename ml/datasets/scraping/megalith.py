"""Megalith-10m (Hugging Face) -> public-domain Flickr photos of our classes (owner: claude-h7w2, T-064).

Megalith-10m (https://huggingface.co/datasets/madebyollin/megalith-10m, list under MIT) is ~10M links to
Flickr photos collected in 2024 through the Flickr API with license info "Public Domain Dedication (CC0)",
"Public Domain Mark", "No known copyright restrictions" or "United States Government Work". Unlike YFCC
(photos up to 2014) it contains modern devices. The list has no per-photo license field: every image is
recorded with license code `PD` and the note `megalith: CC0, PDM, NKCR or US Gov` (all public-domain
statements; the exact one per photo is not in the list).

Captions used for search: https://huggingface.co/datasets/aipicasso/megalith-10m-florence2
(metadata.csv, ~5 GB, Florence-2 detailed captions keyed by the Flickr page URL). Image URLs come from the
Megalith parquet files (url_highres, 1024 px). Images are downloaded from Flickr's static host.

    ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/megalith.py filter     # one streaming request, 5 GB
    ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/megalith.py resolve    # 10 parquet files, 0.75 GB
    ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/megalith.py download --classes power_station --limit-per-class 300
    ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/megalith.py stats
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import time
import urllib.request
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import CACHE, DATA, META, ROOT, UA, Blocked, Fetcher, Registry, log, require_robots, save_image  # noqa: E402
from cc_recap import PEOPLE, classify  # noqa: E402

CAPTIONS_URL = "https://huggingface.co/datasets/aipicasso/megalith-10m-florence2/resolve/main/metadata.csv"
LIST_REPO = "madebyollin/megalith-10m"
LIST_URL = f"https://huggingface.co/datasets/{LIST_REPO}/resolve/main/data/megalith-{{:05d}}-of-00010.parquet"
LIST_DIR = CACHE / "megalith_list"
MATCHES = META / "megalith_matches.jsonl"
D2_KINDS = ("led_indicator", "display_percent")
LICENSE_NOTE = "megalith: CC0, PDM, NKCR or US Gov"
_SRC = re.compile(r"flickr\.com/photos/([^/]+)/(\d+)")


def filter_captions(limit_rows: int | None = None) -> None:
    require_robots(CAPTIONS_URL)
    req = urllib.request.Request(CAPTIONS_URL, headers={"User-Agent": UA})
    t0 = time.time()
    n = kept = 0
    by_cls = Counter()
    tmp = MATCHES.with_suffix(".tmp")
    MATCHES.parent.mkdir(parents=True, exist_ok=True)
    csv.field_size_limit(10_000_000)
    with urllib.request.urlopen(req, timeout=120) as resp, tmp.open("w", encoding="utf-8") as out:
        reader = csv.reader(io.TextIOWrapper(resp, encoding="utf-8", errors="replace", newline=""))
        header = next(reader)
        col = {h: i for i, h in enumerate(header)}
        log(f"columns: {header}")
        for row in reader:
            n += 1
            if limit_rows and n > limit_rows:
                break
            if n % 1000000 == 0:
                log(f"{n:,} rows, {kept:,} matches {dict(by_cls)}, {time.time() - t0:.0f} s")
            if len(row) < len(header):
                continue
            cap = (row[col["caption"]] or "").strip()
            classes = classify(cap)
            if not classes:
                continue
            src = row[col["url_source"]]
            m = _SRC.search(src)
            if not m:
                continue
            kept += 1
            for c in classes:
                by_cls[c] += 1
            out.write(json.dumps({"url_source": src, "owner": m.group(1), "photoid": m.group(2), "caption": cap[:700],
                                  "classes": classes, "people_in_caption": bool(PEOPLE.search(cap))},
                                 ensure_ascii=False) + "\n")
    tmp.replace(MATCHES)
    log(f"filter done: {n:,} rows, {kept:,} matches {dict(by_cls)}, {time.time() - t0:.0f} s")


def load_matches() -> list[dict]:
    with MATCHES.open(encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def resolve() -> None:
    """Add url / url_highres of each match from the Megalith list (downloaded once, cached)."""
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    f = Fetcher(delay=1.5, timeout=300)
    LIST_DIR.mkdir(parents=True, exist_ok=True)
    for i in range(1, 11):
        p = LIST_DIR / f"megalith-{i:05d}-of-00010.parquet"
        if p.exists():
            continue
        r = f.get_bytes(LIST_URL.format(i))
        if r.status != 200:
            log(f"list file {i}: http {r.status}")
            return
        p.write_bytes(r.body)
        log(f"list file {i}: {len(r.body) / 1e6:.0f} MB")
    matches = load_matches()
    want = {m["url_source"] for m in matches}
    found: dict[str, dict] = {}
    for p in sorted(LIST_DIR.glob("*.parquet")):
        t = pq.read_table(p)
        cols = t.column_names
        src_col = "url_source" if "url_source" in cols else None
        if src_col is None:
            log(f"no url_source column in {p.name}: {cols}")
            return
        sel = t.filter(pc.is_in(t[src_col], value_set=pa.array(sorted(want))))
        for row in sel.to_pylist():
            found[row[src_col]] = row
    for m in matches:
        r = found.get(m["url_source"])
        if r:
            m["url"] = r.get("url")
            m["url_highres"] = r.get("url_highres")
    with MATCHES.open("w", encoding="utf-8") as out:
        for m in matches:
            out.write(json.dumps(m, ensure_ascii=False) + "\n")
    log(f"resolved {len(found)} of {len(want)}")


def download(classes: list[str], limit_per_class: int, per_author: int) -> None:
    reg = Registry()
    f = Fetcher(delay=1.5, timeout=60)
    matches = [m for m in load_matches() if not m["people_in_caption"] and m.get("url_highres")]
    for cls in classes:
        cands = [m for m in matches if m["classes"][0] == cls]
        have = Counter(r["group"] for r in reg.ok("mgl", cls))
        total = sum(have.values())
        log(f"[{cls}] candidates {len(cands)}, already {total}")
        for m in cands:
            if total >= limit_per_class:
                break
            key = f"mgl:{m['photoid']}"
            group = f"flickr-{m['owner']}"
            if key in reg or have[group] >= per_author:
                continue
            row = {"key": key, "source": "mgl", "query_class": cls, "ok": False}
            got = None
            for u in (m["url_highres"], m.get("url")):
                if not u:
                    continue
                # same path on Flickr's current static host: one host, one rate limit
                u = re.sub(r"^https?://farm\d+\.staticflickr\.com/", "https://live.staticflickr.com/", u)
                try:
                    resp = f.get_bytes(u)
                except Blocked:
                    row["reason"] = "robots"
                    break
                except Exception as e:  # network error: try the next size
                    row["reason"] = f"error {type(e).__name__}"
                    continue
                if resp.status == 200 and "photo_unavailable" not in resp.final_url and len(resp.body) > 3000:
                    got = (u, resp.body)
                    break
                row["reason"] = "unavailable" if "photo_unavailable" in resp.final_url else f"http {resp.status}"
            if got:
                sub = ("charge_candidates", "mgl", cls) if cls in D2_KINDS else ("device_type", "raw", "mgl", cls)
                out = DATA.joinpath(*sub) / f"mgl_{m['photoid']}.jpg"
                info = save_image(got[1], out)
                if info is None or min(info["orig_w"], info["orig_h"]) < 224:
                    out.unlink(missing_ok=True)
                    row["reason"] = "too small or not an image"
                else:
                    row.pop("reason", None)
                    row.update(info)
                    row.update({
                        "ok": True, "file": out.relative_to(ROOT).as_posix(), "license_code": "PD",
                        "license_url": "https://creativecommons.org/publicdomain/mark/1.0/",
                        "author": f"Flickr user {m['owner']}", "author_url": f"https://www.flickr.com/photos/{m['owner']}/",
                        "landing_url": m["url_source"], "image_url": got[0], "title": m["caption"][:120], "group": group,
                        "extra": f"mgl_classes={'+'.join(m['classes'])};license_note={LICENSE_NOTE}",
                    })
                    have[group] += 1
                    total += 1
            reg.put(row)
            if len(reg.rows) % 20 == 0:
                reg.save()
        reg.save()
        log(f"[{cls}] downloaded {total}")


def stats() -> None:
    ms = load_matches()
    print("matches by first class:", dict(Counter(m["classes"][0] for m in ms)))
    print("without people:", dict(Counter(m["classes"][0] for m in ms if not m["people_in_caption"])))
    print("resolved:", sum(1 for m in ms if m.get("url_highres")))
    reg = Registry()
    print("downloaded ok:", dict(Counter(r["query_class"] for r in reg.ok("mgl"))))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["filter", "resolve", "download", "stats"])
    ap.add_argument("--classes", default="powerbank,power_station,router,ups,rechargeable_lamp,battery_12v,led_indicator,display_percent")
    ap.add_argument("--limit-per-class", type=int, default=300)
    ap.add_argument("--per-author", type=int, default=6)
    ap.add_argument("--limit-rows", type=int, default=None)
    a = ap.parse_args()
    if a.cmd == "filter":
        filter_captions(a.limit_rows)
    elif a.cmd == "resolve":
        resolve()
    elif a.cmd == "download":
        download([c for c in a.classes.split(",") if c], a.limit_per_class, a.per_author)
    else:
        stats()
    return 0


if __name__ == "__main__":
    sys.exit(main())
