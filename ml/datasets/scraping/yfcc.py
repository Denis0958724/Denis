"""YFCC15M metadata (Hugging Face) -> CC BY / CC BY-SA Flickr photos of our device classes (owner: claude-h7w2, T-064).

Source of metadata: https://huggingface.co/datasets/mehdidc/yfcc15m (file yfcc15m.csv, ~10 GB): the
15M-photo subset of YFCC100M (Yahoo Flickr Creative Commons 100M, photos uploaded to Flickr up to 2014)
used by OpenAI CLIP. Each row has title, description, user tags, author, license name and URL, and the
static Flickr image URL. We never use it as an image source by itself: every image is downloaded from
Flickr's static host (robots.txt there allows everything) under the CC license its author gave it.

Only "Attribution License" (CC BY 2.0) and "Attribution-ShareAlike License" (CC BY-SA 2.0) rows are kept.
NC and ND rows are dropped. Location fields are never stored.

    # 1) one streaming pass over the CSV (one HTTP request): local index of CC BY / CC BY-SA rows only
    ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/yfcc.py index
    # 2) search the local index with RULES (no network), as often as the rules change
    ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/yfcc.py filter
    # 3) download images of the matches (1.5 s between requests per host)
    ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/yfcc.py download --classes router,ups --limit-per-class 300
    ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/yfcc.py stats
"""
from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import re
import sys
import time
import urllib.request
from collections import Counter
from pathlib import Path
from urllib.parse import unquote_plus

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import DATA, META, ROOT, UA, Blocked, Fetcher, Registry, log, now_kyiv, require_robots, save_image  # noqa: E402

CSV_URL = "https://huggingface.co/datasets/mehdidc/yfcc15m/resolve/main/yfcc15m.csv"
MATCHES = META / "yfcc_matches.jsonl"
INDEX = DATA / "_cache" / "scraping" / "yfcc15m_by_bysa.jsonl.gz"
LICENSES = {
    "http://creativecommons.org/licenses/by/2.0/": "CC-BY-2.0",
    "http://creativecommons.org/licenses/by-sa/2.0/": "CC-BY-SA-2.0",
}
LICENSE_URLS = {v: k.replace("http://", "https://") for k, v in LICENSES.items()}


def rx(*parts: str) -> re.Pattern:
    return re.compile("|".join(parts), re.I)


