"""DISABLED by team decision D-013 (DECISIONS.md, 2026-12-03): data of the uapowerguardkit/outage-data-ua
mirror was obtained by passing DTEK bot protection, so it is not used. Kept only for the record; do not run.
"""
"""DTEK schedules rendered by uapowerguardkit/outage-data-ua (MIT): image + JSON from the same commit.

The repo's CI fetches the DTEK pages, writes data/<region>.json and renders images/<region>/gpv-*.png from that
JSON in the same workflow run; JSON and images are committed together in one commit (.github/workflows/
scheduled.yml, job "commit-all"). These images are NOT official DTEK artwork: they are the project's own fixed
HTML template rendered to PNG (Playwright) and compressed with pngquant. They are still useful as a second
"grid" layout with exact labels.

History: a partial, shallow clone without blobs (commits and trees only) lives in
data/_cache/schedule_images/repos/outage-data-ua; create it with
    git clone --filter=blob:none --no-checkout --single-branch --branch main --shallow-since=2026-09-25 \
        https://github.com/uapowerguardkit/outage-data-ua.git data/_cache/schedule_images/repos/outage-data-ua
Nothing from the repo is executed. Git runs with GIT_NO_LAZY_FETCH=1 so it never downloads blobs; file contents
come from raw.githubusercontent.com/<owner>/<repo>/<commit>/<path> through the polite cached fetcher.

Pairing rule: a commit is used only if it changed BOTH data/<region>.json and the image versus its parent, i.e.
the image was rendered in that run from that JSON.

Selection: regions kyiv, kyiv-region, dnipro, odesa; schedule dates from --since every --every days (offset per
region so dates differ between regions); gpv-all-today.png from the last qualifying commit before 12:00 Kyiv on
that date and gpv-all-tomorrow.png from the last qualifying commit before 23:00 Kyiv on the previous day.

Usage: ml/.venv/Scripts/python.exe -I ml/datasets/schedule_images/scripts/fetch_dtek_repo.py
       [--since 2026-10-01] [--until 2026-12-03] [--every 6] [--delay 3.0] [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _polite import CACHE, KYIV, Blocked, Fetcher  # noqa: E402
from _d3common import RAW as RAW_DIR, Store, image_size  # noqa: E402

OWNER_REPO = "uapowerguardkit/outage-data-ua"
REPO_DIR = CACHE / "repos" / "outage-data-ua"
RAW = f"https://raw.githubusercontent.com/{OWNER_REPO}"
REGIONS = {  # repo region -> provider id
    "kyiv": "dtek-kyiv",
    "kyiv-region": "dtek-kyiv-oblast",
    "dnipro": "dtek-dnipropetrovsk",
    "odesa": "dtek-odesa",
}


def git(*args: str) -> str:
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    return subprocess.run(["git", "-C", str(REPO_DIR), *args], capture_output=True, text=True, env=env,
                          check=True).stdout


class History:
    """All first-parent commits in a range with the files each one changed (one local git call, trees only)."""

    def __init__(self, since_iso: str, until_iso: str) -> None:
        out = git("log", "--first-parent", "--name-only", "--format=@@%H %cI", f"--since={since_iso}",
                  f"--until={until_iso}", "--", "data", "images/*/gpv-all-today.png", "images/*/gpv-all-tomorrow.png")
        self.commits: list[tuple[str, datetime, set[str]]] = []  # newest first
        for block in out.split("@@")[1:]:
            lines = [x for x in block.splitlines() if x.strip()]
            sha, ts = lines[0].split()
            self.commits.append((sha, datetime.fromisoformat(ts), set(lines[1:])))
        # The oldest commit of a shallow clone has no parent here; its "changes" are not trustworthy.
        shallow = REPO_DIR / ".git" / "shallow"
        self.boundary = set(shallow.read_text().split()) if shallow.exists() else set()

    def pick(self, region: str, image: str, until_kyiv: datetime, window_h: int = 12) -> tuple[str, str] | None:
        need = {f"data/{region}.json", f"images/{region}/{image}"}
        since = until_kyiv - timedelta(hours=window_h)
        for sha, ts, files in self.commits:
            if ts > until_kyiv or sha in self.boundary:
                continue
            if ts < since:
                break
            if need <= files:
                return sha, ts.isoformat()
        return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="2026-10-01")
    ap.add_argument("--until", default=(date.today() + timedelta(days=1)).isoformat())
    ap.add_argument("--every", type=int, default=6)
    ap.add_argument("--regions", default=",".join(REGIONS))
    ap.add_argument("--delay", type=float, default=3.0)
    ap.add_argument("--max", type=int, default=120)
    ap.add_argument("--max-empty-per-region", type=int, default=1,
                    help="how many 'no data for this date' images (1325x395) to keep per region")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if not REPO_DIR.exists():
        print("clone missing:", REPO_DIR)
        return 1

    plan = []
    d0, d1 = date.fromisoformat(a.since), date.fromisoformat(a.until)
    for ri, region in enumerate(a.regions.split(",")):
        d = d0 + timedelta(days=ri * max(1, a.every // len(REGIONS)))
        while d <= d1:
            plan.append((region, d, "gpv-all-today.png",
                         datetime(d.year, d.month, d.day, 12, 0, tzinfo=KYIV)))
            prev = d - timedelta(days=1)
            plan.append((region, d, "gpv-all-tomorrow.png",
                         datetime(prev.year, prev.month, prev.day, 23, 0, tzinfo=KYIV)))
            d += timedelta(days=a.every)

    hist = History((datetime(d0.year, d0.month, d0.day, tzinfo=KYIV) - timedelta(days=2)).isoformat(),
                   (datetime(d1.year, d1.month, d1.day, tzinfo=KYIV) + timedelta(days=1)).isoformat())
    print(f"history: {len(hist.commits)} commits touching data/ or gpv-all images")
    f = Fetcher(delay=a.delay)
    store = Store()
    saved = dup = already = missing = 0
    empty_kept: dict[str, int] = {}  # count "no data" boxes already stored, so re-runs keep the same cap
    for side in RAW_DIR.glob("dtek-*/*.json"):
        sm = json.loads(side.read_text(encoding="utf-8"))
        if sm.get("height") == 395 and sm.get("repo_region"):
            empty_kept[sm["repo_region"]] = empty_kept.get(sm["repo_region"], 0) + 1
    for region, d, image, until in plan[: a.max]:
        key = f"dtek:{region}:{d.isoformat()}:{image}"
        if store.has_key(key):
            already += 1
            continue
        pc = hist.pick(region, image, until)
        if pc is None:
            print("no paired commit", region, d, image)
            missing += 1
            continue
        sha, ts = pc
        if a.dry_run:
            print("plan", region, d, image, sha[:10], ts)
            continue
        img_url = f"{RAW}/{sha}/images/{region}/{image}"
        json_url = f"{RAW}/{sha}/data/{region}.json"
        try:
            rj = f.get(json_url)
            ri_ = f.get(img_url)
        except Blocked as ex:
            print("blocked", ex)
            continue
        if rj.status != 200 or ri_.status != 200:
            print("HTTP", rj.status, ri_.status, sha)
            continue
        try:
            data = rj.json()
        except ValueError:
            print("bad json", json_url)
            continue
        w, h, _ = image_size(ri_.body)
        want = str(int(datetime(d.year, d.month, d.day, tzinfo=KYIV).timestamp()))
        if h != 395 and image == "gpv-all-tomorrow.png" and want not in ((data.get("fact") or {}).get("data") or {}):
            # seen 2026-10: without tomorrow's data the old template drew TODAY under the tomorrow file name
            print("skip tomorrow image without tomorrow data", region, d)
            continue
        if h == 395:  # "Помилка: відсутні дані на обрану дату" box: keep only a few as negative examples
            empty_kept[region] = empty_kept.get(region, 0) + 1
            if empty_kept[region] > a.max_empty_per_region:
                print("skip empty box", region, d, image)
                continue
        meta = {
            "source_url": img_url,
            "page_url": f"https://github.com/{OWNER_REPO}/blob/{sha}/images/{region}/{image}",
            "fetched_at": ri_.fetched_at,
            "published_at": datetime.fromisoformat(ts).astimezone(KYIV).isoformat(),
            "published_at_note": "git committer date of the commit",
            "via": f"{OWNER_REPO} (MIT)",
            "repo_commit": sha,
            "repo_region": region,
            "repo_image": image,
            "paired_json_url": json_url,
            "json_last_updated": data.get("lastUpdated"),
            "json_fact_update": (data.get("fact") or {}).get("update"),
            "json_fact_today": (data.get("fact") or {}).get("today"),
            "rendered_by": "outage-data-ua template (Playwright + pngquant), not official DTEK artwork",
        }
        path, status = store.store_image(REGIONS[region], d.isoformat(), ri_.body, meta, source_key=key)
        saved += status == "saved"
        dup += status == "dup-sha"
        print(status, path.name if path else "-", region, d, image, sha[:10])
    print(f"done: saved={saved} dup={dup} already={already} no_commit={missing} requests={f.requests_made}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
