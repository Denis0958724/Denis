"""Small polite client for the Wikimedia Commons Action API and upload.wikimedia.org (stdlib only).

Rules implemented here (see report / docstring of wm_collect.py):
- one request at a time, at least `delay` seconds (default 3 s) between ANY two requests, all hosts together;
- if a request took more than 1 s to serve, wait at least 5 s before the next one (Wikimedia Robot policy);
- maxlag=5 on every API call, honour Retry-After on maxlag / 429 / 503;
- descriptive User-Agent, no login, no cookies, no personal data in requests;
- every API response is cached under data/_cache/commons/api/ (keyed by sha1 of the sorted parameters),
  so re-runs do not hit the network for the same queries;
- robots.txt: upload./thumb.wikimedia.org robots.txt is checked for every download URL. commons.wikimedia.org
  robots.txt has `Disallow: /w/` aimed at crawlers of dynamic pages; access to /w/api.php is done under the
  separate "Action API rules" of the Wikimedia Robot policy (concurrency 1, < 5 req/s, batching), which we
  satisfy with large margin. Crawling of /wiki/ HTML pages is not done at all.

Downloaded files are treated as untrusted data: they are only written to disk, never executed or imported.
"""
from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
CACHE_DIR = ROOT / "data" / "_cache" / "commons"
API_CACHE = CACHE_DIR / "api"
# Team decision D-012: project name + contact link (no personal data).
UA = "SvitloPlanerData/0.1 (student hackathon project for Arbiter Hacks V1; https://arbiter-hacks-v1.devpost.com/)"
API = "https://commons.wikimedia.org/w/api.php"
UPLOAD_HOST = "upload.wikimedia.org"
# The API now returns thumbnail URLs on thumb.wikimedia.org (same path scheme as upload.wikimedia.org/.../thumb/).
# thumb.wikimedia.org/robots.txt serves the Commons main page (no robots rules), so it is treated as allow-all.
THUMB_HOST = "thumb.wikimedia.org"
MEDIA_HOSTS = (UPLOAD_HOST, THUMB_HOST)
API_PATH_ALLOWED_BY_POLICY = "/w/api.php"


class RateLimited(RuntimeError):
    """The server asked for a long back-off; stop now and resume later."""