# A row matches a class if `pos` matches the text and `neg` does not. `need` (optional) must also match.
RULES: dict[str, dict] = {
    "powerbank": {
        "pos": rx(r"\bpower ?banks?\b", r"\bportable (usb )?(charger|battery)\b", r"\bexternal (usb )?battery\b",
                  r"\busb battery\b", r"\bbattery pack\b.*\b(usb|iphone|phone|charg)", r"\bjackery\b",
                  r"\bemergency (usb )?charger\b", r"\bmobile power\b", r"\bpowerbank\b", r"\bpower pack\b.*\busb\b"),
        "neg": rx(r"\bbank of\b", r"\bworld bank\b", r"\bpower station\b", r"\bplant\b"),
    },
    "power_station": {
        "pos": rx(r"\bportable power station\b", r"\bgoal ?zero\b", r"\byeti (150|400|1250)\b", r"\bsolar generator\b",
                  r"\bbattery generator\b", r"\bpower station\b.*\b(portable|camping|battery|solar|lithium)\b"),
        "neg": rx(r"\bnuclear\b", r"\bcoal\b", r"\bhydro\b", r"\bgeothermal\b", r"\bsubstation\b"),
    },
    "router": {
        "pos": rx(r"\b(wifi|wi-fi|wireless|wlan|broadband|dsl|adsl|cable|home|network|internet|4g|3g|lte|mobile|"
                  r"linksys|netgear|d-link|dlink|tp-link|tplink|belkin|buffalo|asus|fon|huawei|zyxel|fritz!?box)"
                  r"[ -]?(router|modem)s?\b",
                  r"\b(router|modem)s?\b.*\b(wifi|wi-fi|wireless|wlan|linksys|netgear|d-link|dlink|tp-link|belkin|"
                  r"buffalo|fon|internet|broadband|dsl|ethernet|lan|network|antenna)",
                  r"\bfritz!?box\b", r"\bairport extreme\b", r"\bmifi\b", r"\bwireless access point\b"),
        "neg": rx(r"\bwoodwork", r"\brouter (bit|table|jig)s?\b", r"\b(plunge|trim|wood) router\b", r"\bcnc\b",
                  r"\bjig\b", r"\btable saw\b", r"\bmortis", r"\bdovetail"),
    },
    "ups": {
        "pos": rx(r"\buninterruptible power\b", r"\bapc back-?ups\b", r"\bback-ups\b", r"\bsmart-?ups\b",
                  r"\bbattery back-?up\b",
                  r"\bapc\b.*\b(ups|battery|backup)\b", r"\bups\b.*\b(apc|battery|backup|uninterruptible|server|"
                  r"computer|power supply|eaton|cyberpower|tripp)\b", r"\bcyberpower\b", r"\beaton ups\b"),
        "neg": rx(r"\bunited parcel\b", r"\bups (truck|store|man|guy|driver|delivery|van|plane|package|box|shipping)\b",
                  r"\bups and downs\b", r"\bpick-?ups?\b", r"\bmake-?ups?\b", r"\bline-?ups?\b", r"\bfollow-?ups?\b"),
    },
    "rechargeable_lamp": {
        "pos": rx(r"\bflash ?lights?\b", r"\bmaglite\b", r"\bmag-?lite\b", r"\bled torch\b", r"\btorch ?light\b",
                  r"\bsurefire\b", r"\bfenix\b.*\b(light|led|torch)\b", r"\bpetzl\b", r"\bhead ?lamp\b.*\b(camping|hiking|led|petzl|caving)\b",
                  r"\b(led|camping|battery|electric|rechargeable|coleman|solar)[ -]lanterns?\b",
                  r"\blanterns?\b.*\b(led|camping|battery|rechargeable|coleman|solar)\b", r"\bemergency light\b",
                  r"\bcamping light\b", r"\brechargeable (lamp|light)\b"),
        "neg": rx(r"\bpaper lantern\b", r"\bsky lantern\b", r"\bjack-?o-?lantern\b", r"\blantern festival\b",
                  r"\bchinese lantern\b", r"\bkerosene\b", r"\boil lamp\b", r"\bstreet ?lamp\b", r"\bflashlight tag\b"),
    },
    "battery_12v": {
        "pos": rx(r"\bcar batter(y|ies)\b", r"\blead[ -]acid\b", r"\bdeep[ -]cycle\b", r"\bagm batter", r"\b12 ?v(olt)? batter",
                  r"\bmotorcycle batter", r"\blifepo4\b", r"\bbattery bank\b", r"\boptima batter", r"\bvarta\b", r"\bexide\b",
                  r"\bautomotive batter", r"\bsealed lead\b", r"\bgel batter", r"\bmarine batter"),
        "neg": rx(r"\bbattery park\b", r"\bgun battery\b", r"\bbattery (fort|point)\b"),
    },
    # D2 candidates: close-ups of charge LEDs and of displays with a charge percentage
    "led_indicator": {
        "pos": rx(r"\b(battery|charge|charging|power) (level )?indicator", r"\bindicator (light|led)s?\b.*\b(battery|charg)",
                  r"\b(power ?bank|portable charger|battery pack|external battery)\b.*\b(leds?|lights)\b",
                  r"\b(leds?|lights)\b.*\b(power ?bank|portable charger|battery pack|external battery)\b",
                  r"\bbattery (level|meter|gauge)\b.*\b(led|light)", r"\bfuel gauge\b.*\bbatter"),
        "neg": rx(r"\bcar dashboard\b", r"\bspeedometer\b"),
    },
    "display_percent": {
        "pos": rx(r"\bbattery (percentage|percent)\b", r"\b\d{1,3} ?% ?(battery|charged|charge)\b",
                  r"\b(ups|inverter|power station|solar charge controller|battery monitor)\b.*\b(lcd|display|screen)\b",
                  r"\b(lcd|display|screen)\b.*\b(battery level|battery capacity|state of charge)\b"),
        "neg": rx(r"\bscreenshot\b", r"\biphone screen\b", r"\blaptop screen\b"),
    },
}


