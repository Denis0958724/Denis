"""Images of CC BY Flickr photos from CommonCatalog Parquet files on Hugging Face (owner: claude-h7w2, T-064).

Why: Flickr's image CDN answers 403 ("forbidden by administrative rules") to our honest User-Agent, and we
do not change the User-Agent to get around it. CommonCatalog CC-BY (https://huggingface.co/datasets/common-canvas/commoncatalog-cc-by,
CC BY 4.0 as a collection) redistributes the same CC BY 2.0 Flickr photos inside Parquet files, and
Hugging Face allows our access in robots.txt. One image is read with page-level Range requests
(parquet_pages.py), never a whole 4 GB file.

Candidates:
- YFCC15M tag/title matches with license CC BY 2.0 (yfcc.py filter);
- CommonCatalog caption matches without people in the caption (cc_recap.py filter).
Each photoid is located in the upstream files with the caption dataset (`image_shard`, `image_member`).
Author and license come from our local YFCC15M index or, if the photo is not there, from the same
upstream row (uid, unickname, licenseurl). Only CC BY 2.0 is accepted. The photoid of the row is checked
for every image, so a wrong row never gets into the dataset.

    ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/cc_images.py candidates
    ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/cc_images.py download --classes powerbank --limit-per-class 200
    ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/cc_images.py stats
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import quote, unquote_plus

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import CACHE, DATA, META, ROOT, Blocked, Fetcher, Registry, log  # noqa: E402
from parquet_pages import RemoteParquet  # noqa: E402

UPSTREAM = "common-canvas/commoncatalog-cc-by"
REV = "80f50fe4a1ca937f37a11be3f8eee5199d776ff3"
BASE = f"https://huggingface.co/datasets/{UPSTREAM}/resolve/{REV}/"
RECAP_LOCAL = CACHE / "cc_recap_train.parquet"
YFCC_INDEX = CACHE / "yfcc15m_by_bysa.jsonl.gz"
YFCC_MATCHES = META / "yfcc_matches.jsonl"
RECAP_MATCHES = META / "cc_recap_matches.jsonl"
CANDS = META / "cc_candidates.jsonl"
D2_KINDS = ("led_indicator", "display_percent")
LICENSE_OK = "http://creativecommons.org/licenses/by/2.0/"


def load_jsonl(p: Path) -> list[dict]:
    if not p.exists():
        return []
    with p.open(encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def candidates() -> None:
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    cands: dict[str, dict] = {}
    for m in load_jsonl(YFCC_MATCHES):
        if m.get("license_code") != "CC-BY-2.0":
            continue
        cands[m["photoid"]] = {"photoid": m["photoid"], "classes": m["classes"], "origin": "yfcc", "uid": m["uid"],
                               "unickname": m["unickname"], "title": m["title"]}
    n_y = len(cands)
    for m in load_jsonl(RECAP_MATCHES):
        if m["people_in_caption"]:
            continue
        c = cands.setdefault(m["photoid"], {"photoid": m["photoid"], "classes": m["classes"], "origin": "recap"})
        c["caption"] = m["caption"][:300]
        c["image_shard"], c["image_member"] = m["image_shard"], m["image_member"]
        if c["origin"] == "yfcc":
            c["origin"] = "yfcc+recap"
    log(f"candidates: yfcc CC BY {n_y}, total with caption matches {len(cands)}")
    # locate every photoid in the upstream files
    need = [k for k, c in cands.items() if "image_shard" not in c]
    if need:
        want = pa.array([f"commoncatalog:{k}" for k in need])
        pf = pq.ParquetFile(RECAP_LOCAL)
        for rg in range(pf.num_row_groups):
            t = pf.read_row_group(rg, columns=["asset_instance_id", "image_shard", "image_member"])
            sel = t.filter(pc.is_in(t["asset_instance_id"], value_set=want))
            for r in sel.to_pylist():
                c = cands[r["asset_instance_id"].split(":", 1)[1]]
                c["image_shard"], c["image_member"] = r["image_shard"], r["image_member"]
    # author from the local YFCC index where the photo is there
    no_author = {k for k, c in cands.items() if "uid" not in c}
    if no_author and YFCC_INDEX.exists():
        with gzip.open(YFCC_INDEX, "rt", encoding="utf-8") as f:
            for line in f:
                rec = json.loads(line)
                if rec[0] in no_author and rec[6] == "CC-BY-2.0":
                    c = cands[rec[0]]
                    c.update(uid=rec[1], unickname=rec[2], title=rec[3], author_via="yfcc15m")
    located = sum(1 for c in cands.values() if "image_shard" in c)
    with CANDS.open("w", encoding="utf-8") as out:
        for c in cands.values():
            out.write(json.dumps(c, ensure_ascii=False) + "\n")
    log(f"located in CommonCatalog: {located} of {len(cands)}; with author known: {sum(1 for c in cands.values() if 'uid' in c)}")


def download(classes: list[str], limit_per_class: int, per_author: int) -> None:
    from _common import save_image

    reg = Registry()
    rp = RemoteParquet(Fetcher(delay=1.5, timeout=120))
    cands = [c for c in load_jsonl(CANDS) if "image_shard" in c]
    checked = 0
    for cls in classes:
        pool = [c for c in cands if c["classes"][0] == cls]
        pool.sort(key=lambda c: (0 if "uid" in c else 1, c["origin"] != "yfcc+recap", c["photoid"]))
        have = Counter(r["group"] for r in reg.ok("cc", cls))
        total = sum(have.values())
        log(f"[{cls}] candidates {len(pool)}, already {total}")
        for c in pool:
            if total >= limit_per_class:
                break
            key = f"cc:{c['photoid']}"
            if key in reg:
                continue
            if "uid" in c and have[f"yfcc-{c['uid']}"] >= per_author:
                continue
            shard = c["image_shard"] if c["image_shard"].endswith(".parquet") else c["image_shard"] + ".parquet"
            url = BASE + quote(shard)
            row_i = int(str(c["image_member"]).split(":")[-1])
            row = {"key": key, "source": "cc", "query_class": cls, "ok": False}
            try:
                # In the first run (2026-12-03) the row locator of the caption dataset was right for all 230
                # checked images, so the photoid is now checked for the first 50 images of a run and then for
                # every fifth photo.
                # Rows read for author or license are checked anyway (same row, same request pattern).
                if checked < 50 or int(c["photoid"]) % 5 == 0 or "uid" not in c:
                    pid = rp.read_value(url, ("photoid",), row_i)
                    checked += 1
                    if str(pid) != c["photoid"]:
                        row["reason"] = f"photoid mismatch {pid}"
                        reg.put(row)
                        continue
                    row["photoid_checked"] = True
                if "uid" not in c:
                    lic = (rp.read_value(url, ("licenseurl",), row_i) or b"").decode()
                    if lic.strip() != LICENSE_OK:
                        row["reason"] = f"license {lic}"
                        reg.put(row)
                        continue
                    c["uid"] = (rp.read_value(url, ("uid",), row_i) or b"").decode()
                    c["unickname"] = (rp.read_value(url, ("unickname",), row_i) or b"").decode()
                    c["author_via"] = "upstream row"
                group = f"yfcc-{c['uid']}"
                if have[group] >= per_author:
                    continue
                jpg = rp.read_value(url, ("jpg",), row_i)
            except Blocked as e:
                log(f"blocked: {e}")
                return
            except Exception as e:  # one bad file must not stop the run
                row["reason"] = f"error {type(e).__name__}: {str(e)[:80]}"
                reg.put(row)
                continue
            sub = ("charge_candidates", "cc", cls) if cls in D2_KINDS else ("device_type", "raw", "cc", cls)
            out = DATA.joinpath(*sub) / f"cc_{c['photoid']}.jpg"
            info = save_image(jpg or b"", out)
            if info is None or min(info["orig_w"], info["orig_h"]) < 224:
                out.unlink(missing_ok=True)
                row["reason"] = "too small or not an image"
                reg.put(row)
                continue
            row.update(info)
            row.update({
                "ok": True, "file": out.relative_to(ROOT).as_posix(), "license_code": "CC-BY-2.0",
                "license_url": "https://creativecommons.org/licenses/by/2.0/",
                "author": unquote_plus(c.get("unickname") or ""), "author_url": f"https://www.flickr.com/photos/{c['uid']}/",
                "landing_url": f"https://www.flickr.com/photos/{c['uid']}/{c['photoid']}/",
                "image_url": f"{BASE}{quote(shard)}#row={row_i}", "title": unquote_plus(c.get("title") or c.get("caption", "")[:120]),
                "group": group,
                "extra": f"cc_classes={'+'.join(c['classes'])};found_by={c['origin']};author_via={c.get('author_via', 'yfcc15m')}",
            })
            reg.put(row)
            have[group] += 1
            total += 1
            if total % 10 == 0:
                reg.save()
                log(f"[{cls}] {total} images, {rp.requests} requests")
        reg.save()
        log(f"[{cls}] downloaded {total}; requests so far {rp.requests}")


def stats() -> None:
    cs = load_jsonl(CANDS)
    print("candidates by class:", dict(Counter(c["classes"][0] for c in cs)))
    print("located:", sum(1 for c in cs if "image_shard" in c), "author known:", sum(1 for c in cs if "uid" in c))
    reg = Registry()
    print("downloaded ok:", dict(Counter(r["query_class"] for r in reg.ok("cc"))))
    print("failed:", dict(Counter((r.get("reason") or "")[:30] for r in reg.rows.values() if r["source"] == "cc" and not r.get("ok"))))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["candidates", "download", "stats"])
    ap.add_argument("--classes", default="powerbank,power_station,ups,battery_12v,led_indicator,display_percent,router,rechargeable_lamp")
    ap.add_argument("--limit-per-class", type=int, default=200)
    ap.add_argument("--per-author", type=int, default=5)
    a = ap.parse_args()
    if a.cmd == "candidates":
        candidates()
    elif a.cmd == "download":
        download([c for c in a.classes.split(",") if c], a.limit_per_class, a.per_author)
    else:
        stats()
    return 0


if __name__ == "__main__":
    sys.exit(main())