class Client:
    def __init__(self, delay: float = 3.0, use_cache: bool = True, log=print, max_wait_s: float = 120.0):
        self.delay = max(3.0, float(delay))
        self.max_wait_s = max_wait_s
        self.n_429_in_row = 0
        self.host_delay: dict[str, float] = {}  # optional larger per-host gaps (never below `delay`)
        self.use_cache = use_cache
        self.log = log
        self._next_ok: dict[str, float] = {}
        self._next_any = 0.0
        self._slow: dict[str, float] = {}
        self.n_api_net = 0
        self.n_api_cached = 0
        self.n_downloads = 0
        self._robots: dict[str, urllib.robotparser.RobotFileParser] = {}
        API_CACHE.mkdir(parents=True, exist_ok=True)

    # ---------------------------------------------------------------- rate limiting
    def _wait(self, host: str) -> None:
        # per-host gap (may be longer after 429/maxlag) AND a global gap of `delay` seconds between any two
        # requests, whatever the host (team decision D-012: strictly sequential, at most 1 request per 3 s).
        t = max(self._next_ok.get(host, 0.0), self._next_any)
        now = time.monotonic()
        if t > now:
            time.sleep(t - now)

    def _mark(self, host: str, took: float, extra: float = 0.0) -> None:
        # adaptive slow-down: after a 429/maxlag the base gap for this host grows (up to 10 s)
        # and then slowly returns to `delay` after successful requests.
        slow = self._slow.get(host, 0.0)
        if extra > 0:
            slow = min(7.0, slow + 1.5)
        else:
            slow = max(0.0, slow - 0.1)
        self._slow[host] = slow
        gap = max(self.delay, self.host_delay.get(host, 0.0)) + slow
        if took > 1.0:
            gap = max(gap, 5.0)
        gap = max(gap, extra)
        now = time.monotonic()
        self._next_ok[host] = now + gap
        self._next_any = max(self._next_any, now + self.delay)

    def _open(self, url: str, timeout: float = 90.0):
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
        return urllib.request.urlopen(req, timeout=timeout)

    # ---------------------------------------------------------------- robots
    def robots(self, host: str) -> urllib.robotparser.RobotFileParser:
        if host in self._robots:
            return self._robots[host]
        path = CACHE_DIR / f"robots_{host}.txt"
        if not path.exists():
            self._wait(host)
            t0 = time.monotonic()
            with self._open(f"https://{host}/robots.txt", timeout=60) as r:
                data = r.read()
            self._mark(host, time.monotonic() - t0)
            path.write_bytes(data)
        rp = urllib.robotparser.RobotFileParser()
        rp.parse(path.read_text(encoding="utf-8", errors="replace").splitlines())
        self._robots[host] = rp
        return rp

    def allowed(self, url: str) -> bool:
        u = urllib.parse.urlsplit(url)
        if u.netloc == "commons.wikimedia.org" and u.path == API_PATH_ALLOWED_BY_POLICY:
            return True  # Action API, see module docstring
        rp = self.robots(u.netloc)
        # We are a Claude-based agent: an operator's explicit opt-out for Claude agents is obeyed too.
        return all(rp.can_fetch(t, url) for t in (UA, "ClaudeBot", "Claude-User"))

    # ---------------------------------------------------------------- API
    @staticmethod
    def _key(params: dict) -> str:
        items = sorted((str(k), str(v)) for k, v in params.items())
        return hashlib.sha1(urllib.parse.urlencode(items).encode("utf-8")).hexdigest()

    def api(self, params: dict) -> dict:
        p = {"action": "query", "format": "json", "formatversion": "2", "maxlag": "5"}
        p.update({k: v for k, v in params.items() if v is not None})
        key = self._key(p)
        cpath = API_CACHE / key[:2] / f"{key}.json"
        if self.use_cache and cpath.exists():
            self.n_api_cached += 1
            return json.loads(cpath.read_text(encoding="utf-8"))
        url = API + "?" + urllib.parse.urlencode(p)
        assert self.allowed(url)
        host = "commons.wikimedia.org"
        for attempt in range(8):
            self._wait(host)
            t0 = time.monotonic()
            retry_after = 0.0
            try:
                with self._open(url) as r:
                    raw = r.read()
                    ra = r.headers.get("Retry-After")
                took = time.monotonic() - t0
                data = json.loads(raw.decode("utf-8"))
                err = data.get("error") if isinstance(data, dict) else None
                if err and err.get("code") == "maxlag":
                    retry_after = float(ra or 5) + 1
                    self.log(f"  maxlag, waiting {retry_after:.0f}s")
                    self._mark(host, took, retry_after)
                    continue
                if err:
                    raise RuntimeError(f"API error {err.get('code')}: {err.get('info')}")
                self._mark(host, took)
                self.n_api_net += 1
                cpath.parent.mkdir(parents=True, exist_ok=True)
                tmp = cpath.with_suffix(".part")
                tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                tmp.replace(cpath)
                return data
            except urllib.error.HTTPError as e:
                took = time.monotonic() - t0
                if e.code in (429, 500, 502, 503, 504):
                    retry_after = float(e.headers.get("Retry-After") or 0) or 30.0 * (attempt + 1)
                    self.log(f"  HTTP {e.code} from API, waiting {retry_after:.0f}s")
                    self._mark(host, took, retry_after)
                    continue
                raise
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                took = time.monotonic() - t0
                self.log(f"  network error {e!r}, retry")
                self._mark(host, took, 20.0 * (attempt + 1))
                continue
        raise RuntimeError(f"API request failed after retries: {url}")

    def query_all(self, params: dict, cont_limit: int = 1000):
        """Iterate over API pages following `continue`. Yields each response."""
        cont: dict = {}
        for _ in range(cont_limit):
            q = dict(params)
            q.update(cont)
            data = self.api(q)
            yield data
            if "continue" not in data:
                return
            cont = data["continue"]

    # ---------------------------------------------------------------- downloads
    def download(self, url: str, dest: Path, max_bytes: int = 15_000_000) -> int:
        """Download one file. Raises RateLimited when the host asks us to back off for long
        (Retry-After > max_wait_s) or keeps answering 429, so the caller can stop and resume later."""
        u = urllib.parse.urlsplit(url)
        if u.scheme != "https" or u.netloc not in MEDIA_HOSTS:
            raise ValueError(f"refusing to download from unexpected host: {url}")
        if not self.allowed(url):
            raise PermissionError(f"robots.txt disallows {url}")
        host = u.netloc
        for attempt in range(4):
            self._wait(host)
            t0 = time.monotonic()
            try:
                with self._open(url, timeout=120) as r:
                    data = r.read(max_bytes + 1)
                took = time.monotonic() - t0
                if len(data) > max_bytes:
                    raise ValueError("file too large")
                self._mark(host, took)
                self.n_429_in_row = 0
                dest.parent.mkdir(parents=True, exist_ok=True)
                tmp = dest.with_name(dest.name + ".part")
                tmp.write_bytes(data)
                tmp.replace(dest)
                self.n_downloads += 1
                return len(data)
            except urllib.error.HTTPError as e:
                took = time.monotonic() - t0
                if e.code in (429, 500, 502, 503, 504):
                    retry_after = float(e.headers.get("Retry-After") or 0) or 30.0 * (attempt + 1)
                    self._mark(host, took, retry_after)
                    if e.code == 429:
                        self.n_429_in_row = getattr(self, "n_429_in_row", 0) + 1
                        if retry_after > self.max_wait_s or self.n_429_in_row >= 4:
                            raise RateLimited(f"upload host rate limit: Retry-After {retry_after:.0f}s, "
                                              f"{self.n_429_in_row} x 429 in a row")
                    self.log(f"  HTTP {e.code} from upload, waiting {retry_after:.0f}s")
                    continue
                self._mark(host, took)
                raise
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                took = time.monotonic() - t0
                self.log(f"  network error {e!r}, retry")
                self._mark(host, took, 20.0 * (attempt + 1))
                continue
        raise RuntimeError(f"download failed after retries: {url}")