D2_KINDS = ("led_indicator", "display_percent")


def classify(text: str) -> list[str]:
    out = []
    for cls, r in RULES.items():
        if r["pos"].search(text) and not r["neg"].search(text):
            out.append(cls)
    return out


def build_index(limit_rows: int | None = None) -> None:
    """One streaming pass over the 10 GB CSV: keep only CC BY / CC BY-SA rows, only the fields we need.

    Output: data/_cache/scraping/yfcc15m_by_bysa.jsonl.gz (location fields are never stored).
    After this, every search runs locally (`filter`), without new requests to Hugging Face.
    """
    require_robots(CSV_URL)
    req = urllib.request.Request(CSV_URL, headers={"User-Agent": UA})
    t0 = time.time()
    n = kept = 0
    INDEX.parent.mkdir(parents=True, exist_ok=True)
    tmp = INDEX.with_suffix(".tmp")
    with urllib.request.urlopen(req, timeout=120) as resp, gzip.open(tmp, "wt", encoding="utf-8") as out:
        text = io.TextIOWrapper(resp, encoding="utf-8", errors="replace", newline="")
        reader = csv.reader(text)
        header = next(reader)
        col = {h: i for i, h in enumerate(header)}
        log(f"columns: {header}")
        for row in reader:
            n += 1
            if limit_rows and n > limit_rows:
                break
            if n % 1000000 == 0:
                log(f"{n:,} rows, {kept:,} CC BY / CC BY-SA, {time.time() - t0:.0f} s")
            if len(row) < len(header):
                continue
            lic = LICENSES.get(row[col["licenseurl"]].strip())
            if lic is None:
                continue
            kept += 1
            rec = [row[col["photoid"]], row[col["uid"]], unquote_plus(row[col["unickname"]] or ""),
                   unquote_plus(row[col["title"]] or "")[:200], unquote_plus(row[col["usertags"]] or "")[:400],
                   unquote_plus(row[col["description"]] or "")[:400], lic, row[col["serverid"]], row[col["secret"]],
                   row[col["datetaken"]][:10]]
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
    tmp.replace(INDEX)
    log(f"index done: {n:,} rows, {kept:,} CC BY / CC BY-SA, {time.time() - t0:.0f} s")


INDEX_FIELDS = ["photoid", "uid", "unickname", "title", "tags", "desc", "license_code", "serverid", "secret",
                "datetaken"]


def filter_index() -> None:
    """Search the local index with RULES; write matches to data/_meta/scraping/yfcc_matches.jsonl."""
    t0 = time.time()
    n = kept = 0
    by_cls = Counter()
    tmp = MATCHES.with_suffix(".tmp")
    with gzip.open(INDEX, "rt", encoding="utf-8") as f, tmp.open("w", encoding="utf-8") as out:
        for line in f:
            n += 1
            rec = dict(zip(INDEX_FIELDS, json.loads(line)))
            classes = classify(f"{rec['title']} \n {rec['tags']} \n {rec['desc']}")
            if not classes:
                continue
            kept += 1
            for c in classes:
                by_cls[c] += 1
            rec["classes"] = classes
            rec["license_url"] = LICENSE_URLS[rec["license_code"]]
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
    tmp.replace(MATCHES)
    log(f"filter done: {n:,} indexed rows, {kept:,} matches {dict(by_cls)}, {time.time() - t0:.0f} s")


