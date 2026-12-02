"""Volynoblenergo (provider volynoblenergo, region volyn): official archive of schedule images.

Source: https://api-voe-poweron.inneti.net/api/archive_gpv_graphs?page=N (API Platform, hydra JSON, 30 per page;
robots.txt has only a Cloudflare content-signal preamble without any directive = allowed).
Each item: dateGraph (schedule date), dateCreate, imageUrl.contentUrl (same file as imageMobileUrl).
No machine-readable version of the schedule exists on this API (actual_gpv_graphs, blog_gpvs, city_gpvs are
empty; checked 2026-12-02), so these images get no paired labels.

Selection: per schedule date the last version, plus the first version on every --first-every-th date.

Usage: ml/.venv/Scripts/python.exe -I ml/datasets/schedule_images/scripts/fetch_voe.py [--since 2026-10-01]
       [--max 60] [--delay 3.0] [--dry-run]
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _polite import KYIV, Blocked, Fetcher  # noqa: E402
from _d3common import Store  # noqa: E402

API = "https://api-voe-poweron.inneti.net"
PAGE_URL = "https://voe-poweron.inneti.net/schedule_queues"
PROVIDER = "volynoblenergo"


def list_items(f: Fetcher, since: str, max_pages: int) -> list[dict]:
    items: list[dict] = []
    for page in range(1, max_pages + 1):
        url = f"{API}/api/archive_gpv_graphs?page={page}&{quote('dateGraph[after]')}={since}"
        r = f.get(url)
        if r.status != 200:
            print("list HTTP", r.status, url)
            break
        d = r.json()
        members = d.get("hydra:member", [])
        for m in members:
            m["_list_url"] = url
        items.extend(members)
        if not members or "hydra:next" not in d.get("hydra:view", {}):
            break
    return items


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="2026-10-01")
    ap.add_argument("--max", type=int, default=60)
    ap.add_argument("--max-pages", type=int, default=30)
    ap.add_argument("--first-every", type=int, default=3)
    ap.add_argument("--until", default="2099-12-31")
    ap.add_argument("--date-every", type=int, default=1, help="keep every n-th schedule date (thinning old archives)")
    ap.add_argument("--delay", type=float, default=3.0)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    f = Fetcher(delay=a.delay)
    items = list_items(f, a.since, a.max_pages)
    by_date: dict[str, list[dict]] = {}
    for m in items:
        by_date.setdefault(m["dateGraph"][:10], []).append(m)
    picks = []
    dates = [d for d in sorted(by_date) if d <= a.until][::max(1, a.date_every)]
    for k, d in enumerate(dates):
        vers = sorted(by_date[d], key=lambda m: m["id"])
        picks.append((d, vers[-1], "last", len(vers)))
        if a.first_every and k % a.first_every == 0 and len(vers) > 1:
            picks.append((d, vers[0], "first", len(vers)))
    print(f"items={len(items)} dates={len(by_date)} picks={len(picks)} "
          f"({min(by_date) if by_date else '-'} .. {max(by_date) if by_date else '-'})")
    if a.dry_run:
        return 0
    store = Store()
    saved = dup = already = 0
    for d, m, which, nvers in picks[: a.max]:
        url = API + m["imageUrl"]["contentUrl"]
        if store.has_url(url):
            already += 1
            continue
        try:
            r = f.get(url)
        except Blocked as ex:
            print("blocked", ex)
            continue
        if r.status != 200:
            print("HTTP", r.status, url)
            continue
        up = m["imageUrl"].get("uploadTimestamp")
        published = datetime.fromisoformat(up).astimezone(KYIV).isoformat() if up else None
        meta = {
            "source_url": url,
            "page_url": PAGE_URL,
            "fetched_at": r.fetched_at,
            "published_at": published,
            "published_at_note": "media uploadTimestamp (UTC in API) converted to Kyiv; API dateCreate is Kyiv wall time "
                                 "mislabelled +00:00",
            "list_url": m["_list_url"],
            "archive_item_id": m["id"],
            "date_create_raw": m.get("dateCreate"),
            "date_graph_raw": m.get("dateGraph"),
            "version_pick": which,
            "versions_that_day": nvers,
        }
        path, status = store.store_image(PROVIDER, d, r.body, meta, source_key=f"voe:{m['id']}")
        saved += status == "saved"
        dup += status == "dup-sha"
        print(status, path.name if path else "-", url)
    print(f"done: saved={saved} dup={dup} already={already} requests={f.requests_made}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
