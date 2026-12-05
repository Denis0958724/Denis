"""Chernihivoblenergo (provider chernihivoblenergo, region chernihiv): schedule images from the official
Telegram channel @chernigivoblenergo through the public web preview https://t.me/s/chernigivoblenergo.

Why Telegram: the website chernihivoblenergo.com.ua (and energy.cn.ua) does not answer from the project network
(TLS errors / timeouts), see server/research/sources_group_b.md. t.me/robots.txt is 404 (no restrictions); the
photo CDN host (cdn*.telesco.pe) robots.txt is checked by the fetcher before the first image.
Posts about the schedule ("Графік погодинних відключень (ГПВ)") carry one image: 12 cards (sub-queues) with off
ranges as text. The post text only has the date and sometimes one changed range, so there are no paired labels.
Some posts are partial (only some districts) - the post text is kept in the sidecar.

Selection: posts that mention the hourly schedule and have a photo; the schedule date comes from the post text
("на 3 грудня", "3 грудня в області діятиме"); per date the first and the last such post. Older pages with
?before=<post id>.

Usage: ml/.venv/Scripts/python.exe -I ml/datasets/schedule_images/scripts/fetch_chernihiv.py [--since 2026-10-01]
       [--max-pages 15] [--max 35] [--delay 3.0] [--dry-run]
"""
from __future__ import annotations

import argparse
import html as htmlmod
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _polite import CACHE, KYIV, Blocked, Fetcher  # noqa: E402
from _d3common import Store, sha256, uk_month_date  # noqa: E402

CHANNEL = "chernigivoblenergo"
PROVIDER = "chernihivoblenergo"
RE_SCHED = re.compile(r"графік\w*\s+погодинних\s+відключень|\bГПВ\b", re.IGNORECASE)


def parse_page(s: str) -> list[dict]:
    out = []
    for blk in s.split("tgme_widget_message_wrap")[1:]:
        post = re.search(r'data-post="([^"]+)"', blk)
        t = re.search(r'<time datetime="([^"]+)"', blk)
        photos = re.findall(r"tgme_widget_message_photo_wrap[^>]*background-image:url\('([^']+)'\)", blk)
        txt = re.search(r'tgme_widget_message_text[^>]*>(.*?)</div>', blk, flags=re.S)
        text = re.sub(r"\s+", " ", htmlmod.unescape(re.sub(r"<[^>]+>", " ", txt.group(1)))).strip() if txt else ""
        if post and t:
            out.append({"post": post.group(1), "id": int(post.group(1).split("/")[-1]), "time": t.group(1),
                        "photos": photos, "text": text})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="2026-10-01")
    ap.add_argument("--max-pages", type=int, default=15)
    ap.add_argument("--max", type=int, default=35)
    ap.add_argument("--delay", type=float, default=3.0)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--refresh-list", action="store_true", help="re-read list pages; images stay cached")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    f = Fetcher(delay=a.delay)
    allp: list[dict] = []
    url = f"https://t.me/s/{CHANNEL}"
    for _ in range(a.max_pages):
        try:
            r = f.get(url, refresh=a.refresh_list)
        except Blocked as ex:
            print("blocked", ex)
            break
        if r.status != 200:
            print("HTTP", r.status, url)
            break
        ps = parse_page(r.text())
        for p in ps:
            p["page_url"] = url
        allp.extend(ps)
        if not ps or min(p["time"] for p in ps)[:10] < a.since:
            break
        url = f"https://t.me/s/{CHANNEL}?before={min(p['id'] for p in ps)}"
    cands = []
    for p in allp:
        if not p["photos"] or not RE_SCHED.search(p["text"]):
            continue
        posted = datetime.fromisoformat(p["time"]).astimezone(KYIV)
        d = uk_month_date(p["text"], posted.year)
        if not d or d < a.since:
            continue
        p["schedule_date"] = d
        p["posted"] = posted.isoformat()
        cands.append(p)
    by_date: dict[str, list[dict]] = {}
    for p in cands:
        by_date.setdefault(p["schedule_date"], []).append(p)
    picks = []
    for d in sorted(by_date, reverse=True):  # newest first, so --max keeps the recent dates
        ps = sorted(by_date[d], key=lambda p: p["id"])
        for p in dict.fromkeys([ps[0]["id"], ps[-1]["id"]]):
            picks.append(next(x for x in ps if x["id"] == p))
    print(f"posts={len(allp)} schedule_posts={len(cands)} dates={len(by_date)} picks={len(picks)}")
    if a.dry_run:
        for p in picks:
            print(p["schedule_date"], p["post"], p["text"][:100])
        return 0
    store = Store()
    # Change posts often reuse one decorative banner ("ГРАФІК ПОГОДИННИХ ВІДКЛЮЧЕНЬ" + light bulb). A picture
    # whose bytes appear under two different posts is treated as decoration: removed and never stored again.
    deco_file = CACHE / "chernihiv_decorative_sha256.txt"
    decorative = set(deco_file.read_text().split()) if deco_file.exists() else set()
    saved = dup = already = deco = 0
    for p in picks:
        if saved >= a.max:
            break
        key = f"tg:{p['post']}"
        if store.has_key(key):
            already += 1
            continue
        img = p["photos"][0]
        try:
            r = f.get(img)
        except Blocked as ex:
            print("blocked", ex)
            continue
        if r.status != 200:
            print("HTTP", r.status, img)
            continue
        digest = sha256(r.body)
        if digest in decorative:
            deco += 1
            continue
        if digest in store.by_sha:
            other = store.by_sha[digest]
            print("decorative (reused by two posts), removing", other.name)
            decorative.add(digest)
            deco_file.write_text("\n".join(sorted(decorative)))
            other.unlink(missing_ok=True)
            other.with_suffix(".json").unlink(missing_ok=True)
            store = Store()
            saved -= 1
            deco += 1
            continue
        meta = {
            "source_url": img,
            "page_url": f"https://t.me/{p['post']}",
            "fetched_at": r.fetched_at,
            "published_at": p["posted"],
            "published_at_note": "Telegram post time converted to Kyiv",
            "post_text": p["text"],
            "list_url": p["page_url"],
            "date_basis": "post_text",
            "cdn_note": "Telegram CDN URLs are signed and expire; page_url is the stable reference",
        }
        path, status = store.store_image(PROVIDER, p["schedule_date"], r.body, meta, source_key=key)
        saved += status == "saved"
        dup += status == "dup-sha"
        print(status, path.name if path else "-", p["post"])
    print(f"done: saved={saved} dup={dup} decorative_skipped={deco} already={already} requests={f.requests_made}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