def load_matches() -> list[dict]:
    with MATCHES.open(encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def score(rec: dict, cls: str) -> int:
    """Prefer rows where the class words are in the title or tags (not only in a long description)."""
    r = RULES[cls]["pos"]
    s = 0
    if r.search(rec["title"]):
        s += 2
    if r.search(rec["tags"]):
        s += 1
    return s


def download(classes: list[str], limit_per_class: int, per_author: int) -> None:
    reg = Registry()
    f = Fetcher(delay=1.5, timeout=60)
    matches = load_matches()
    for cls in classes:
        cands = [m for m in matches if m["classes"][0] == cls or (cls in m["classes"] and len(m["classes"]) == 1)]
        cands.sort(key=lambda m: (-score(m, cls), m["photoid"]))
        have = Counter(r["group"] for r in reg.ok("yfcc", cls))
        total = sum(have.values())
        log(f"[{cls}] candidates {len(cands)}, already {total}")
        for m in cands:
            if total >= limit_per_class:
                break
            key = f"yfcc:{m['photoid']}"
            group = f"yfcc-{m['uid']}"
            if key in reg or have[group] >= per_author:
                continue
            row = {"key": key, "source": "yfcc", "query_class": cls, "ok": False}
            base = f"https://live.staticflickr.com/{m['serverid']}/{m['photoid']}_{m['secret']}"
            got = None
            for u in (base + "_b.jpg", base + "_z.jpg", base + ".jpg"):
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
                if resp.status == 404 or "photo_unavailable" in resp.final_url:
                    continue
            if got:
                if cls in D2_KINDS:
                    out = DATA / "charge_candidates" / "yfcc" / cls / f"yfcc_{m['photoid']}.jpg"
                else:
                    out = DATA / "device_type" / "raw" / "yfcc" / cls / f"yfcc_{m['photoid']}.jpg"
                info = save_image(got[1], out)
                if info is None or min(info["orig_w"], info["orig_h"]) < 224:
                    out.unlink(missing_ok=True)
                    row["reason"] = "too small or not an image"
                else:
                    row.pop("reason", None)
                    row.update(info)
                    row.update({
                        "ok": True, "file": out.relative_to(ROOT).as_posix(), "license_code": m["license_code"],
                        "license_url": m["license_url"], "author": m["unickname"],
                        "author_url": f"https://www.flickr.com/photos/{m['uid']}/",
                        "landing_url": f"https://www.flickr.com/photos/{m['uid']}/{m['photoid']}/",
                        "image_url": got[0], "title": m["title"], "group": group,
                        "extra": f"yfcc_classes={'+'.join(m['classes'])};datetaken={m['datetaken'][:10]}",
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
    print("multi-class:", sum(1 for m in ms if len(m["classes"]) > 1))
    print("licenses:", dict(Counter(m["license_code"] for m in ms)))
    print("authors:", len({m["uid"] for m in ms}))
    reg = Registry()
    print("downloaded ok:", dict(Counter(r["query_class"] for r in reg.ok("yfcc"))))
    print("failed:", dict(Counter(r.get("reason", "") for r in reg.rows.values() if r["source"] == "yfcc" and not r.get("ok"))))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["index", "filter", "download", "stats"])
    ap.add_argument("--classes", default=",".join(RULES))
    ap.add_argument("--limit-per-class", type=int, default=300)
    ap.add_argument("--per-author", type=int, default=6, help="max photos of one author per class (diversity)")
    ap.add_argument("--limit-rows", type=int, default=None)
    a = ap.parse_args()
    if a.cmd == "index":
        build_index(a.limit_rows)
    elif a.cmd == "filter":
        filter_index()
    elif a.cmd == "download":
        download([c for c in a.classes.split(",") if c], a.limit_per_class, a.per_author)
    else:
        stats()
    return 0


if __name__ == "__main__":
    sys.exit(main())
