"""CommonCatalog CC-BY captions (Hugging Face) -> Flickr CC BY photos of our classes (owner: claude-h7w2, T-064).

Captions: https://huggingface.co/datasets/BootsofLagrangian/commoncatalog-cc-by-recap-qwen3p5-35b-a3b
(CC BY 4.0, 14.6M detailed descriptions of the images of common-canvas/commoncatalog-cc-by, no image data).
CommonCatalog CC-BY contains only Flickr photos (YFCC100M, up to 2014) that their authors published under
CC BY. A detailed description finds a power bank or a battery indicator even when the Flickr title does not
mention it. Author, license and image URL of every match are read from the upstream CommonCatalog row
(or from our local YFCC15M index when the photo is there); the license is checked per row, only CC BY 2.0.
Images are downloaded from Flickr's static host.

    ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/cc_recap.py fetch     # one request, 6.7 GB
    ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/cc_recap.py filter    # local, no network
    ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/cc_recap.py meta      # author and license per match
    ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/cc_recap.py download --classes powerbank --limit-per-class 300
    ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/cc_recap.py stats
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
import time
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import CACHE, DATA, META, ROOT, UA, Blocked, Fetcher, Registry, log, now_kyiv, require_robots, save_image  # noqa: E402

RECAP = "BootsofLagrangian/commoncatalog-cc-by-recap-qwen3p5-35b-a3b"
RECAP_URL = f"https://huggingface.co/datasets/{RECAP}/resolve/main/data/train-00000-of-00001.parquet"
UPSTREAM = "common-canvas/commoncatalog-cc-by"
UPSTREAM_REV = "80f50fe4a1ca937f37a11be3f8eee5199d776ff3"
LOCAL = CACHE / "cc_recap_train.parquet"
MATCHES = META / "cc_recap_matches.jsonl"
METAF = META / "cc_recap_meta.jsonl"
YFCC_INDEX = CACHE / "yfcc15m_by_bysa.jsonl.gz"
LICENSE_OK = {"http://creativecommons.org/licenses/by/2.0/": "CC-BY-2.0"}
D2_KINDS = ("led_indicator", "display_percent")


def rx(*parts: str) -> re.Pattern:
    return re.compile("|".join(parts), re.I)


PEOPLE = rx(r"\b(man|woman|men|women|person|people|boy|girl|child|children|kid|kids|baby|face|faces|selfie|portrait|"
            r"crowd|smiling|smiles)\b")
# Rules on the generated descriptions (plain English, one paragraph).
RULES: dict[str, re.Pattern] = {
    "powerbank": rx(r"\bpower ?banks?\b", r"\bportable (phone |usb |battery )?chargers?\b", r"\bexternal battery\b",
                    r"\bportable battery pack\b", r"\bbattery pack\b[^.]{0,60}\b(usb|phone|smartphone|charg)"),
    "power_station": rx(r"\bportable power station\b", r"\bsolar generator\b", r"\bportable (solar )?generator\b[^.]{0,40}\bbatter",
                        r"\b(goal zero|jackery|ecoflow|bluetti)\b"),
    "router": rx(r"\b(wi-?fi|wireless|internet|network|broadband|home) router\b", r"\brouter\b[^.]{0,60}\bantenna",
                 r"\b(cable|dsl|adsl|internet) modem\b", r"\bwireless access point\b"),
    "ups": rx(r"\buninterruptible power suppl", r"\bups (unit|device|battery|system)\b", r"\bbattery backup (unit|device|system)\b",
              r"\bapc\b[^.]{0,40}\b(ups|battery|backup)\b"),
    "rechargeable_lamp": rx(r"\bflashlights?\b", r"\b(led|camping|battery[- ]powered|rechargeable|electric|portable) lanterns?\b",
                            r"\bheadlamp\b[^.]{0,40}\b(strap|band|led)\b", r"\bled torch\b", r"\bemergency light\b"),
    "battery_12v": rx(r"\b(car|automotive|lead[- ]acid|deep[- ]cycle|marine|motorcycle|12[- ]?v(olt)?) batter(y|ies)\b"),
    "led_indicator": rx(r"\b(battery|charge|charging|power) (level )?indicator", r"\b(led|indicator) (lights?|dots)\b[^.]{0,60}\b(batter|charg|power bank)",
                        r"\b(power bank|portable charger|battery pack)\b[^.]{0,80}\b(led|leds|indicator lights?|blue lights?|small lights?)\b"),
    "display_percent": rx(r"\bbattery (percentage|percent)\b", r"\b\d{1,3} ?% ?(battery|charged|charge)\b",
                          r"\b(digital|lcd|led) (display|screen|readout)\b[^.]{0,80}\b(battery|percent|%|charge)",
                          r"\b(battery|charge)\b[^.]{0,80}\b(digital|lcd) (display|screen|readout)\b"),
}
NEG: dict[str, re.Pattern] = {
    "router": rx(r"\bwoodwork", r"\brouter (bit|table|jig)s?\b", r"\b(plunge|trim|wood) router\b", r"\bcnc\b", r"\bjig\b"),
    "battery_12v": rx(r"\btoy car\b", r"\bremote[- ]control car\b"),
    "rechargeable_lamp": rx(r"\bpaper lantern", r"\bsky lantern", r"\bjack-o", r"\bchinese lantern", r"\bkerosene\b", r"\boil lamp\b",
                            r"\bcandle", r"\bstreet ?lamp", r"\blantern festival\b"),
    "ups": rx(r"\bdelivery\b", r"\btruck\b", r"\bparcel\b"),
}


QUICK = ("power", "charg", "batter", "router", "modem", "flashlight", "lantern", "headlamp", "torch", "ups ",
         "uninterruptible", "indicator", "percent", "%", "display", "screen", "goal zero", "jackery", "ecoflow", "bluetti",
         "access point", "emergency light", "generator")


def classify(text: str) -> list[str]:
    low = text.lower()
    if not any(k in low for k in QUICK):
        return []
    out = []
    for cls, r in RULES.items():
        if r.search(text) and not (cls in NEG and NEG[cls].search(text)):
            out.append(cls)
    return out


def fetch() -> None:
    """Download the caption parquet in one streaming request (resumes with Range if a part exists)."""
    LOCAL.parent.mkdir(parents=True, exist_ok=True)
    part = LOCAL.with_suffix(".part")
    have = part.stat().st_size if part.exists() else 0
    headers = {"User-Agent": UA}
    if have:
        headers["Range"] = f"bytes={have}-"
    require_robots(RECAP_URL)
    req = urllib.request.Request(RECAP_URL, headers=headers)
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=120) as r, part.open("ab" if have else "wb") as out:
        if have and r.status != 206:
            log("server ignored Range, starting over")
            out.seek(0)
            out.truncate()
            have = 0
        n = have
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            out.write(chunk)
            n += len(chunk)
            if n // (500 << 20) != (n - len(chunk)) // (500 << 20):
                log(f"{n / 1e9:.2f} GB, {time.time() - t0:.0f} s")
    part.replace(LOCAL)
    log(f"fetched {LOCAL.stat().st_size / 1e9:.2f} GB in {time.time() - t0:.0f} s")


def filter_local() -> None:
    import pyarrow.parquet as pq

    pf = pq.ParquetFile(LOCAL)
    cols = ["asset_instance_id", "source_url", "image_shard", "image_member", "caption_text"]
    n = kept = 0
    by_cls = Counter()
    t0 = time.time()
    tmp = MATCHES.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as out:
        for rg in range(pf.num_row_groups):
            t = pf.read_row_group(rg, columns=cols).to_pydict()
            for i in range(len(t["caption_text"])):
                n += 1
                cap = t["caption_text"][i] or ""
                classes = classify(cap)
                if not classes:
                    continue
                people = bool(PEOPLE.search(cap))
                kept += 1
                for c in classes:
                    by_cls[c] += 1
                out.write(json.dumps({
                    "photoid": (t["asset_instance_id"][i] or "").split(":", 1)[-1], "source_url": t["source_url"][i],
                    "image_shard": t["image_shard"][i], "image_member": t["image_member"][i],
                    "caption": cap[:700], "classes": classes, "people_in_caption": people,
                }, ensure_ascii=False) + "\n")
            if rg % 20 == 0:
                log(f"row group {rg}/{pf.num_row_groups}: {n:,} rows, {kept:,} matches {dict(by_cls)}, {time.time() - t0:.0f} s")
    tmp.replace(MATCHES)
    log(f"filter done: {n:,} rows, {kept:,} matches {dict(by_cls)}, {time.time() - t0:.0f} s")


def load_jsonl(p: Path) -> list[dict]:
    if not p.exists():
        return []
    with p.open(encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def meta(max_people: bool = False) -> None:
    """Author, license, server and secret for each match: local YFCC index first, then the upstream row."""
    import pyarrow.parquet as pq
    from huggingface_hub import HfFileSystem

    matches = [m for m in load_jsonl(MATCHES) if max_people or not m["people_in_caption"]]
    done = {r["photoid"]: r for r in load_jsonl(METAF)}
    need = {m["photoid"]: m for m in matches if m["photoid"] not in done}
    log(f"matches without people {len(matches)}, meta known {len(done)}, need {len(need)}")
    if need and YFCC_INDEX.exists():
        with gzip.open(YFCC_INDEX, "rt", encoding="utf-8") as f:
            for line in f:
                rec = json.loads(line)
                if rec[0] in need and rec[6] == "CC-BY-2.0":
                    done[rec[0]] = {"photoid": rec[0], "uid": rec[1], "unickname": rec[2], "title": rec[3],
                                    "license_code": rec[6], "serverid": rec[7], "secret": rec[8], "via": "yfcc15m"}
        log(f"found in local YFCC index: {sum(1 for k in need if k in done)}")
    rest = [m for k, m in need.items() if k not in done]
    by_shard: dict[str, list[dict]] = defaultdict(list)
    for m in rest:
        by_shard[m["image_shard"]].append(m)
    fs = HfFileSystem()
    cols = ["photoid", "uid", "unickname", "title", "licenseurl", "serverid", "secret"]
    last = 0.0
    with METAF.open("a", encoding="utf-8") as out:
        for shard, ms in sorted(by_shard.items()):
            path = f"datasets/{UPSTREAM}@{UPSTREAM_REV}/{shard}"
            if not path.endswith(".parquet"):
                path += ".parquet"
            try:
                wait = 1.5 - (time.time() - last)
                if wait > 0:
                    time.sleep(wait)
                last = time.time()
                pf = pq.ParquetFile(fs.open(path, "rb", block_size=1 << 20))
                starts, acc = [], 0
                for i in range(pf.num_row_groups):
                    starts.append(acc)
                    acc += pf.metadata.row_group(i).num_rows
                groups = defaultdict(list)
                for m in ms:
                    row = int(str(m["image_member"]).split(":")[-1])
                    g = max(i for i, s in enumerate(starts) if s <= row)
                    groups[g].append((row - starts[g], m))
                for g, items in groups.items():
                    t = pf.read_row_group(g, columns=cols).to_pydict()
                    for off, m in items:
                        rec = {c: t[c][off] for c in cols}
                        if str(rec["photoid"]) != m["photoid"]:
                            log(f"photoid mismatch {m['photoid']} != {rec['photoid']} in {shard}")
                            continue
                        lic = LICENSE_OK.get((rec["licenseurl"] or "").strip())
                        row = {"photoid": m["photoid"], "uid": rec["uid"], "unickname": rec["unickname"],
                               "title": (rec["title"] or "")[:200], "license_code": lic, "serverid": str(rec["serverid"]),
                               "secret": rec["secret"], "via": "upstream"}
                        done[m["photoid"]] = row
                        out.write(json.dumps(row, ensure_ascii=False) + "\n")
            except Exception as e:  # one bad shard must not stop the run
                log(f"shard error {shard}: {type(e).__name__}: {e}")
        for k, r in done.items():
            if r.get("via") == "yfcc15m" and k in need:
                out.write(json.dumps(r, ensure_ascii=False) + "\n")
    log(f"meta known: {len(done)}")


def download(classes: list[str], limit_per_class: int, per_author: int) -> None:
    from urllib.parse import unquote_plus

    reg = Registry()
    f = Fetcher(delay=1.5, timeout=60)
    metas = {r["photoid"]: r for r in load_jsonl(METAF)}
    matches = [m for m in load_jsonl(MATCHES) if not m["people_in_caption"]]
    for cls in classes:
        cands = [m for m in matches if m["classes"][0] == cls and m["photoid"] in metas]
        have = Counter(r["group"] for r in reg.ok("ccr", cls))
        total = sum(have.values())
        log(f"[{cls}] candidates with meta {len(cands)}, already {total}")
        for m in cands:
            if total >= limit_per_class:
                break
            md = metas[m["photoid"]]
            key = f"ccr:{m['photoid']}"
            yk = f"yfcc:{m['photoid']}"
            group = f"yfcc-{md['uid']}"  # same author grouping as yfcc.py, so one author never spans two splits
            if key in reg or yk in reg or have[group] >= per_author:
                continue
            row = {"key": key, "source": "ccr", "query_class": cls, "ok": False}
            if md.get("license_code") != "CC-BY-2.0":
                row["reason"] = f"license {md.get('license_code')}"
                reg.put(row)
                continue
            base = f"https://live.staticflickr.com/{md['serverid']}/{m['photoid']}_{md['secret']}"
            got = None
            for u in (base + "_b.jpg", base + "_z.jpg", base + ".jpg"):
                try:
                    resp = f.get_bytes(u)
                except Blocked:
                    row["reason"] = "robots"
                    break
                except Exception as e:  # network error: try next size
                    row["reason"] = f"error {type(e).__name__}"
                    continue
                if resp.status == 200 and "photo_unavailable" not in resp.final_url and len(resp.body) > 3000:
                    got = (u, resp.body)
                    break
                row["reason"] = "unavailable" if "photo_unavailable" in resp.final_url else f"http {resp.status}"
            if got:
                sub = ("charge_candidates", "ccr", cls) if cls in D2_KINDS else ("device_type", "raw", "ccr", cls)
                out = DATA.joinpath(*sub) / f"ccr_{m['photoid']}.jpg"
                info = save_image(got[1], out)
                if info is None or min(info["orig_w"], info["orig_h"]) < 224:
                    out.unlink(missing_ok=True)
                    row["reason"] = "too small or not an image"
                else:
                    row.pop("reason", None)
                    row.update(info)
                    row.update({
                        "ok": True, "file": out.relative_to(ROOT).as_posix(), "license_code": "CC-BY-2.0",
                        "license_url": "https://creativecommons.org/licenses/by/2.0/", "author": unquote_plus(md["unickname"] or ""),
                        "author_url": f"https://www.flickr.com/photos/{md['uid']}/",
                        "landing_url": f"https://www.flickr.com/photos/{md['uid']}/{m['photoid']}/",
                        "image_url": got[0], "title": unquote_plus(md.get("title") or ""), "group": group,
                        "extra": f"ccr_classes={'+'.join(m['classes'])};meta_via={md.get('via')}",
                    })
                    have[group] += 1
                    total += 1
            reg.put(row)
            if len(reg.rows) % 20 == 0:
                reg.save()
        reg.save()
        log(f"[{cls}] downloaded {total}")


def stats() -> None:
    ms = load_jsonl(MATCHES)
    print("matches by first class:", dict(Counter(m["classes"][0] for m in ms)))
    print("without people:", dict(Counter(m["classes"][0] for m in ms if not m["people_in_caption"])))
    print("meta rows:", len(load_jsonl(METAF)))
    reg = Registry()
    print("downloaded ok:", dict(Counter(r["query_class"] for r in reg.ok("ccr"))))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fetch", "filter", "meta", "download", "stats"])
    ap.add_argument("--classes", default=",".join(RULES))
    ap.add_argument("--limit-per-class", type=int, default=300)
    ap.add_argument("--per-author", type=int, default=6)
    a = ap.parse_args()
    if a.cmd == "fetch":
        fetch()
    elif a.cmd == "filter":
        filter_local()
    elif a.cmd == "meta":
        meta()
    elif a.cmd == "download":
        download([c for c in a.classes.split(",") if c], a.limit_per_class, a.per_author)
    else:
        stats()
    return 0


if __name__ == "__main__":
    sys.exit(main())
