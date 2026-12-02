"""Discover and verify official Telegram channels of Ukrainian power utilities.

Usage (from the project root):
  ml/.venv/Scripts/python.exe -I ml/datasets/outage_text/scripts/verify_channels.py --discover URL [URL ...]
      Fetch the pages politely and list every Telegram link found on them.
  ml/.venv/Scripts/python.exe -I ml/datasets/outage_text/scripts/verify_channels.py
      Re-check channels.json: every channel's proof_url must contain a link to t.me/<channel>.
      Writes proof_ok / proof_checked_at back into channels.json.

Pages are untrusted data: they are only parsed for links, never executed.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from polite import PoliteFetcher, SourceBlocked, decode_html, now_kyiv  # noqa: E402

CHANNELS_JSON = Path(__file__).resolve().parents[1] / "channels.json"
TG_RE = re.compile(r"(?:https?:)?//(?:www\.)?(?:t\.me|telegram\.me|telegram\.dog)/(?:s/)?([A-Za-z0-9_+]{3,64})", re.I)


class LinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._href = dict(attrs).get("href") or ""
            self._text = []
        elif tag == "title":
            self._in_title = True

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            self.links.append((self._href, " ".join("".join(self._text).split())))
            self._href = None
        elif tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)
        if self._in_title:
            self.title += data


def telegram_links(html: str) -> list[tuple[str, str, str]]:
    """Return (username, href, anchor text) for every Telegram link (a-tags and raw text)."""
    parser = LinkParser()
    try:
        parser.feed(html)
    except Exception:  # malformed markup: fall back to regex only
        pass
    found: dict[str, tuple[str, str, str]] = {}
    for href, text in parser.links:
        m = TG_RE.search(href or "")
        if m:
            found.setdefault(m.group(1).lower(), (m.group(1), href, text))
    for m in TG_RE.finditer(html):
        found.setdefault(m.group(1).lower(), (m.group(1), m.group(0), ""))
    return sorted(found.values(), key=lambda x: x[0].lower())


def page_title(html: str) -> str:
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    return " ".join(m.group(1).split())[:150] if m else ""


def discover(urls: list[str]) -> None:
    fetcher = PoliteFetcher()
    for url in urls:
        print(f"== {url}")
        try:
            status, body, src = fetcher.get(url)
        except SourceBlocked as exc:
            print(f"   BLOCKED: {exc}")
            continue
        except Exception as exc:  # network errors are reported, not retried
            print(f"   ERROR: {type(exc).__name__}: {exc}")
            continue
        html = decode_html(body)
        print(f"   status={status} src={src} title={page_title(html)!r}")
        for user, href, text in telegram_links(html):
            print(f"   TG {user:32s} href={href[:90]} text={text[:50]!r}")


CRAWL_KEYWORDS = (
    "контакт", "contact", "зв'яз", "звʼяз", "соцмереж", "social", "медіа", "media", "прес", "press",
    "новин", "news", "про компанію", "about", "telegram", "телеграм", "споживач",
)


def crawl(start_urls: list[str], max_pages: int) -> None:
    """Depth-1 crawl: from each start page follow same-host links whose text/URL looks like
    contacts / news / media pages and list Telegram links found there."""
    from urllib.parse import urljoin, urlsplit

    fetcher = PoliteFetcher()
    for start in start_urls:
        print(f"## crawl {start}")
        try:
            status, body, _ = fetcher.get(start)
        except Exception as exc:
            print(f"   ERROR: {exc}")
            continue
        html = decode_html(body)
        parser = LinkParser()
        try:
            parser.feed(html)
        except Exception:
            pass
        host = urlsplit(start).netloc.lower()
        picked: list[str] = []
        for href, text in parser.links:
            if not href or href.startswith(("mailto:", "tel:", "javascript:", "#")):
                continue
            url = urljoin(start, href).split("#")[0]
            if urlsplit(url).netloc.lower() != host or url in picked or url.rstrip("/") == start.rstrip("/"):
                continue
            hay = (text + " " + url).lower()
            if any(k in hay for k in CRAWL_KEYWORDS):
                picked.append(url)
        for url in picked[:max_pages]:
            try:
                status, body, src = fetcher.get(url)
            except Exception as exc:
                print(f"   {url} ERROR: {exc}")
                continue
            links = telegram_links(decode_html(body))
            print(f"   {url} status={status} tg={[u for u, _, _ in links]}")


def verify() -> int:
    data = json.loads(CHANNELS_JSON.read_text(encoding="utf-8"))
    fetcher = PoliteFetcher()
    bad = 0
    for ch in data["channels"]:
        url = ch["proof_url"]
        try:
            status, body, _ = fetcher.get(url)
            users = {u.lower() for u, _, _ in telegram_links(decode_html(body))}
            ok = status == 200 and ch["telegram"].lower() in users
        except Exception as exc:
            print(f"   ERROR {ch['provider']}: {exc}")
            ok = False
        ch["proof_ok"] = ok
        ch["proof_checked_at"] = now_kyiv()
        bad += 0 if ok else 1
        print(f"{'OK ' if ok else 'BAD'} {ch['provider']:24s} @{ch['telegram']:28s} {url}")
    CHANNELS_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return bad


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--discover", nargs="+", metavar="URL")
    ap.add_argument("--crawl", nargs="+", metavar="URL")
    ap.add_argument("--max-pages", type=int, default=6)
    args = ap.parse_args()
    if args.discover:
        discover(args.discover)
    elif args.crawl:
        crawl(args.crawl, args.max_pages)
    else:
        sys.exit(1 if verify() else 0)


if __name__ == "__main__":
    main()
