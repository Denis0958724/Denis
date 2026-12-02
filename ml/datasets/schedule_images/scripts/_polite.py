"""Polite, cached HTTP access for the D3 schedule-image research set (stdlib only).

Rules enforced for every request:
- honest User-Agent that names the project;
- robots.txt of the host is fetched first (cached) and obeyed; a 401/403 on robots.txt means disallow all;
- at most one request every `delay` seconds per host (default 3.0), also across processes
  (last request time is kept in data/_cache/schedule_images/_hostlast/<host>);
- every response body is cached on disk under data/_cache/schedule_images/<host>/...; a cached URL is
  never requested again unless refresh=True;
- no retries in a loop, no login, no captcha or limit bypass.

Module use:
    from _polite import Fetcher
    f = Fetcher(delay=3.0)
    res = f.get(url)            # -> Response(url, status, content_type, body, fetched_at, from_cache, cache_path)

CLI probe (prints status, type, size and the start of the body as text):
    ml/.venv/Scripts/python.exe -I ml/datasets/schedule_images/scripts/_polite.py URL [--refresh] [--max 3000]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[4]
CACHE = ROOT / "data" / "_cache" / "schedule_images"
UA = "SvitloPlanerData/0.1 (student hackathon project, dataset research)"
KYIV = ZoneInfo("Europe/Kyiv")


def now_kyiv() -> str:
    return datetime.now(KYIV).isoformat(timespec="seconds")


class Blocked(Exception):
    """robots.txt disallows the URL."""


class Robots:
    """robots.txt matcher with Google semantics (urllib.robotparser ignores `*` and `$`).

    The group for our product token wins over `*`; inside a group the longest matching rule wins and
    Allow wins a tie. An empty Disallow allows everything.
    """

    TOKEN = "svitloplanerdata"
    # We are a Claude-based agent: an operator's explicit opt-out for Claude agents is obeyed too.
    ALL_TOKENS = ("svitloplanerdata", "claudebot", "claude-user")

    def __init__(self, text: str, token: str = "svitloplanerdata") -> None:
        self.TOKEN = token
        groups: list[tuple[list[str], list[tuple[str, str]]]] = []
        agents: list[str] = []
        rules: list[tuple[str, str]] = []
        last_was_agent = False
        for raw in text.splitlines():
            line = raw.split("#", 1)[0].strip()
            if ":" not in line:
                continue
            key, val = line.split(":", 1)
            key, val = key.strip().lower(), val.strip()
            if key == "user-agent":
                if not last_was_agent and (agents or rules):
                    groups.append((agents, rules))
                    agents, rules = [], []
                agents.append(val.lower())
                last_was_agent = True
            elif key in ("allow", "disallow"):
                rules.append((key, val))
                last_was_agent = False
            else:
                last_was_agent = False
        if agents or rules:
            groups.append((agents, rules))
        mine = [r for a, r in groups if any(x != "*" and x in self.TOKEN for x in a)]
        star = [r for a, r in groups if "*" in a]
        chosen = mine or star
        self.rules = [rule for g in chosen for rule in g]

    @staticmethod
    def _match(pattern: str, path: str) -> bool:
        anchored = pattern.endswith("$")
        if anchored:
            pattern = pattern[:-1]
        rx = "^" + ".*".join(re.escape(part) for part in pattern.split("*")) + ("$" if anchored else "")
        return re.match(rx, path) is not None

    def can_fetch(self, url: str) -> bool:
        p = urlsplit(url)
        path = (p.path or "/") + (("?" + p.query) if p.query else "")
        best_len, allowed = -1, True
        for kind, pat in self.rules:
            if kind == "disallow" and pat == "":
                continue
            if self._match(pat, path):
                ln = len(pat)
                if ln > best_len or (ln == best_len and kind == "allow"):
                    best_len, allowed = ln, kind == "allow"
        return allowed


@dataclass
class Response:
    url: str
    status: int
    content_type: str
    body: bytes
    fetched_at: str
    from_cache: bool
    cache_path: Path
    final_url: str = ""

    def text(self) -> str:
        m = re.search(r"charset=([\w-]+)", self.content_type or "")
        enc = m.group(1) if m else "utf-8"
        try:
            return self.body.decode(enc, errors="replace")
        except LookupError:
            return self.body.decode("utf-8", errors="replace")

    def json(self):
        return json.loads(self.body.decode("utf-8-sig"))


def cache_path_for(url: str) -> Path:
    p = urlsplit(url)
    host = p.netloc.replace(":", "_")
    tail = (p.path or "/") + (("?" + p.query) if p.query else "")
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", tail).strip("_")[:100] or "root"
    h = hashlib.sha1(url.encode("utf-8")).hexdigest()[:10]
    return CACHE / host / f"{safe}__{h}"


class Fetcher:
    def __init__(self, delay: float = 3.0, timeout: float = 40.0, log=None) -> None:
        self.delay = max(3.0, float(delay))
        self.timeout = timeout
        self._robots: dict[str, Robots | None] = {}
        self.robots_status: dict[str, str] = {}
        self.log = log or (lambda msg: print(msg, file=sys.stderr))
        self.requests_made = 0

    # ---------- rate limit ----------
    def _wait(self, host: str) -> None:
        f = CACHE / "_hostlast" / host.replace(":", "_")
        try:
            last = float(f.read_text())
        except (OSError, ValueError):
            last = 0.0
        pause = self.delay - (time.time() - last)
        if pause > 0:
            time.sleep(pause)

    def _mark(self, host: str) -> None:
        f = CACHE / "_hostlast" / host.replace(":", "_")
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(repr(time.time()))

    def _raw_get(self, url: str, accept: str | None = None) -> tuple[int, str, bytes, str]:
        host = urlsplit(url).netloc
        self._wait(host)
        headers = {"User-Agent": UA, "Accept-Language": "uk,en;q=0.8"}
        if accept:
            headers["Accept"] = accept
        req = urllib.request.Request(url, headers=headers)
        self.requests_made += 1
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                body = r.read()
                status, ctype, final = r.status, r.headers.get("Content-Type", ""), r.geturl()
        except urllib.error.HTTPError as e:
            body = e.read() if hasattr(e, "read") else b""
            status, ctype, final = e.code, (e.headers.get("Content-Type", "") if e.headers else ""), url
        finally:
            self._mark(host)
        return status, ctype, body, final

    # ---------- robots ----------
    def robots(self, scheme: str, host: str) -> Robots | None:
        if host in self._robots:
            return self._robots[host]
        url = f"{scheme}://{host}/robots.txt"
        cp = CACHE / "_robots" / (host.replace(":", "_") + ".txt")
        meta = cp.with_suffix(".json")
        if cp.exists() and meta.exists():
            m = json.loads(meta.read_text(encoding="utf-8"))
            status, body = m["status"], cp.read_bytes()
        else:
            try:
                status, _ct, body, _f = self._raw_get(url)
            except Exception as e:  # network error: treat as unknown, do not fetch
                self.log(f"robots error {host}: {e}")
                status, body = -1, b""
            cp.parent.mkdir(parents=True, exist_ok=True)
            cp.write_bytes(body)
            meta.write_text(json.dumps({"url": url, "status": status, "fetched_at": now_kyiv()}), encoding="utf-8")
        parser: Robots | None
        if status == 200:
            parser = Robots(body.decode("utf-8", errors="replace"))
            parser.others = [Robots(body.decode("utf-8", errors="replace"), t) for t in Robots.ALL_TOKENS[1:]]
            self.robots_status[host] = "200"
        elif status in (401, 403):
            parser = Robots("User-agent: *\nDisallow: /")
            self.robots_status[host] = f"{status} (treated as disallow all)"
        elif status == -1:
            parser = Robots("User-agent: *\nDisallow: /")
            self.robots_status[host] = "unreachable (treated as disallow all)"
        else:
            parser = None  # 404 and similar: no restrictions
            self.robots_status[host] = f"{status} (no robots.txt, allow)"
        self._robots[host] = parser
        return parser

    def allowed(self, url: str) -> bool:
        p = urlsplit(url)
        rp = self.robots(p.scheme, p.netloc)
        if rp is None:
            return True
        return rp.can_fetch(url) and all(o.can_fetch(url) for o in getattr(rp, "others", []))

    # ---------- cached GET ----------
    def get(self, url: str, refresh: bool = False, accept: str | None = None) -> Response:
        cp = cache_path_for(url)
        meta_p = cp.with_name(cp.name + ".meta.json")
        if not refresh and cp.exists() and meta_p.exists():
            m = json.loads(meta_p.read_text(encoding="utf-8"))
            return Response(url, m["status"], m.get("content_type", ""), cp.read_bytes(), m["fetched_at"], True, cp,
                            m.get("final_url", url))
        if not self.allowed(url):
            raise Blocked(f"robots.txt disallows {url}")
        status, ctype, body, final = self._raw_get(url, accept)
        fetched = now_kyiv()
        cp.parent.mkdir(parents=True, exist_ok=True)
        cp.write_bytes(body)
        meta_p.write_text(json.dumps({"url": url, "final_url": final, "status": status, "content_type": ctype,
                                      "fetched_at": fetched, "size": len(body)}, ensure_ascii=False), encoding="utf-8")
        self.log(f"GET {status} {len(body):>8} {url}")
        return Response(url, status, ctype, body, fetched, False, cp, final)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--max", type=int, default=3000)
    ap.add_argument("--delay", type=float, default=3.0)
    a = ap.parse_args()
    f = Fetcher(delay=a.delay)
    try:
        r = f.get(a.url, refresh=a.refresh)
    except Blocked as e:
        print("BLOCKED", e, "robots:", f.robots_status)
        return 2
    print(f"status={r.status} type={r.content_type} size={len(r.body)} cache={r.from_cache} path={r.cache_path}")
    print("robots:", f.robots_status)
    if a.max > 0 and (r.content_type.startswith("text") or "json" in r.content_type or "xml" in r.content_type
                      or not r.content_type):
        sys.stdout.reconfigure(encoding="utf-8")
        print(r.text()[: a.max])
    return 0


if __name__ == "__main__":
    sys.exit(main())
