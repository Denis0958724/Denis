"""Builds app/src/api/regions.fallback.json: the region list the app uses without a server.

Run from the project root with the server environment:
    server\\.venv\\Scripts\\python.exe app/scripts/build-regions-fallback.py

Regions and providers come from the server's /v1/regions; queues are taken from the newest
fixture of each registered parser, so the list matches what the parsers really produce.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402

from server.main import app  # noqa: E402
from server.parsers import ALL_PARSERS  # noqa: E402

FIXTURES = ROOT / "server" / "tests" / "fixtures"
OUT = ROOT / "app" / "src" / "api" / "regions.fallback.json"


def queue_key(q: str) -> tuple[int, ...]:
    return tuple(int(p) if p.isdigit() else 0 for p in q.split("."))


def queues_from_fixtures() -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for parser in ALL_PARSERS:
        info = parser.info
        folder = FIXTURES / info.region
        if not folder.is_dir():
            continue
        best: set[str] = set()
        for url_method in ("urls",):
            urls_fn = getattr(parser, url_method, None)
            if callable(urls_fn):
                try:
                    for u in urls_fn() or []:
                        q = parse_qs(urlparse(u).query).get("queue")
                        if q:
                            best.update(q)
                except Exception:  # noqa: BLE001
                    pass
        for path in sorted(folder.iterdir()):
            if not path.is_file() or path.suffix not in {".json", ".html", ".htm", ".xml", ".txt"}:
                continue
            raw = path.read_bytes()
            try:
                days = parser.parse(raw, datetime.now(timezone.utc))
            except Exception:  # noqa: BLE001 - fixtures of other sources in the same folder
                continue
            queues = {d.queue for d in days if d.provider == info.provider}
            best |= queues
        if best:
            found[info.provider] = sorted(best, key=queue_key)
    return found


def main() -> None:
    with TestClient(app) as client:
        data = client.get("/v1/regions").json()
    queues = queues_from_fixtures()
    for region in data["regions"]:
        for provider in region["providers"]:
            if not provider["queues"]:
                provider["queues"] = queues.get(provider["id"], [])
            provider["updated_at"] = None
        region["queues"] = region["providers"][0]["queues"] if region["providers"] else []
    data["updated_at"] = None
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(data['regions'])} regions -> {OUT}")
    for region in data["regions"]:
        if region["providers"]:
            print(region["id"], [(p["id"], len(p["queues"])) for p in region["providers"]])


if __name__ == "__main__":
    main()
