"""Sumyoblenergo (provider sumyoblenergo, region sumy): schedule images from the official news pages.

Source: https://www.soe.com.ua/press-service/news?page=N (Next.js page; the post list, including each post's
HTML content, is embedded in the React Server Components payload). robots.txt: Allow / except /admin/ and
/api/; only /press-service/news and /uploads/public/news/*.png are requested.
Posts in category "ГПВ" carry the schedule as a PNG ("ГПВ на DD.MM.YYYY", per sub-queue a list of off ranges);
the post field "date" is the schedule date. The post text has no hours, and the site's schedule JSON
(/next-api/shutdowns/schedules) is closed to third-party clients (403, encrypted; not touched), so no paired
labels exist for these images.

Selection: GPV posts with a schedule date >= --since, newest date first; per date the images of the last
post (with --both also of the first post).

Usage: ml/.venv/Scripts/python.exe -I ml/datasets/schedule_images/scripts/fetch_sumy.py [--since 2026-10-01]
       [--max-pages 40] [--max 40] [--delay 3.0] [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _polite import KYIV, Blocked, Fetcher  # noqa: E402
from _d3common import Store  # noqa: E402

SITE = "https://www.soe.com.ua"
PROVIDER = "sumyoblenergo"
RE_IMG = re.compile(r'src=\\?"(https://www\.soe\.com\.ua/uploads/public/news/[0-9a-f]+\.(?:png|jpe?g))')


def rsc_payload(html: str) -> str:
    chunks = re.findall(r'self\.__next_f\.push\(\[1,(".*?")\]\)</script>', html, flags=re.S)
    return "".join(json.loads(c) for c in chunks)


def text_rows(payload: str) -> dict[str, str]:
    """RSC text rows '<id>:T<hexlen>,<utf8 text>' -> {id: text}."""
    b = payload.encode("utf-8")
    rows: dict[str, str] = {}
    for m in re.finditer(rb"(?:^|\n|>)([0-9a-f]+):T([0-9a-f]+),", b):
        start = m.end()
        n = int(m.group(2), 16)
        rows[m.group(1).decode()] = b[start:start + n].decode("utf-8", errors="replace")
    return rows


def posts(payload: str) -> list[dict]:
    dec = json.JSONDecoder()
    rows = text_rows(payload)
    out, seen = [], set()
    for m in re.finditer(r'\{"id":\d+,"categories":', payload):
        try:
            obj, _ = dec.raw_decode(payload, m.start())
        except ValueError:
            continue
        if obj["id"] in seen:
            continue
        seen.add(obj["id"])
        content = (obj.get("content") or {}).get("content") or ""
        if content.startswith("$") and content[1:] in rows:
            content = rows[content[1:]]
        obj["_content"] = content
        out.append(obj)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="2026-10-01")
    ap.add_argument("--max-pages", type=int, default=40)
    ap.add_argument("--max", type=int, default=40)
    ap.add_argument("--delay", type=float, default=3.0)
    ap.add_argument("--both", action="store_true", help="also the first post of each date (default: last only)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--refresh-list", action="store_true", help="re-read list pages; images stay cached")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    f = Fetcher(delay=a.delay)
    allp: list[dict] = []
    for page in range(1, a.max_pages + 1):
        url = f"{SITE}/press-service/news" + (f"?page={page}" if page > 1 else "")
        try:
            r = f.get(url, refresh=a.refresh_list)
        except Blocked as ex:
            print("blocked", ex)
            break
        if r.status != 200:
            print("HTTP", r.status, url)
            break
        ps = posts(rsc_payload(r.text()))
        for p in ps:
            p["_list_url"] = url
        allp.extend(ps)
        if ps and min(p.get("date") or "9999" for p in ps) < a.since:
            break
    gpv = [p for p in allp if any(c.get("name") == "ГПВ" for c in p.get("categories", []))
           and (p.get("date") or "") >= a.since]
    by_date: dict[str, list[dict]] = {}
    for p in gpv:
        by_date.setdefault(p["date"], []).append(p)
    picks = []
    for d in sorted(by_date, reverse=True):  # newest first, so --max keeps the recent dates
        ps = sorted(by_date[d], key=lambda p: p["createdAt"])
        chosen = [ps[-1]] + ([ps[0]] if a.both and len(ps) > 1 else [])
        for p in chosen:
            for img in dict.fromkeys(RE_IMG.findall(p["_content"])):
                picks.append((d, p, img))
    print(f"posts={len(allp)} gpv_posts={len(gpv)} dates={len(by_date)} images={len(picks)}")
    if a.dry_run:
        for d, p, img in picks:
            print(d, p["id"], p["title"], img)
        return 0
    store = Store()
    saved = dup = already = 0
    for d, p, img in picks[: a.max]:
        if store.has_url(img):
            already += 1
            continue
        try:
            r = f.get(img)
        except Blocked as ex:
            print("blocked", ex)
            continue
        if r.status != 200:
            print("HTTP", r.status, img)
            continue
        created = datetime.fromisoformat(p["createdAt"].replace("Z", "+00:00")).astimezone(KYIV).isoformat()
        meta = {
            "source_url": img,
            "page_url": f"{SITE}/press-service/news/{p['url']}",
            "fetched_at": r.fetched_at,
            "published_at": created,
            "published_at_note": "post createdAt converted to Kyiv",
            "post_id": p["id"],
            "post_title": p["title"],
            "list_url": p["_list_url"],
            "date_basis": "post_date_field",
        }
        path, status = store.store_image(PROVIDER, d, r.body, meta, source_key=f"soe:{p['id']}:{img}")
        saved += status == "saved"
        dup += status == "dup-sha"
        print(status, path.name if path else "-", img)
    print(f"done: saved={saved} dup={dup} already={already} requests={f.requests_made}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
