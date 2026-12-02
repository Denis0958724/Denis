"""Fills a separate SQLite file with schedules from server/tests/fixtures, for testing the app
against a local server without touching live sources.

    server\\.venv\\Scripts\\python.exe app/scripts/dev-seed-server.py <db-path>
    $env:SVITLO_DB = '<db-path>'; server\\.venv\\Scripts\\python.exe -m server.cli serve --port 8000

Fixtures of each parser are ingested in file name order, so the Kyiv pair (emergency, then the
schedule) produces a real "schedule changed" event.
"""

from __future__ import annotations

import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from server.ingest import ingest  # noqa: E402
from server.parsers import ALL_PARSERS  # noqa: E402
from server.storage import Storage  # noqa: E402

FIXTURES = ROOT / "server" / "tests" / "fixtures"
STAMP = re.compile(r"(\d{8})_(\d{4})")


def fetched_at_of(path: Path) -> datetime:
    m = STAMP.search(path.name)
    if not m:
        return datetime.now(timezone.utc)
    # Fixture names carry Kyiv wall time; December is UTC+2.
    local = datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M")
    return local.replace(tzinfo=timezone.utc) - (datetime(2000, 1, 1, 2) - datetime(2000, 1, 1, 0))


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: dev-seed-server.py <db-path>")
    storage = Storage(sys.argv[1])
    try:
        for parser in ALL_PARSERS:
            folder = FIXTURES / parser.info.region
            for path in sorted(folder.glob("*.json")):
                try:
                    count, events = ingest(parser, path.read_bytes(), fetched_at_of(path), storage)
                except Exception as exc:  # noqa: BLE001 - other sources' fixtures share the folder
                    print(f"skip {path.name}: {exc.__class__.__name__}")
                    continue
                print(f"{parser.info.source_id} <- {path.name}: {count} days, {len(events)} events")
    finally:
        storage.close()


if __name__ == "__main__":
    main()
