"""Zakarpattiaoblenergo (provider zakarpattiaoblenergo, region zakarpattia): official schedule images.

Source: the "poweron" API behind https://outage.zakarpat.energy/schedule_queues (iframe on the official site):
  https://api-outage-zakarpat-energy.inneti.net/api/options?option_key=pw_gpv_image_today / ..._tomorrow
  https://api-outage-zakarpat-energy.inneti.net/api/media_objects?page=N   (all uploaded media, 30 per page)
robots.txt of the API host: Cloudflare content-signal preamble only, no directives (= allowed).
Note: zakarpat.energy itself lists ClaudeBot and many other bots under "Disallow: /"; this script never
requests zakarpat.energy, only the API host.

There is no archive with schedule dates and no machine-readable schedule on this API (blog_gpvs, city_gpvs are
empty), so: (a) the schedule date is printed only inside the image; file names use a rule on the upload time in Kyiv
(from 16:00 -> next day; "date_basis": "upload_time_rule", checked by eye on two images only); (b) no paired labels.

Usage: ml/.venv/Scripts/python.exe -I ml/datasets/schedule_images/scripts/fetch_zakarpattia.py
       [--since 2026-09-01] [--older-every 3] [--max 45] [--delay 3.0] [--dry-run]
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _polite import KYIV, Blocked, Fetcher  # noqa: E402
from _d3common import Store  # noqa: E402

API = "https://api-outage-zakarpat-energy.inneti.net"
PAGE_URL = "https://outage.zakarpat.energy/schedule_queues"
PROVIDER = "zakarpattiaoblenergo"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="2026-09-01", help="all GPV uploads on or after this date")
    ap.add_argument("--older-every", type=int, default=3, help="older uploads: keep every n-th")
    ap.add_argument("--max", type=int, default=45)
    ap.add_argument("--max-pages", type=int, default=10)
    ap.add_argument("--delay", type=float, default=3.0)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    f = Fetcher(delay=a.delay)

    known_date: dict[str, str] = {}  # schedule date is not available outside the image

    media: list[dict] = []
    for page in range(1, a.max_pages + 1):
        r = f.get(f"{API}/api/media_objects?page={page}")
        if r.status != 200:
            break
        d = r.json()
        for m in d.get("hydra:member", []):
            m["_list_url"] = r.url
            media.append(m)
        if "hydra:next" not in d.get("hydra:view", {}):
            break
    gpv = [m for m in media if "_GPV" in (m.get("filePath") or "")]
    gpv.sort(key=lambda m: m["id"], reverse=True)
    recent = [m for m in gpv if m["uploadTimestamp"][:10] >= a.since]
    older = [m for m in gpv if m["uploadTimestamp"][:10] < a.since][:: max(1, a.older_every)]
    picks = recent + older
    print(f"media={len(media)} gpv={len(gpv)} recent={len(recent)} older_picked={len(older)}")
    if a.dry_run:
        for m in picks[: a.max]:
            print(m["id"], m["uploadTimestamp"], m["contentUrl"], known_date.get(m["contentUrl"], ""))
        return 0

    store = Store()
    saved = dup = already = 0
    for m in picks[: a.max]:
        url = API + m["contentUrl"]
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
        up = datetime.fromisoformat(m["uploadTimestamp"]).astimezone(KYIV)
        # Rule checked by eye on 2 images (upload 20:48 and 21:28 Kyiv -> title date = next day): uploads from
        # 16:00 Kyiv on are for the next day, earlier uploads for the same day. Unverified for the rest.
        sched = known_date.get(m["contentUrl"]) or (up.date() + timedelta(days=1 if up.hour >= 16 else 0)).isoformat()
        meta = {
            "source_url": url,
            "page_url": PAGE_URL,
            "fetched_at": r.fetched_at,
            "published_at": up.isoformat(),
            "published_at_note": "media uploadTimestamp converted to Kyiv",
            "list_url": m["_list_url"],
            "media_id": m["id"],
            "date_basis": "upload_time_rule",
            "date_note": "schedule date is printed only in the image title; file name uses upload time in Kyiv "
                         "(>= 16:00 -> next day), not verified per image",
        }
        path, status = store.store_image(PROVIDER, sched, r.body, meta,
                                         source_key=f"zoe-media:{m['id']}")
        saved += status == "saved"
        dup += status == "dup-sha"
        print(status, path.name if path else "-", url)
    print(f"done: saved={saved} dup={dup} already={already} requests={f.requests_made}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
