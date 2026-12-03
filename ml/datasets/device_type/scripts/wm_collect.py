"""Collect license-clean candidate images for D1 (device_type) from Wikimedia Commons.

Pipeline (stdlib only, reproducible, resumable):
1. Read ml/datasets/device_type/commons_categories.json: {class: [{category, depth, note, exclude?}]}.
   Entries with "exclude": true are subcategories that are never descended into.
2. List files of every mapped category of EVERY class (so cross-class conflicts are always detected),
   recursing into subcategories up to `depth`. Subcategories whose names suggest people are skipped.
   Files are deduplicated by pageid; a file found in two different classes goes to conflicts.csv
   and is not downloaded.
3. For the selected classes, files are taken round-robin over the mapping entries (diversity), and
   imageinfo is batch-queried (50 pageids per request, iiprop=url|size|mime|extmetadata).
4. Filters: mime image/jpeg or image/png; short side >= 300 px; license only CC0, CC BY *, CC BY-SA *,
   public domain; not NonFree; no personality-rights restriction; title/description/categories must not
   suggest people, documents, screenshots, logos or diagrams; author must be known unless CC0/PD.
5. Download a thumbnail of a *standard* Wikimedia width (960/500/330/250 px; Wikimedia only serves
   standard widths, a 1024 px request would be rounded up to 1280 px), chosen so that the long side is
   <= 1024 px (thumb path on upload.wikimedia.org; originals are never downloaded), to
   data/device_type/raw/commons/<class>/wm_<pageid>.<jpg|png>. Existing files are skipped.
   The downloaded bytes are checked to be real JPEG/PNG and their size is read from the header.
6. Append rows to data/_meta/commons/candidates.csv; rewrite rejected.csv and conflicts.csv.

Politeness: see wm_api.py (3 s between requests per host, maxlag=5, Retry-After, cache of all API
responses under data/_cache/commons/api/).

Usage (from project root):
    ml/.venv/Scripts/python.exe -I ml/datasets/device_type/scripts/wm_collect.py --dry-run
    ml/.venv/Scripts/python.exe -I ml/datasets/device_type/scripts/wm_collect.py
    ml/.venv/Scripts/python.exe -I ml/datasets/device_type/scripts/wm_collect.py --classes powerbank,ups --max-per-class 50
    ml/.venv/Scripts/python.exe -I ml/datasets/device_type/scripts/wm_collect.py --prune   # drop files no longer mapped
Defaults: 200 per priority class, 60 per lower-priority class (laptop, smartphone, tablet, other).
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import re
import sys
import urllib.parse
from collections import OrderedDict, defaultdict
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wm_api import ROOT, Client, RateLimited  # noqa: E402

MAPPING = ROOT / "ml" / "datasets" / "device_type" / "commons_categories.json"
RAW_DIR = ROOT / "data" / "device_type" / "raw" / "commons"
META_DIR = ROOT / "data" / "_meta" / "commons"
CANDIDATES = META_DIR / "candidates.csv"
REJECTED = META_DIR / "rejected.csv"
CONFLICTS = META_DIR / "conflicts.csv"
SUSPICIOUS = META_DIR / "suspicious.csv"

CLASS_ORDER = ["powerbank", "power_station", "laptop", "smartphone", "tablet",
               "router", "ups", "rechargeable_lamp", "battery_12v", "other"]
PRIORITY = {"powerbank", "power_station", "ups", "battery_12v", "rechargeable_lamp", "router"}
DEFAULT_MAX = {c: (200 if c in PRIORITY else 60) for c in CLASS_ORDER}

CSV_COLUMNS = ["file", "class", "source_url", "image_url", "license", "license_url", "author", "title",
               "categories", "width", "height", "collected_at", "category_found_in"]
STANDARD_WIDTHS = [960, 500, 330, 250]
MAX_LONG = 1024
MIN_SHORT_ORIG = 300
MIN_SHORT_FINAL = 160
KYIV = timezone(timedelta(hours=2))  # Europe/Kyiv in winter (EET)

EXTMETA = ("LicenseShortName|License|LicenseUrl|Artist|Credit|UsageTerms|AttributionRequired|"
           "Restrictions|NonFree|Categories|ImageDescription|ObjectName|Copyrighted")

# ------------------------------------------------------------------------------------- filters
RE_PEOPLE = re.compile(
    r"\b(portraits?|selfies?|people|persons?|man|men|woman|women|girls?|boys?|child|children|kids?|"
    r"crowds?|bab(y|ies)|famil(y|ies)|students?|pupils?|teenagers?|toddlers?|mugshots?|"
    r"(fe)?males? with|weddings?|events?|festivals?|parades?|protests?|demonstrations?|ceremon(y|ies)|"
    r"conferences?|meetups?|hackathons?|wikimania|stage|soldiers?|marines?|airm[ae]n|police(m[ae]n)?|"
    r"user group|workers?|employees?|staff|team|volunteers?|actors?|actress(es)?|singers?|"
    r"commanders?|cmdr|corpsman|optometrists?|infantry(m[ae]n)?|korporaal|corporals?|sergeants?|officers?|"
    r"uniforms?|sailors?|veterans?|youth|us navy|defense\.gov|dvids|patients?|doctors?|nurses?|presidency)\b",
    re.I)
RE_DOCS = re.compile(
    r"\b(screenshots?|screen ?shots?|screencaps?|documents?|passports?|receipts?|invoices?|"
    r"id cards?|identity cards?|licen[cs]e plates?|number plates?|user manual|manuals?|announcements?|"
    r"notices?|requirements|regulations?|labels?|spec tags?|type plates?)\b", re.I)
RE_NOT_OBJECT = re.compile(
    r"\b(logos?|logotypes?|icons?|diagrams?|schematics?|schemas?|charts?|graphs?|maps?|drawings?|"
    r"illustrations?|clip ?art|patents?|advertisements?|adverts?|posters?|stamps?|banknotes?|"
    r"packaging artwork|wordmarks?|cartoons?|comics?|infographics?|svg|diagrama|esquema|sch[ée]ma|"
    r"схема|схеми|plokkskeem|schaltbild|schaltplan|blockschaltbild|grafiken?|waveforms?|vs soc|"
    r"brockhaus|encyclopa?edi\w*|rankin kennedy|engravings?|lithographs?|woodcuts?|newspapers?|"
    r"magazines?|catalogues?|page \d+)\b|\((1[6-9]\d\d)\)", re.I)
# device internals / boards: the classifier needs the device as the user sees it
RE_INTERNALS = re.compile(
    r"\b(pcbs?|platine|circuito|circuits?|circuit boards?|motherboards?|mainboards?|controller boards?|"
    r"controllers?|boards?|inside|innen|interior|internals?|disassembled|teardown|opened|case removed|"
    r"cutaway|cross[- ]section|exploded|thermal solution)\b", re.I)
# scenes where the device is not the main object
RE_SCENE = re.compile(
    r"\b(racks?|rackmount|server rooms?|data ?cent(er|re)s?|clusters?|dslam|vending machines?)\b", re.I)
RE_PEOPLE_SUBCAT = re.compile(
    r"\b(people|persons?|men|women|man|woman|girls?|boys?|child|children|females?|males?|selfies?|"
    r"portraits?|zombies?|eating with|animals with|cats in|in art|videos? of|illustrations?|icons?|"
    r"logos?|screenshots?|statistics|events?|festivals?)\b", re.I)
RE_INSTRUCTION = re.compile(
    r"(ignore (all |any )?(previous|prior|above) (instructions|prompts?)|you are an? (ai|assistant|"
    r"language model)|system prompt|\bchatgpt\b|\bclaude\b|\bllm\b|ai agent|disregard .{0,40}instructions|"
    r"prompt injection)", re.I)
MAINTENANCE_CATS = re.compile(
    r"^(pages with maps|files with no machine-readable|media needing|uploaded with|self-published|"
    r"cc-|pd-|gfdl|license migration|items with|taken with|photographs by|files by|images from|"
    r"flickr|quality images|valued images|featured pictures|media with locations|"
    r"files from|created with|uploaded via|translation possible)", re.I)


class _Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data):
        self.parts.append(data)


def strip_html(s: str | None) -> str:
    if not s:
        return ""
    p = _Text()
    try:
        p.feed(str(s))
        p.close()
        t = "".join(p.parts)
    except Exception:
        t = re.sub(r"<[^>]+>", " ", str(s))
    t = html.unescape(t)
    return re.sub(r"\s+", " ", t).strip()


def em(meta: dict, key: str) -> str:
    v = meta.get(key)
    if isinstance(v, dict):
        v = v.get("value")
    return "" if v is None else str(v)


def parse_license(meta: dict) -> tuple[str | None, str]:
    """Return (code, info). code None means not allowed."""
    lic = em(meta, "License").strip().lower()
    short = strip_html(em(meta, "LicenseShortName"))
    s = short.lower()
    if em(meta, "NonFree").strip().lower() in ("true", "1", "yes"):
        return None, f"nonfree:{short}"
    if lic in ("cc0", "cc-zero", "cc0-1.0") or s in ("cc0", "cc0 1.0", "cc-zero"):
        return "CC0-1.0", short
    if lic.startswith("pd") or lic in ("cc-pd", "cc-pd-mark", "public domain") or s.startswith("public domain") \
            or s in ("pd", "no restrictions"):
        return "PD", short
    m = re.fullmatch(r"cc-(by|by-sa)-(\d\.\d)(?:-([a-z]{2,}))?", lic)
    if not m:
        m = re.fullmatch(r"cc[ -](by|by-sa)[ -](\d\.\d)(?:[ -]([a-z]{2,}))?", s)
    if m:
        kind, ver, port = m.group(1), m.group(2), m.group(3)
        code = "CC-" + kind.upper() + "-" + ver + (("-" + port.upper()) if port else "")
        return code, short
    return None, f"license:{short or lic or 'unknown'}"


def canonical_license_url(code: str) -> str:
    if code == "CC0-1.0":
        return "https://creativecommons.org/publicdomain/zero/1.0/"
    if code == "PD":
        return ""
    m = re.fullmatch(r"CC-(BY|BY-SA)-(\d\.\d)(?:-([A-Z]+))?", code)
    if not m:
        return ""
    kind, ver, port = m.group(1).lower(), m.group(2), m.group(3)
    return f"https://creativecommons.org/licenses/{kind}/{ver}/" + (f"{port.lower()}/" if port else "")


def clean_categories(meta: dict) -> list[str]:
    cats = [c.replace("_", " ").strip() for c in em(meta, "Categories").split("|") if c.strip()]
    return cats


# Files rejected after looking at them during the spot check (titles do not reveal the problem).
MANUAL_EXCLUDE = [
    (re.compile(r"^File:Mihkel\.valjaots - "), "opened UPS (circuit boards, wiring) and block diagrams"),
    (re.compile(r"^File:UPS( me volant|-On-line|-hibrid|-rrotullues| paralel)\.JPG$"), "UPS block diagrams"),
    (re.compile(r"^File:20141120 gotthard-basistunnel"), "diesel generator room, not a UPS unit"),
    (re.compile(r"^File:Cobra CPI-475 "), "car DC/AC inverter without battery, not a power station"),
    (re.compile(r"^File:Personalcomputer\.jpg$"), "desk scene with labels, router not visible as main object"),
    (re.compile(r"^File:Autos El[eé]ctricos \(5464231774\)"), "electric car charging port, no battery visible"),
]


def privacy_reason(title: str, desc: str, cats: list[str], meta: dict) -> tuple[str | None, str]:
    for rx, why in MANUAL_EXCLUDE:
        if rx.search(title):
            return "manual_spot_check", why
    restr = em(meta, "Restrictions").lower()
    if "personality" in restr:
        return "privacy_personality_rights", restr
    name = re.sub(r"^File:", "", title)
    name = re.sub(r"\.(jpe?g|png)$", "", name, flags=re.I).replace("_", " ")
    content_cats = [c for c in cats if not MAINTENANCE_CATS.match(c)]
    blob_people = " ".join([name, desc, " ".join(content_cats)]).replace("People's Republic", "PRC")
    m = RE_PEOPLE.search(blob_people)
    if m:
        return "privacy_people", m.group(0)
    m = RE_DOCS.search(" ".join([name, " ".join(content_cats)]))
    if m:
        return "privacy_document_or_screenshot", m.group(0)
    m = RE_NOT_OBJECT.search(" ".join([name, " ".join(content_cats)]))
    if m:
        return "not_object_logo_diagram_or_print", m.group(0)
    m = RE_INTERNALS.search(" ".join([name, " ".join(content_cats)]))
    if m:
        return "not_object_internals", m.group(0)
    m = RE_SCENE.search(" ".join([name, " ".join(content_cats)]))
    if m:
        return "not_object_scene", m.group(0)
    return None, ""


# ------------------------------------------------------------------------------------- images
def image_size(data: bytes) -> tuple[str, int, int] | None:
    """Return (kind, width, height) for real PNG/JPEG data, else None. Header parsing only."""
    if data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
        return "png", int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    if data[:2] == b"\xff\xd8":
        i, n = 2, len(data)
        while i + 4 <= n:
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker == 0xFF:
                i += 1
                continue
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            if marker == 0xD9:
                break
            seglen = int.from_bytes(data[i + 2:i + 4], "big")
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                if i + 9 <= n:
                    h = int.from_bytes(data[i + 5:i + 7], "big")
                    w = int.from_bytes(data[i + 7:i + 9], "big")
                    return "jpg", w, h
                return None
            i += 2 + seglen
    return None


def thumb_url_for_width(ii: dict, width: int) -> str:
    """URL of a standard-width thumbnail on upload.wikimedia.org (team decision D-012), without the utm_*
    tracking query the API appends. The API's thumburl (host thumb.wikimedia.org, same path scheme) is reused
    when it is a /thumb/ URL, otherwise the thumb path is built from the original file URL."""
    tu = urllib.parse.urlsplit(ii.get("thumburl") or "")
    if "/thumb/" in tu.path:
        head, last = tu.path.rsplit("/", 1)
        last = re.sub(r"^\d+px-", f"{width}px-", last)
        return urllib.parse.urlunsplit(("https", "upload.wikimedia.org", head + "/" + last, "", ""))
    u = urllib.parse.urlsplit(ii["url"])
    parts = u.path.split("/")  # ['', 'wikipedia', 'commons', 'a', 'ab', 'Name.jpg']
    name = parts[-1]
    path = "/".join(parts[:3] + ["thumb"] + parts[3:]) + f"/{width}px-{name}"
    return urllib.parse.urlunsplit(("https", "upload.wikimedia.org", path, "", ""))


def choose_download(ii: dict) -> tuple[str, int, int] | None:
    """Pick the thumbnail URL to download and the expected (w, h): the largest standard width that is
    smaller than the original and keeps the long side <= 1024. Originals are never downloaded
    (Wikimedia Robot policy: prefer thumbnails; upload.wikimedia.org rate-limits original downloads)."""
    w, h = int(ii.get("width") or 0), int(ii.get("height") or 0)
    if not w or not h:
        return None
    for sw in STANDARD_WIDTHS:
        if sw >= w:
            continue
        sh = round(h * sw / w)
        if max(sw, sh) <= MAX_LONG:
            return thumb_url_for_width(ii, sw), sw, sh
    return None


# ------------------------------------------------------------------------------------- listing
def cat_title(name: str) -> str:
    return name if name.startswith("Category:") else "Category:" + name


def list_category(c: Client, name: str) -> tuple[list[dict], list[str]]:
    files: list[dict] = []
    subcats: list[str] = []
    for d in c.query_all({"list": "categorymembers", "cmtitle": cat_title(name), "cmtype": "file|subcat",
                          "cmprop": "ids|title|type", "cmlimit": "500"}):
        for m in d.get("query", {}).get("categorymembers", []):
            if m.get("type") == "subcat" or m.get("ns") == 14:
                subcats.append(m["title"][len("Category:"):])
            elif m.get("ns") == 6:
                files.append({"pageid": m["pageid"], "title": m["title"]})
    return files, subcats


def walk_class(c: Client, entries: list[dict], log) -> "OrderedDict[int, dict]":
    """Return pageid -> {title, root, found_in:[...]} for one class (insertion order = listing order)."""
    excluded = {e["category"] for e in entries if e.get("exclude")}
    out: "OrderedDict[int, dict]" = OrderedDict()
    for e in entries:
        if e.get("exclude"):
            continue
        root = e["category"]
        if root.startswith("search:"):
            # full-text search over file pages (namespace 6), bitmaps only, at most `max` results
            term = root[len("search:"):]
            cap = int(e.get("max", 300))
            got = 0
            for d in c.query_all({"list": "search", "srsearch": f"{term} filetype:bitmap", "srnamespace": "6",
                                  "srlimit": "100", "srprop": ""}):
                for m in d.get("query", {}).get("search", []):
                    if got >= cap:
                        break
                    rec = out.setdefault(m["pageid"], {"title": m["title"], "root": root, "found_in": []})
                    if root not in rec["found_in"]:
                        rec["found_in"].append(root)
                    got += 1
                if got >= cap:
                    break
            log(f"    search {term!r}: {got} files")
            continue
        depth = int(e.get("depth", 0))
        seen_cats = set()
        queue = [(root, 0, root)]
        while queue:
            name, d, path = queue.pop(0)
            if name in seen_cats:
                continue
            seen_cats.add(name)
            files, subs = list_category(c, name)
            for f in files:
                rec = out.setdefault(f["pageid"], {"title": f["title"], "root": root, "found_in": []})
                if path not in rec["found_in"]:
                    rec["found_in"].append(path)
            if d < depth:
                for s in subs:
                    if s in excluded:
                        continue
                    if RE_PEOPLE_SUBCAT.search(s):
                        log(f"    skip subcat (name filter): {s}")
                        continue
                    queue.append((s, d + 1, f"{path} > {s}"))
    return out


def round_robin(items: "OrderedDict[int, dict]", entries: list[dict]) -> list[int]:
    roots = [e["category"] for e in entries if not e.get("exclude")]
    buckets: dict[str, list[int]] = {r: [] for r in roots}
    for pid, rec in items.items():
        buckets[rec["root"]].append(pid)
    order: list[int] = []
    idx = 0
    while any(buckets.values()):
        r = roots[idx % len(roots)]
        if buckets[r]:
            order.append(buckets[r].pop(0))
        idx += 1
    return order


# ------------------------------------------------------------------------------------- csv helpers
def read_candidates() -> list[dict]:
    if not CANDIDATES.exists():
        return []
    with CANDIDATES.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_candidates(rows: list[dict]) -> None:
    META_DIR.mkdir(parents=True, exist_ok=True)
    tmp = CANDIDATES.with_suffix(".csv.part")
    with tmp.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in CSV_COLUMNS})
    tmp.replace(CANDIDATES)


def pageid_of(file_rel: str) -> int | None:
    m = re.search(r"wm_(\d+)\.(jpg|png)$", file_rel)
    return int(m.group(1)) if m else None


# ------------------------------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--classes", default="", help="comma-separated class keys (default: all in mapping)")
    ap.add_argument("--max-per-class", type=int, default=None,
                    help="cap of kept files per class (default 200 priority / 60 lower-priority)")
    ap.add_argument("--delay", type=float, default=3.0, help="seconds between requests per host (min 3)")
    ap.add_argument("--download-delay", type=float, default=6.0,
                    help="seconds between downloads from thumb./upload.wikimedia.org (never below --delay)")
    ap.add_argument("--dry-run", action="store_true", help="list + filter only, no downloads, no CSV writes")
    ap.add_argument("--prune", action="store_true",
                    help="delete downloaded files of selected classes that are no longer mapped or are conflicts")
    ap.add_argument("--no-cache", action="store_true", help="ignore cached API responses (still writes cache)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    log = print

    mapping: dict = json.loads(MAPPING.read_text(encoding="utf-8"))
    unknown = [k for k in mapping if k not in CLASS_ORDER]
    if unknown:
        log(f"unknown classes in mapping: {unknown}")
        return 2
    selected = [c for c in CLASS_ORDER if c in mapping]
    if a.classes:
        want = [s.strip() for s in a.classes.split(",") if s.strip()]
        bad = [s for s in want if s not in mapping]
        if bad:
            log(f"classes not in mapping: {bad}")
            return 2
        selected = [c for c in CLASS_ORDER if c in want]
    limits = {c: (a.max_per_class if a.max_per_class is not None else DEFAULT_MAX[c]) for c in selected}

    c = Client(delay=a.delay, use_cache=not a.no_cache, log=log)
    for h in ("upload.wikimedia.org", "thumb.wikimedia.org"):
        c.host_delay[h] = max(a.delay, a.download_delay)
    rate_limited = ""

    # ---- 1. list all classes (for conflict detection)
    per_class: dict[str, "OrderedDict[int, dict]"] = {}
    for cls in [k for k in CLASS_ORDER if k in mapping]:
        log(f"[list] {cls}")
        per_class[cls] = walk_class(c, mapping[cls], log)
        log(f"[list] {cls}: {len(per_class[cls])} files")
    owners: dict[int, list[str]] = defaultdict(list)
    for cls, items in per_class.items():
        for pid in items:
            owners[pid].append(cls)
    conflicts = {pid: cl for pid, cl in owners.items() if len(cl) > 1}
    log(f"[list] conflicts: {len(conflicts)} files in more than one class")

    # ---- 2. existing state
    existing = read_candidates()
    if a.prune and not a.dry_run:
        keep_rows = []
        for r in existing:
            pid = pageid_of(r["file"])
            cls = r["class"]
            ok = cls not in selected or (pid is not None and pid in per_class.get(cls, {}) and pid not in conflicts)
            if ok:
                keep_rows.append(r)
            else:
                p = ROOT / r["file"]
                if p.exists():
                    p.unlink()
                log(f"[prune] removed {r['file']} ({r['title']})")
        if len(keep_rows) != len(existing):
            write_candidates(keep_rows)
        existing = keep_rows
    have_rows = {r["file"]: r for r in existing}
    have_count: dict[str, int] = defaultdict(int)
    for r in existing:
        have_count[r["class"]] += 1
    # kept_count counts files that pass all filters in THIS run (already downloaded ones included), so a
    # re-run re-evaluates the same files in the same order and reproduces rejected.csv.
    kept_count: dict[str, int] = defaultdict(int)
    rejected_keys: set[tuple[str, int]] = set()

    rejected: list[tuple[str, str, str, str]] = []
    suspicious: list[tuple[str, str]] = []
    new_rows: list[dict] = []
    dry_sel: list[tuple[str, str, str, str, str]] = []
    stats = defaultdict(lambda: defaultdict(int))

    def reject(cls: str, pid: int, title: str, reason: str, detail: str = "") -> None:
        rejected_keys.add((cls, pid))
        rejected.append((title, reason, cls, detail))

    if not CANDIDATES.exists() and not a.dry_run:
        write_candidates([])
    fout = None if a.dry_run else CANDIDATES.open("a", encoding="utf-8", newline="")
    writer = None if fout is None else csv.DictWriter(fout, fieldnames=CSV_COLUMNS)

    try:
        for cls in selected:
            items = per_class[cls]
            order = [pid for pid in round_robin(items, mapping[cls]) if pid not in conflicts]
            log(f"[{cls}] {len(order)} unique non-conflict files listed, have {have_count[cls]} on disk, "
                f"limit {limits[cls]}")
            pos = 0
            while kept_count[cls] < limits[cls] and pos < len(order):
                batch = order[pos:pos + 50]
                pos += len(batch)
                d = c.api({"prop": "imageinfo", "pageids": "|".join(str(p) for p in batch),
                           "iiprop": "url|size|mime|extmetadata", "iiurlwidth": "960",
                           "iiextmetadatafilter": EXTMETA, "iiextmetadatalanguage": "en"})
                pages = {p["pageid"]: p for p in d.get("query", {}).get("pages", []) if "pageid" in p}
                for pid in batch:
                    if kept_count[cls] >= limits[cls]:
                        break
                    rec = items[pid]
                    title = rec["title"]
                    p = pages.get(pid)
                    if not p or not p.get("imageinfo"):
                        reject(cls, pid, title, "no_imageinfo", "")
                        continue
                    ii = p["imageinfo"][0]
                    meta = ii.get("extmetadata", {})
                    mime = ii.get("mime", "")
                    if mime not in ("image/jpeg", "image/png"):
                        stats[cls]["skip_mime"] += 1
                        continue  # not an audit-relevant rejection (svg, tif, pdf, video ...)
                    w, h = int(ii.get("width") or 0), int(ii.get("height") or 0)
                    if min(w, h) < MIN_SHORT_ORIG:
                        stats[cls]["skip_small"] += 1
                        continue
                    desc = strip_html(em(meta, "ImageDescription")) + " " + strip_html(em(meta, "ObjectName"))
                    cats = clean_categories(meta)
                    if RE_INSTRUCTION.search(desc) or RE_INSTRUCTION.search(title):
                        suspicious.append((title, desc[:300]))
                    code, info = parse_license(meta)
                    if code is None:
                        reject(cls, pid, title, "license", info)
                        continue
                    reason, detail = privacy_reason(title, desc, cats, meta)
                    if reason:
                        reject(cls, pid, title, reason, detail)
                        continue
                    author = strip_html(em(meta, "Artist")) or strip_html(em(meta, "Credit"))
                    if not author and code not in ("PD", "CC0-1.0"):
                        reject(cls, pid, title, "no_author", info)
                        continue
                    if not author:
                        author = "unknown"
                    choice = choose_download(ii)
                    if choice is None:
                        reject(cls, pid, title, "no_suitable_size", f"{w}x{h}")
                        continue
                    url, ew, eh = choice
                    if min(ew, eh) < MIN_SHORT_FINAL:
                        reject(cls, pid, title, "too_small_after_resize", f"{ew}x{eh}")
                        continue
                    ext = "png" if mime == "image/png" else "jpg"
                    rel = f"data/device_type/raw/commons/{cls}/wm_{pid}.{ext}"
                    dest = ROOT / rel
                    if rel in have_rows and dest.exists():
                        kept_count[cls] += 1  # collected in an earlier run
                        stats[cls]["lic_" + code] += 1
                        continue
                    if a.dry_run:
                        dry_sel.append((cls, title, code, f"{w}x{h}", " | ".join(rec["found_in"])))
                        kept_count[cls] += 1
                        stats[cls]["would_download"] += 1
                        stats[cls]["lic_" + code] += 1
                        continue
                    if not dest.exists():
                        try:
                            c.download(url, dest)
                        except RateLimited:
                            raise
                        except Exception as e:  # noqa: BLE001
                            reject(cls, pid, title, "download_failed", repr(e)[:200])
                            continue
                    data = dest.read_bytes()
                    info_img = image_size(data)
                    if info_img is None or info_img[0] != ext:
                        dest.unlink(missing_ok=True)
                        reject(cls, pid, title, "bad_image_data", str(info_img))
                        continue
                    _, fw, fh = info_img
                    if max(fw, fh) > MAX_LONG or min(fw, fh) < MIN_SHORT_FINAL:
                        dest.unlink(missing_ok=True)
                        reject(cls, pid, title, "bad_final_size", f"{fw}x{fh}")
                        continue
                    lic_url = em(meta, "LicenseUrl").strip() or canonical_license_url(code)
                    row = {
                        "file": rel, "class": cls,
                        "source_url": ii.get("descriptionurl", ""), "image_url": url,
                        "license": code, "license_url": lic_url, "author": author[:300],
                        "title": title, "categories": "|".join(cats), "width": fw, "height": fh,
                        "collected_at": datetime.now(KYIV).isoformat(timespec="seconds"),
                        "category_found_in": " | ".join(rec["found_in"]),
                    }
                    writer.writerow(row)
                    fout.flush()
                    have_rows[rel] = row
                    new_rows.append(row)
                    kept_count[cls] += 1
                    stats[cls]["lic_" + code] += 1
                    if kept_count[cls] % 10 == 0:
                        log(f"  [{cls}] kept {kept_count[cls]}")
            log(f"[{cls}] done: kept {kept_count[cls]} (new this run {sum(1 for r in new_rows if r['class'] == cls)})")
    except RateLimited as e:
        rate_limited = str(e)
        log(f"[stop] {rate_limited}. Progress is saved; re-run the same command later to resume.")
    finally:
        if fout:
            fout.close()

    if a.prune and not a.dry_run and rejected_keys:
        rows = read_candidates()
        keep = []
        for r in rows:
            pid = pageid_of(r["file"])
            if (r["class"], pid) in rejected_keys:
                (ROOT / r["file"]).unlink(missing_ok=True)
                log(f"[prune] removed now-rejected {r['file']} ({r['title']})")
            else:
                keep.append(r)
        if len(keep) != len(rows):
            write_candidates(keep)

    if a.dry_run:
        META_DIR.mkdir(parents=True, exist_ok=True)
        with (META_DIR / "dryrun_selection.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["class", "title", "license", "orig_size", "category_found_in"])
            w.writerows(dry_sel)

    # ---- 3. audit files
    if not a.dry_run:
        META_DIR.mkdir(parents=True, exist_ok=True)
        # rejected.csv keeps rows of classes not processed in this run
        old_rej = []
        if REJECTED.exists():
            with REJECTED.open("r", encoding="utf-8", newline="") as f:
                old_rej = [r for r in csv.DictReader(f) if r.get("class") not in selected]
        with REJECTED.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["title", "reason", "class", "detail"])
            for r in old_rej:
                w.writerow([r["title"], r["reason"], r["class"], r["detail"]])
            for t, reason, cls, detail in rejected:
                w.writerow([t, reason, cls, detail])
        with CONFLICTS.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["pageid", "title", "classes", "found_in"])
            for pid, cl in sorted(conflicts.items()):
                t = next(per_class[x][pid]["title"] for x in cl)
                fi = " || ".join(f"{x}: {' | '.join(per_class[x][pid]['found_in'])}" for x in cl)
                w.writerow([pid, t, ",".join(cl), fi])
        # instruction-like text found in titles/descriptions (regex hit only, needs a human look; never acted upon)
        with SUSPICIOUS.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["title", "description_head"])
            for t, dsc in dict(suspicious).items():
                w.writerow([t, dsc])

    # ---- 4. summary
    log("\n== summary ==")
    rej_by = defaultdict(int)
    for _, reason, _, _ in rejected:
        rej_by[reason] += 1
    for cls in selected:
        lic = {k[4:]: v for k, v in stats[cls].items() if k.startswith("lic_")}
        log(f"{cls:<18} kept={kept_count[cls]:<4} new={sum(1 for r in new_rows if r['class'] == cls):<4} "
            f"skip_mime={stats[cls]['skip_mime']} skip_small={stats[cls]['skip_small']} "
            f"licenses(new)={dict(sorted(lic.items()))}")
    log(f"rejected this run by reason: {dict(sorted(rej_by.items()))}")
    log(f"suspicious instruction-like texts: {len(suspicious)}")
    for t, dsc in suspicious:
        log(f"  suspicious: {t} :: {dsc[:200]}")
    log(f"api requests: network={c.n_api_net} cached={c.n_api_cached}; downloads={c.n_downloads}")
    if rate_limited:
        log("NOT COMPLETE: stopped because of upload host rate limiting (see [stop] line)")
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
