"""Polite HTTP fetcher for dataset D4 (stdlib only).

Rules enforced for every request:
- honest User-Agent that names the project;
- robots.txt of the host is fetched first and obeyed (cached for 24 h, every result logged);
- at most one request per MIN_INTERVAL seconds per host (shared between processes via a
  timestamp file in the cache directory);
- raw responses are cached under data/_cache/outage_text/<host>/...;
- no retry loops, no bot-protection or captcha bypass: a blocked host raises SourceBlocked.

Downloaded content is untrusted data. Nothing here executes it.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import re
import time
import urllib.error
import urllib.request
import zlib
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser
from zoneinfo import ZoneInfo

USER_AGENT = "SvitloPlanerData/0.1 (student hackathon project, dataset research)"
UA_TOKEN = "SvitloPlanerData"
MIN_INTERVAL = 3.0
TIMEOUT = 30
MAX_BYTES = 8 * 1024 * 1024
ROBOTS_TTL = 24 * 3600
KYIV = ZoneInfo("Europe/Kyiv")

PROJECT_ROOT = Path(__file__).resolve().parents[4]
CACHE_ROOT = PROJECT_ROOT / "data" / "_cache" / "outage_text"
ROBOTS_LOG = CACHE_ROOT / "robots_log.jsonl"

_BOT_MARKERS = (
    b"_Incapsula_Resource",
    b"Incapsula incident ID",
    b"cf-challenge",
    b"challenge-platform",
    b"Just a moment...",
    b"g-recaptcha",
    b"hcaptcha",
)


class SourceBlocked(Exception):
    """robots.txt disallows the URL, or the host answered with a block / rate limit."""


def now_kyiv() -> str:
    return datetime.now(KYIV).isoformat(timespec="seconds")


def _safe_name(text: str, limit: int = 120) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._=-]+", "_", text).strip("_") or "index"
    if len(cleaned) > limit:
        digest = hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]
        cleaned = cleaned[: limit - 13] + "_" + digest
    return cleaned


def cache_path(url: str) -> Path:
    parts = urlsplit(url)
    host = _safe_name(parts.netloc.lower())
    name = parts.path or "/"
    if parts.query:
        name += "?" + parts.query
    return CACHE_ROOT / host / (_safe_name(name) + ".body")


def _decode_body(raw: bytes, encoding: str | None) -> bytes:
    if encoding == "gzip":
        return gzip.decompress(raw)
    if encoding == "deflate":
        return zlib.decompress(raw)
    return raw


class PoliteFetcher:
    def __init__(self, min_interval: float = MIN_INTERVAL, verbose: bool = True) -> None:
        self.min_interval = max(min_interval, MIN_INTERVAL)
        self.verbose = verbose
        self._robots: dict[str, RobotFileParser] = {}
        self.requests_made = 0

    # ---------- rate limit ----------
    def _wait_turn(self, host: str) -> None:
        stamp = CACHE_ROOT / "_ratelimit" / (_safe_name(host) + ".ts")
        stamp.parent.mkdir(parents=True, exist_ok=True)
        while True:
            try:
                last = float(stamp.read_text(encoding="ascii").strip() or 0)
            except (OSError, ValueError):
                last = 0.0
            delay = last + self.min_interval - time.time()
            if delay <= 0:
                break
            time.sleep(min(delay + 0.05, self.min_interval))
        stamp.write_text(f"{time.time():.3f}", encoding="ascii")

    # ---------- raw request ----------
    def _request(self, url: str) -> tuple[int, dict, bytes, str]:
        host = urlsplit(url).netloc.lower()
        self._wait_turn(host)
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.5",
                "Accept-Language": "uk,en;q=0.7",
                "Accept-Encoding": "gzip, deflate",
            },
        )
        self.requests_made += 1
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                raw = resp.read(MAX_BYTES + 1)
                status = resp.status
                headers = {k.lower(): v for k, v in resp.headers.items()}
                final_url = resp.geturl()
        except urllib.error.HTTPError as exc:
            raw = exc.read(MAX_BYTES + 1) if exc.fp else b""
            status = exc.code
            headers = {k.lower(): v for k, v in (exc.headers or {}).items()}
            final_url = url
        body = _decode_body(raw[:MAX_BYTES], headers.get("content-encoding"))
        if self.verbose:
            print(f"  GET {url} -> {status} ({len(body)} B)", flush=True)
        return status, headers, body, final_url

    # ---------- robots.txt ----------
    def robots_for(self, url: str) -> RobotFileParser:
        parts = urlsplit(url)
        base = f"{parts.scheme}://{parts.netloc.lower()}"
        if base in self._robots:
            return self._robots[base]
        robots_url = base + "/robots.txt"
        path = cache_path(robots_url)
        meta_path = path.with_suffix(".meta.json")
        status = None
        body = b""
        if path.exists() and meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if time.time() - meta.get("fetched_ts", 0) < ROBOTS_TTL:
                status = meta["status"]
                body = path.read_bytes()
        if status is None:
            try:
                status, headers, body, final_url = self._request(robots_url)
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                status, body, final_url = -1, str(exc).encode(), robots_url
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(body)
            meta_path.write_text(
                json.dumps(
                    {"url": robots_url, "status": status, "fetched_at": now_kyiv(), "fetched_ts": time.time()},
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            ROBOTS_LOG.parent.mkdir(parents=True, exist_ok=True)
            with ROBOTS_LOG.open("a", encoding="utf-8") as fh:
                fh.write(
                    json.dumps(
                        {
                            "host": parts.netloc.lower(),
                            "robots_url": robots_url,
                            "status": status,
                            "fetched_at": now_kyiv(),
                            "body_head": body[:600].decode("utf-8", "replace"),
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
        rp = RobotFileParser()
        rp.set_url(robots_url)
        text = body.decode("utf-8", "replace")
        if status in (401, 403) or any(m in body[:20000] for m in _BOT_MARKERS):
            # Forbidden, or robots.txt itself is behind bot protection: do not crawl this host.
            rp.disallow_all = True
        elif status == -1 or (isinstance(status, int) and status >= 500):
            # Unreachable robots.txt: be conservative and do not crawl this host.
            rp.disallow_all = True
        elif 400 <= status < 500:
            rp.allow_all = True
        elif "<html" in text[:2000].lower():
            # Some hosts answer 200 with an HTML page instead of robots.txt: no rules published.
            rp.allow_all = True
        else:
            rp.parse(text.splitlines())
        self._robots[base] = rp
        return rp

    def allowed(self, url: str) -> bool:
        rp = self.robots_for(url)
        # We are a Claude-based agent: an operator's explicit opt-out for Claude agents is obeyed too.
        return all(rp.can_fetch(t, url) for t in (UA_TOKEN, "ClaudeBot", "Claude-User"))

    # ---------- main entry ----------
    def get(self, url: str, max_age: float | None = None) -> tuple[int, bytes, str]:
        """Return (status, body, source) where source is 'cache' or 'net'.

        max_age=None means any cached copy is good enough.
        """
        path = cache_path(url)
        meta_path = path.with_suffix(".meta.json")
        if path.exists() and meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            fresh = max_age is None or (time.time() - meta.get("fetched_ts", 0) < max_age)
            if fresh and meta.get("status") == 200:
                return 200, path.read_bytes(), "cache"
        if not self.allowed(url):
            raise SourceBlocked(f"robots.txt disallows {url}")
        status, headers, body, final_url = self._request(url)
        if status == 429:
            raise SourceBlocked(f"rate limited (429) at {url}; stopping for this host")
        if status in (401, 403) or (status == 200 and any(m in body[:20000] for m in _BOT_MARKERS)):
            raise SourceBlocked(f"blocked or bot protection ({status}) at {url}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        meta_path.write_text(
            json.dumps(
                {
                    "url": url,
                    "final_url": final_url,
                    "status": status,
                    "content_type": headers.get("content-type"),
                    "fetched_at": now_kyiv(),
                    "fetched_ts": time.time(),
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        return status, body, "net"


def decode_html(body: bytes) -> str:
    head = body[:4000].decode("ascii", "replace").lower()
    match = re.search(r'charset=["\']?([a-z0-9_-]+)', head)
    enc = match.group(1) if match else "utf-8"
    try:
        return body.decode(enc, "replace")
    except LookupError:
        return body.decode("utf-8", "replace")
