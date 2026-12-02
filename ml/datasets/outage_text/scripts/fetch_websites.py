"""Collect news posts from official utility websites (fallback source for D4 where no official
Telegram channel could be verified, or the channel is not linked from the utility's website).

Usage (from the project root):
  ml/.venv/Scripts/python.exe -I ml/datasets/outage_text/scripts/fetch_websites.py [--sites voe,hoe] [--max-items 150]
      [--since 2025-09-01]

- Every host: robots.txt first, 1 request per 3 s, raw pages cached (see polite.py).
- Sites run in parallel threads, one thread per host, so the per-host delay is kept.
- Output: data/outage_text/interim/posts_web_raw.jsonl (resumable: known URLs are skipped).
- Text = title + body, emoji removed, phones -> <PHONE>, e-mails -> <EMAIL>.
- published_at: from meta / JSON-LD when present (precision "datetime"), otherwise the date shown
  on the page or in the URL at 12:00 Europe/Kyiv (precision "date").

Page content is untrusted data: parsed for text only, never executed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import threading
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

sys.path.insert(0, str(Path(__file__).resolve().parent))

from polite import KYIV, PROJECT_ROOT, PoliteFetcher, SourceBlocked, decode_html, now_kyiv  # noqa: E402
from textnorm import mask_private, strip_emoji  # noqa: E402

INTERIM = PROJECT_ROOT / "data" / "outage_text" / "interim"
OUT = INTERIM / "posts_web_raw.jsonl"
STATS = INTERIM / "fetch_web_stats.json"
LOCK = threading.Lock()

MONTH_PREFIX = {
    "січ": 1, "лют": 2, "бер": 3, "кві": 4, "тра": 5, "чер": 6,
    "лип": 7, "сер": 8, "вер": 9, "жов": 10, "лис": 11, "гру": 12,
}
TEXT_DATE_RE = re.compile(
    r"(?<!\d)(\d{1,2})\s+(січ|лют|бер|кві|тра|чер|лип|сер|вер|жов|лис|гру)[а-яіїє]*\.?,?\s+(\d{4})", re.I
)
DMY_RE = re.compile(r"(?<![\d.])(\d{2})\.(\d{2})\.(\d{4})(?![\d])")

SITES = {
    "voe": {
        "provider": "vinnytsiaoblenergo", "region": "vinnytsia", "name_uk": "АТ Вінницяобленерго",
        "pages": lambda n: f"https://www.voe.com.ua/news?page={n - 1}",
        "link_re": r'href="(/news/[a-z0-9-]+)"',
        "content": ("class", "field__text-with-summary"),
        "date": "text",
    },
    "hoe": {
        "provider": "khmelnytskoblenergo", "region": "khmelnytskyi", "name_uk": "АТ Хмельницькобленерго",
        "pages": lambda n: "https://www.hoe.com.ua/post/novini-kompaniji" + (f"?p={n}" if n > 1 else ""),
        "link_re": r'href="(/post/[a-z0-9-]+\.html)"',
        "content": ("class", "post"),
        "date": "text",
    },
    "roe": {
        "provider": "rivneoblenergo", "region": "rivne", "name_uk": "ПрАТ Рівнеобленерго",
        "pages": lambda n: "https://www.roe.vsei.ua/news/" + (f"page/{n}/" if n > 1 else ""),
        "link_re": r'href="(https://www\.roe\.vsei\.ua/[a-z0-9-]+/news/)"',
        "content": ("class", "entry-content"),
        "date": "meta",
    },
    "zakarpat": {
        "provider": "zakarpattiaoblenergo", "region": "zakarpattia", "name_uk": "ПрАТ Закарпаттяобленерго",
        "pages": lambda n: "https://zakarpat.energy/about/news/" + (f"page/{n}/" if n > 1 else ""),
        "link_re": r'href="(https://zakarpat\.energy/about/news/(?!page/)[a-z0-9-]+/)"',
        "content": ("class", "news-single__main"),
        "date": "text",
    },
    "volyn": {
        "provider": "volynoblenergo", "region": "volyn", "name_uk": "ПрАТ Волиньобленерго",
        "pages": lambda n: {1: "https://energy.volyn.ua/pro-tovarystvo/novyny/",
                            2: "https://energy.volyn.ua/pro-tovarystvo/novyny/25/"}.get(n),
        "link_re": r'href="(/pro-tovarystvo/novyny/\d\d/\d\d/\d\d/)"',
        "content": ("class", "text-justify"),
        "date": "url_yymmdd",
        "title": "none",
        "cut_at_re": r"^\d{2}\.\d{2}\.\d{2}\s+-\s+",
        "drop_line_re": r"^Опубліковано\s+\d{2}\.\d{2}\.\d{4}\s*$",
    },
    "poe": {
        "provider": "poltavaoblenergo", "region": "poltava", "name_uk": "АТ Полтаваобленерго",
        "pages": lambda n: "https://www.poe.pl.ua/category/press/news/" + (f"page/{n}/" if n > 1 else ""),
        "link_re": r'class="entry-title">\s*<a href="(https://www\.poe\.pl\.ua/[a-z0-9-]+/)"',
        "content": ("class", "entry-content"),
        "date": "meta",
        "title": "none",  # og:title is the company name; the body starts with the article title
        "drop_line_re": r"^\d{2}\.\d{2}\.\d{4}$",
    },
    "cek": {
        "provider": "cek", "region": "dnipropetrovsk", "name_uk": "ПрАТ ЦЕК (Центральна енергетична компанія)",
        "pages": lambda n: "https://cek.dp.ua/index.php/pres-tsentr/novyny-tovarystva.html" + (f"?start={(n - 1) * 10}" if n > 1 else ""),
        "link_re": r'href="(/index\.php/nashi-novyny/\d+-[a-z0-9-]+\.html)"',
        "content": ("class", "item-page"),
        "date": "text",
        "date_anchor": "Створено",
        "drop_line_re": r"^(Деталі|Створено:.*)$",
    },
    "prykarpattia": {
        "provider": "prykarpattiaoblenergo", "region": "ivano-frankivsk", "name_uk": "АТ Прикарпаттяобленерго",
        "pages": lambda n: {1: "https://oe.if.ua/uk/articles"}.get(n),
        "link_re": r'href="(/uk/articles/[0-9a-f]{24})"',
        "content": ("class", "article-container"),
        "date": "text",
        "date_anchor": "class='date'",
        "drop_line_re": r"^\d{1,2}\s+\S+\s+\d{4},\s+\d{1,2}:\d{2}$",
    },
    "dtek-grids": {
        "provider": "dtek", "region": "auto-dtek", "name_uk": "ДТЕК Мережі (прес-релізи)",
        "pages": lambda n: "https://grids.dtek.com/media-center/press/" + (f"page-{n}/" if n > 1 else ""),
        "link_re": r'href="(https://grids\.dtek\.com/media-center/press/(?!page-)[a-z0-9-]+/)"',
        "content": ("tag", "article"),
        "date": "jsonld",
    },
}

DTEK_REGION_HINTS = [
    ("kyiv-oblast", r"Київськ\w+\s+регіональн\w+\s+електромереж|Київщин"),
    ("kyiv-city", r"Київськ\w+\s+електромереж|(?<![\w-])(?:Київ|Києві|Києва)(?![\w-])|столиц"),
    ("dnipropetrovsk", r"Дніпровськ\w+\s+електромереж|Дніпропетровщин|Дніпр[оіа](?![\w-])"),
    ("odesa", r"Одеськ\w+\s+електромереж|Одещин|Одес[аіу](?![\w-])"),
    ("donetsk", r"Донецьк\w+\s+електромереж|Донеччин"),
]

BLOCK_TAGS = {"p", "div", "br", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "table", "section", "article", "blockquote"}
SKIP_TAGS = {"script", "style", "noscript", "svg", "form", "button", "iframe"}
SKIP_CLASS_TOKENS = ("tag-date", "ss-inline-share", "share", "page__arrows", "newsList", "similar", "breadcrumb", "img-landscape")
_VOID = {"br", "img", "hr", "meta", "link", "input", "source", "wbr", "area", "base", "col", "embed", "param", "track"}


class ContentParser(HTMLParser):
    def __init__(self, mode: str, token: str) -> None:
        super().__init__(convert_charrefs=True)
        self.mode, self.token = mode, token
        self.depth = 0
        self.in_depth = -1
        self.skip_depth = -1
        self.parts: list[str] = []
        self.title_parts: list[str] = []
        self.in_h1 = False
        self.h1_done = False
        self.has_img = False
        self.done = False

    def _match(self, tag: str, cls: str) -> bool:
        if self.mode == "tag":
            return tag == self.token
        return self.token in cls.split()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = a.get("class") or ""
        if tag == "h1" and not self.h1_done:
            self.in_h1 = True
        if tag in _VOID:
            if self.in_depth >= 0 and self.skip_depth < 0:
                if tag == "br":
                    self.parts.append("\n")
                elif tag == "img":
                    self.has_img = True
            return
        self.depth += 1
        if self.in_depth < 0 and not self.done and self._match(tag, cls):
            self.in_depth = self.depth
            return
        if self.in_depth >= 0 and self.skip_depth < 0:
            if tag in SKIP_TAGS or any(t in cls for t in SKIP_CLASS_TOKENS):
                self.skip_depth = self.depth
            elif tag in BLOCK_TAGS:
                self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag == "h1" and self.in_h1:
            self.in_h1 = False
            self.h1_done = True
        if tag in _VOID:
            return
        if self.skip_depth >= 0 and self.depth == self.skip_depth:
            self.skip_depth = -1
        elif self.in_depth >= 0 and tag in BLOCK_TAGS:
            self.parts.append("\n")
        if self.in_depth >= 0 and self.depth == self.in_depth:
            self.in_depth = -1
            self.done = True
        self.depth -= 1

    def handle_data(self, data):
        if self.in_h1:
            self.title_parts.append(data)
        if self.in_depth >= 0 and self.skip_depth < 0:
            self.parts.append(data)


def tidy(text: str) -> str:
    text = text.replace("\r", "").replace(" ", " ").replace("­", "")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.split("\n")]
    out = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", out).strip()


def page_title(html: str, h1_text: str) -> str:
    import html as htmllib

    m = re.search(r'<meta\s+property="og:title"\s+content="([^"]*)"', html)
    t = re.search(r"<title[^>]*>([^<]*)</title>", html, re.I)
    title = htmllib.unescape(m.group(1)) if m else (h1_text or (htmllib.unescape(t.group(1)) if t else ""))
    parts = re.split(r"\s+[⋆|–—]\s+", title)
    if len(parts) > 1 and re.search(r"обленерго|ДТЕК|АТ|ПрАТ", parts[-1]):
        title = " ".join(parts[:-1])
    return tidy(title)


def find_date(html: str, url: str, strategy: str, anchor: str | None = None) -> tuple[str | None, str]:
    def at_noon(y: int, m: int, d: int) -> str | None:
        try:
            return datetime(y, m, d, 12, 0, tzinfo=KYIV).isoformat(timespec="seconds")
        except ValueError:
            return None

    if strategy in ("meta", "jsonld"):
        m = (
            re.search(r'<meta[^>]+property="article:published_time"[^>]+content="([^"]+)"', html)
            or re.search(r'"datePublished"\s*:\s*"([^"]+)"', html)
            or re.search(r'<time[^>]*datetime="([^"]+)"[^>]*itemprop="datePublished"', html)
            or re.search(r'<time[^>]*itemprop="datePublished"[^>]*datetime="([^"]+)"', html)
        )
        if m:
            raw = m.group(1)
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=KYIV)
            return dt.astimezone(KYIV).isoformat(timespec="seconds"), "datetime"
    if strategy == "url_yymmdd":
        m = re.search(r"/(\d\d)/(\d\d)/(\d\d)/?$", url)
        if m:
            return at_noon(2000 + int(m.group(1)), int(m.group(2)), int(m.group(3))), "date"
    # Text date closest to the <h1>.
    h1 = html.find(anchor) if anchor else -1
    if h1 < 0:
        h1 = html.find("<h1")
    if h1 < 0:
        h1 = 0
    window_start = max(0, h1 - 2500)
    window = html[window_start:h1 + 2500]
    best = None
    for m in TEXT_DATE_RE.finditer(window):
        dist = abs(window_start + m.start() - h1)
        cand = at_noon(int(m.group(3)), MONTH_PREFIX[m.group(2).lower()[:3]], int(m.group(1)))
        if cand and (best is None or dist < best[0]):
            best = (dist, cand)
    if best:
        return best[1], "date"
    m = re.search(r"Опубліковано\s+(\d{2})\.(\d{2})\.(\d{4})", html)
    if m:
        return at_noon(int(m.group(3)), int(m.group(2)), int(m.group(1))), "date"
    return None, "none"


def dtek_region(text: str) -> str:
    best, best_n = "ukraine", 0
    for rid, pat in DTEK_REGION_HINTS:
        n = len(re.findall(pat, text))
        if n > best_n:
            best, best_n = rid, n
    return best


def known() -> tuple[set[str], dict[str, set[str]]]:
    urls: set[str] = set()
    hashes: dict[str, set[str]] = {}
    if OUT.exists():
        for line in OUT.open(encoding="utf-8"):
            if line.strip():
                r = json.loads(line)
                urls.add(r["source_url"])
                hashes.setdefault(r["channel"], set()).add(hashlib.sha1(r["text"].encode("utf-8")).hexdigest())
    return urls, hashes


def run_site(site_id: str, cfg: dict, args, urls_known: set[str], hashes: dict, stats: dict) -> None:
    fetcher = PoliteFetcher(verbose=False)
    since = datetime.fromisoformat(args.since).replace(tzinfo=KYIV)
    st = stats.setdefault(site_id, {"stored": 0, "old": 0, "no_date": 0, "empty": 0, "duplicates": 0,
                                    "blocked": 0, "errors": 0, "phones_masked": 0, "emails_masked": 0,
                                    "emoji_removed": 0, "stop_reason": None})
    seen_hash = hashes.setdefault(site_id, set())
    stored = 0  # stored this run
    consecutive_old = 0
    no_date_run = 0
    blocks = 0
    page_n = 0
    seen_links: set[str] = set()
    while True:
        page_n += 1
        list_url = cfg["pages"](page_n)
        if not list_url or page_n > args.max_pages:
            st["stop_reason"] = "no more list pages"
            break
        try:
            status, body, _ = fetcher.get(list_url, max_age=6 * 3600 if page_n == 1 else 24 * 3600)
        except SourceBlocked as exc:
            st["stop_reason"] = f"blocked list: {exc}"
            break
        except Exception as exc:
            st["stop_reason"] = f"error list: {exc}"
            break
        if status != 200:
            st["stop_reason"] = f"list http {status}"
            break
        html = decode_html(body)
        links = [urljoin(list_url, h) for h in re.findall(cfg["link_re"], html)]
        links = [u for u in dict.fromkeys(links) if u not in seen_links]
        if not links:
            st["stop_reason"] = "list without new links"
            break
        for url in links:
            seen_links.add(url)
            if url in urls_known:
                continue
            try:
                status, body, _ = fetcher.get(url)
            except SourceBlocked as exc:
                st["blocked"] += 1
                blocks += 1
                print(f"[{site_id}] blocked {url}: {exc}", flush=True)
                if blocks >= 3 or "429" in str(exc):
                    st["stop_reason"] = "blocked repeatedly"
                    return
                continue
            except Exception as exc:
                st["errors"] += 1
                print(f"[{site_id}] error {url}: {exc}", flush=True)
                continue
            if status != 200:
                st["errors"] += 1
                continue
            html_a = decode_html(body)
            published, precision = find_date(html_a, url, cfg["date"], cfg.get("date_anchor"))
            if not published:
                st["no_date"] += 1
                no_date_run += 1
                if no_date_run >= 5:
                    # The date extractor does not fit this site: stop instead of fetching more pages.
                    st["stop_reason"] = "5 articles in a row without a date"
                    return
                continue
            no_date_run = 0
            if datetime.fromisoformat(published) < since:
                st["old"] += 1
                consecutive_old += 1
                if consecutive_old >= 4:
                    st["stop_reason"] = f"reached {args.since}"
                    return
                continue
            consecutive_old = 0
            p = ContentParser(*cfg["content"])
            try:
                p.feed(html_a)
            except Exception:
                pass
            title = "" if cfg.get("title") == "none" else page_title(html_a, tidy("".join(p.title_parts)))
            body_text = tidy("".join(p.parts))
            if cfg.get("cut_at_re"):
                # Cut the body at the first line that starts a sidebar / news list.
                m_cut = re.search(cfg["cut_at_re"], body_text, re.M)
                if m_cut:
                    body_text = tidy(body_text[:m_cut.start()])
            if cfg.get("drop_line_re"):
                body_text = tidy("\n".join(ln for ln in body_text.split("\n") if not re.match(cfg["drop_line_re"], ln)))
            if title and title not in body_text[:400]:
                text = f"{title}\n\n{body_text}" if body_text else title
            else:
                text = body_text
            text, n_emoji = strip_emoji(text)
            text, n_phone, n_email = mask_private(text)
            if len(text) < 20:
                st["empty"] += 1
                continue
            digest = hashlib.sha1(text.encode("utf-8")).hexdigest()
            if digest in seen_hash:
                st["duplicates"] += 1
                continue
            seen_hash.add(digest)
            region = dtek_region(text) if cfg["region"] == "auto-dtek" else cfg["region"]
            slug = re.sub(r"[^A-Za-z0-9]+", "-", url.split("://", 1)[1].split("/", 1)[1]).strip("-")
            if len(slug) > 60:  # long slugs are cut, so add a short URL hash to keep ids unique
                slug = slug[:60].rstrip("-") + "-" + hashlib.sha1(url.encode("utf-8")).hexdigest()[:8]
            rec = {
                "id": f"web-{site_id}-{slug}",
                "source": "website",
                "source_url": url,
                "channel": site_id,
                "post_id": slug,
                "provider": cfg["provider"],
                "region": region,
                "published_at": published,
                "published_at_precision": precision,
                "text": text,
                "has_media": p.has_img,
                "is_forward": False,
                "collected_at": now_kyiv(),
            }
            with LOCK:
                with OUT.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                urls_known.add(url)
                st["stored"] += 1
                st["phones_masked"] += n_phone
                st["emails_masked"] += n_email
                st["emoji_removed"] += n_emoji
            stored += 1
            if st["stored"] >= args.max_items:
                st["stop_reason"] = f"max_items {args.max_items}"
                return
        print(f"[{site_id}] list page {page_n} done, stored total {st['stored']}", flush=True)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--sites", help="comma separated site ids: " + ",".join(SITES))
    ap.add_argument("--max-items", type=int, default=150)
    ap.add_argument("--max-pages", type=int, default=30)
    ap.add_argument("--since", default="2025-09-01")
    args = ap.parse_args()
    INTERIM.mkdir(parents=True, exist_ok=True)
    chosen = [s.strip() for s in args.sites.split(",")] if args.sites else list(SITES)
    urls_known, hashes = known()
    stats = json.loads(STATS.read_text(encoding="utf-8")) if STATS.exists() else {}
    threads = [
        threading.Thread(target=run_site, args=(sid, SITES[sid], args, urls_known, hashes, stats), daemon=True)
        for sid in chosen
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    STATS.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for sid in chosen:
        print(sid, stats.get(sid))


if __name__ == "__main__":
    main()
