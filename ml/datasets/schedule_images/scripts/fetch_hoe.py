"""Khmelnytskoblenergo (provider khmelnytskoblenergo, region khmelnytskyi): schedule images in official news.

Source: https://hoe.com.ua/post/novini-kompaniji?p=N and the posts it links to (robots.txt 404 = no restrictions).
Finding (2026-12-02): since late November the GPV posts are TEXT ONLY ("Підчерга 1.1 – 08:00-12:00; ...") with a
stock cover photo as og:image; the earlier posts (winter 2025/26) put the schedule into the post body as a PNG
(<img alt="ГПВ-23.02.2026" src="/Content/Uploads/...png">) without the hours in text. So images and text are
almost never in the same post. This script downloads body images only (never og:image) and, if the same post
also has the per-sub-queue text, keeps that text in the sidecar ("paired_text") for pair_labels_hoe.py.

Usage: ml/.venv/Scripts/python.exe -I ml/datasets/schedule_images/scripts/fetch_hoe.py [--max-pages 25]
       [--max 25] [--delay 3.0] [--dry-run]
"""
from __future__ import annotations

import argparse
import html as htmlmod
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _polite import Blocked, Fetcher  # noqa: E402
from _d3common import Store  # noqa: E402

SITE = "https://hoe.com.ua"
PROVIDER = "khmelnytskoblenergo"
RE_SLUG = re.compile(r"pogodinn|prognoz|gpv|grafik|vidkljuch|obmezhen", re.IGNORECASE)
# Only posts about one date ("...-na-17-zhovtnja.html"); FAQ/explainer posts with infographics are skipped.
SLUG_MONTHS = {"sichnja": 1, "ljutogo": 2, "bereznja": 3, "kvitnja": 4, "travnja": 5, "chervnja": 6, "lipnja": 7,
               "serpnja": 8, "veresnja": 9, "zhovtnja": 10, "listopada": 11, "grudnja": 12}
RE_SLUG_DATE = re.compile(r"-na-(\d{1,2})-(" + "|".join(SLUG_MONTHS) + r")")
MONTHS = {"Січ": 1, "Лют": 2, "Бер": 3, "Кві": 4, "Тра": 5, "Чер": 6, "Лип": 7, "Сер": 8, "Вер": 9, "Жов": 10,
          "Лис": 11, "Гру": 12}


def post_body(s: str) -> str:
    i = s.find('<div class="post">')
    j = s.find("page__arrows", i)
    return s[i:j] if i >= 0 else ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-pages", type=int, default=25)
    ap.add_argument("--max", type=int, default=25)
    ap.add_argument("--max-posts", type=int, default=70)
    ap.add_argument("--delay", type=float, default=3.0)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    f = Fetcher(delay=a.delay)
    links: dict[str, str] = {}
    for page in range(1, a.max_pages + 1):
        url = f"{SITE}/post/novini-kompaniji" + (f"?p={page}" if page > 1 else "")
        try:
            r = f.get(url)
        except Blocked as ex:
            print("blocked", ex)
            break
        if r.status != 200:
            break
        for href in re.findall(r'href="(/post/[^"]+\.html)"', r.text()):
            if RE_SLUG.search(href) and RE_SLUG_DATE.search(href) and href not in links:
                links[href] = url
    print(f"candidate posts: {len(links)}")
    if a.dry_run:
        for h in list(links)[:80]:
            print(h)
        return 0
    store = Store()
    saved = dup = already = posts_seen = 0
    for href, list_url in links.items():
        if saved >= a.max or posts_seen >= a.max_posts:
            break
        page_url = SITE + href
        try:
            r = f.get(page_url)
        except Blocked as ex:
            print("blocked", ex)
            continue
        posts_seen += 1
        if r.status != 200:
            continue
        s = r.text()
        body = post_body(s)
        imgs = re.findall(r'<img[^>]*src="(/Content/Uploads/[^"]+\.(?:png|jpe?g))"[^>]*>', body, flags=re.I)
        alts = re.findall(r'<img[^>]*alt="([^"]*)"[^>]*src="/Content/Uploads/', body, flags=re.I)
        if not imgs:
            continue
        pub = re.search(r'fa-calendar"></i>\s*(\d{2}) (\S{3}) (\d{4})', s)
        published = f"{pub.group(3)}-{MONTHS.get(pub.group(2), 0):02d}-{pub.group(1)}" if pub else None
        text = re.sub(r"\s+", " ", htmlmod.unescape(re.sub(r"<[^>]+>", " ", body))).strip()
        # schedule date: the date in the post slug ("na-23-ljutogo"); the year from the post date (a post
        # published on 31 Dec about "1 sichnja" gets the next year). Image alts are kept but not trusted
        # (seen: "ГПВ-02042026" in the post for 3 April, "17102027" for 17.10.2026).
        sm = RE_SLUG_DATE.search(href)
        if not (sm and published):
            continue
        year, month = int(published[:4]), SLUG_MONTHS[sm.group(2)]
        if month == 1 and published[5:7] == "12":
            year += 1
        d = f"{year:04d}-{month:02d}-{int(sm.group(1)):02d}"
        for k, img in enumerate(imgs):
            url = SITE + img
            if store.has_url(url):
                already += 1
                continue
            ri = f.get(url)
            if ri.status != 200:
                continue
            meta = {
                "source_url": url,
                "page_url": page_url,
                "fetched_at": ri.fetched_at,
                "published_at": published,
                "published_at_note": "post date shown on the page (day precision)",
                "list_url": list_url,
                "img_alt": alts[k] if k < len(alts) else None,
                "date_basis": "post_slug_date",
                "paired_text": text if re.search(r"Підчерга\s+\d\.\d", text) else None,
            }
            path, status = store.store_image(PROVIDER, d, ri.body, meta, source_key=f"hoe:{href}:{k}")
            saved += status == "saved"
            dup += status == "dup-sha"
            print(status, path.name if path else "-", url)
    print(f"done: saved={saved} dup={dup} already={already} posts_opened={posts_seen} requests={f.requests_made}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
