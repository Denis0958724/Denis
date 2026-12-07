"""Lvivoblenergo (provider loe-lviv, region lviv): official schedule images with their own text version.

Source: https://api.loe.lviv.ua/api/menus?page=1&type=photo-grafic (one JSON document, robots.txt 404 = allowed).
The "Arhiv" menu item lists every published version: imageUrl (desktop PNG), slug (mobile PNG) and rawHtml /
rawMobileHtml (the same schedule as text: "Група 1.1. Електроенергії немає з 08:00 до 11:30."). The text is kept
in the sidecar ("paired_text") and turned into labels by pair_labels_loe.py.

Selection (limited research set): versions whose text names a schedule date in [--since, --until]; per date the
last version (desktop), plus the first version when its text differs, plus the mobile image of the last version
on every --mobile-every-th date.

Usage: ml/.venv/Scripts/python.exe -I ml/datasets/schedule_images/scripts/fetch_loe.py [--since 2026-10-01]
       [--until 2026-12-31] [--max 80] [--delay 3.0] [--dry-run] [--refresh-list]
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _polite import Blocked, Fetcher  # noqa: E402
from _d3common import Store  # noqa: E402

API = "https://api.loe.lviv.ua"
LIST_URL = API + "/api/menus?page=1&type=photo-grafic"
PAGE_URL = "https://poweron.loe.lviv.ua/"
PROVIDER = "loe-lviv"

RE_DATE = re.compile(r"Графік погодинних відключень на (\d\d)\.(\d\d)\.(\d{4})")
RE_SENT = re.compile(r"передано (\d\d:\d\d) (\d\d)\.(\d\d)\.(\d{4})")


def text_norm(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip()


def collect(doc: dict) -> list[dict]:
    # The API answered {"hydra:member": [...]} until 2026-12-07 and a plain list afterwards; accept both.
    menus = doc["hydra:member"] if isinstance(doc, dict) else doc
    items = menus[0]["menuItems"]
    arch = [i for i in items if i.get("name") == "Arhiv"]
    out = []
    for c in (arch[0].get("children", []) if arch else []):
        raw = c.get("rawHtml") or ""
        m = RE_DATE.search(raw)
        s = RE_SENT.search(c.get("name", ""))
        if not (m and s and c.get("imageUrl")):
            continue
        out.append({
            "id": c["id"],
            "name": c["name"],
            "schedule_date": f"{m.group(3)}-{m.group(2)}-{m.group(1)}",
            "sent_at": f"{s.group(4)}-{s.group(3)}-{s.group(2)}T{s.group(1)}",
            "image": c["imageUrl"],
            "mobile": c.get("slug") or "",
            "raw_html": raw,
            "raw_mobile_html": c.get("rawMobileHtml") or "",
        })
    return out


def select(entries: list[dict], since: str, until: str, mobile_every: int, date_every: int = 1) -> list[tuple[dict, str]]:
    by_date: dict[str, list[dict]] = {}
    for e in entries:
        if since <= e["schedule_date"] <= until:
            by_date.setdefault(e["schedule_date"], []).append(e)
    picks: list[tuple[dict, str]] = []
    for k, d in enumerate(sorted(by_date)[::max(1, date_every)]):
        vers = sorted(by_date[d], key=lambda e: e["id"])
        last, first = vers[-1], vers[0]
        picks.append((last, "desktop"))
        if first is not last and text_norm(first["raw_html"]) != text_norm(last["raw_html"]):
            picks.append((first, "desktop"))
        if mobile_every and k % mobile_every == 0 and last["mobile"]:
            picks.append((last, "mobile"))
    return picks


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="2026-10-01")
    ap.add_argument("--until", default=(date.today() + timedelta(days=1)).isoformat())
    ap.add_argument("--max", type=int, default=80)
    ap.add_argument("--mobile-every", type=int, default=3)
    ap.add_argument("--date-every", type=int, default=1, help="keep every n-th schedule date (thinning old archives)")
    ap.add_argument("--delay", type=float, default=3.0)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--refresh-list", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    f = Fetcher(delay=a.delay)
    lst = f.get(LIST_URL, refresh=a.refresh_list)
    if lst.status != 200:
        print("list failed", lst.status)
        return 1
    entries = collect(lst.json())
    picks = select(entries, a.since, a.until, a.mobile_every, a.date_every)
    dates = sorted({e["schedule_date"] for e, _ in picks})
    print(f"archive entries with text: {len(entries)}; picked {len(picks)} images over {len(dates)} dates "
          f"({dates[0] if dates else '-'} .. {dates[-1] if dates else '-'})")
    if a.dry_run:
        return 0

    store = Store()
    saved = dup = skipped = 0
    for e, variant in picks[: a.max]:
        rel = e["image"] if variant == "desktop" else e["mobile"]
        url = API + rel
        if store.has_url(url):
            skipped += 1
            continue
        try:
            r = f.get(url)
        except Blocked as ex:
            print("blocked", ex)
            continue
        if r.status != 200:
            print("HTTP", r.status, url)
            continue
        meta = {
            "source_url": url,
            "page_url": PAGE_URL,
            "fetched_at": r.fetched_at,
            "published_at": e["sent_at"],
            "published_at_note": "archive item name 'Графік передано HH:MM DD.MM.YYYY', Kyiv local time",
            "list_url": LIST_URL,
            "archive_item_id": e["id"],
            "variant": variant,
            "paired_text": e["raw_html"] if variant == "desktop" else (e["raw_mobile_html"] or e["raw_html"]),
        }
        path, status = store.store_image(PROVIDER, e["schedule_date"], r.body, meta, source_key=f"loe:{e['id']}:{variant}")
        if status == "saved":
            saved += 1
        elif status == "dup-sha":
            dup += 1
        print(status, path.name if path else "-", url)
    print(f"done: saved={saved} dup={dup} already={skipped} requests={f.requests_made}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
