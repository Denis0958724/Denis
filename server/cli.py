"""Small command line for local work. Run from the project root:

    server\\.venv\\Scripts\\python.exe -m server.cli sources
    server\\.venv\\Scripts\\python.exe -m server.cli poll kyiv_yasno
    server\\.venv\\Scripts\\python.exe -m server.cli poll --all
    server\\.venv\\Scripts\\python.exe -m server.cli fixture kyiv_yasno
    server\\.venv\\Scripts\\python.exe -m server.cli openapi docs/openapi.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path

from server.config import KYIV_TZ, SERVER_DIR, get_settings
from server.diff import describe_change
from server.http_client import PoliteFetcher
from server.ingest import poll_source
from server.parsers import ALL_PARSERS, PARSERS_BY_ID
from server.storage import Storage

FIXTURES_DIR = SERVER_DIR / "tests" / "fixtures"


def _pick(source_ids: list[str], use_all: bool) -> list:
    if use_all:
        return list(ALL_PARSERS)
    unknown = [source_id for source_id in source_ids if source_id not in PARSERS_BY_ID]
    if unknown:
        raise SystemExit(f"unknown source: {', '.join(unknown)}. Known: {', '.join(PARSERS_BY_ID)}")
    return [PARSERS_BY_ID[source_id] for source_id in source_ids]


async def _poll(source_ids: list[str], use_all: bool) -> int:
    settings = get_settings()
    storage = Storage(settings.db_path)
    fetcher = PoliteFetcher(settings)
    today = datetime.now(KYIV_TZ).date()
    failed = 0
    try:
        for parser in _pick(source_ids, use_all):
            result = await poll_source(parser, fetcher, storage)
            if not result.ok:
                failed += 1
                print(f"{result.source_id}: FAILED {result.error}")
                continue
            print(f"{result.source_id}: ok, {result.schedules} schedules, {len(result.events)} changes")
            for event in result.events[:10]:
                print("  " + describe_change(event, today, "uk").body)
            if len(result.events) > 10:
                print(f"  ... and {len(result.events) - 10} more")
    finally:
        await fetcher.aclose()
        storage.close()
    return 1 if failed else 0


async def _fixture(source_id: str) -> int:
    """Save the current raw answer of a source as a test fixture."""
    settings = get_settings()
    parser = _pick([source_id], False)[0]
    fetcher = PoliteFetcher(settings)
    try:
        fetched = await fetcher.get(parser.info.url)
    finally:
        await fetcher.aclose()
    stamp = fetched.fetched_at.strftime("%Y%m%d_%H%M")
    suffix = ".json" if fetched.content.lstrip()[:1] in (b"{", b"[") else ".html"
    target_dir = FIXTURES_DIR / parser.info.region
    target_dir.mkdir(parents=True, exist_ok=True)
    path = target_dir / f"{source_id}_{stamp}{suffix}"
    path.write_bytes(fetched.content)
    print(f"saved {path.relative_to(SERVER_DIR.parent)} ({len(fetched.content)} bytes, HTTP {fetched.status})")
    return 0


def _openapi(target: str) -> int:
    from server.main import create_app

    schema = create_app().openapi()
    path = Path(target)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(schema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="server.cli")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("sources", help="list known sources")
    poll = commands.add_parser("poll", help="fetch sources once and store the result")
    poll.add_argument("source_ids", nargs="*")
    poll.add_argument("--all", action="store_true")
    fixture = commands.add_parser("fixture", help="save the raw answer of a source into tests/fixtures")
    fixture.add_argument("source_id")
    openapi = commands.add_parser("openapi", help="write the OpenAPI document to a file")
    openapi.add_argument("target")

    args = parser.parse_args(argv)
    if args.command == "sources":
        for item in ALL_PARSERS:
            print(f"{item.info.source_id}\t{item.info.region}\t{item.info.provider}\t{item.info.url}")
        return 0
    if args.command == "poll":
        if not args.source_ids and not args.all:
            raise SystemExit("give source ids or --all")
        return asyncio.run(_poll(args.source_ids, args.all))
    if args.command == "fixture":
        return asyncio.run(_fixture(args.source_id))
    if args.command == "openapi":
        return _openapi(args.target)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
