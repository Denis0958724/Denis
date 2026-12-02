"""Exports real schedules for the client planner tests (T-011).

Runs the saved raw answers in server/tests/fixtures through the same parsers the server uses
and writes the normalized days (docs/CONTRACTS.md section 1) to
app/src/planner/testing/real/<name>.json. The planner tests then work on exactly the data the
app would receive, without a TypeScript copy of the parsers.

Run from the project root after a parser or a fixture changes:

    server/.venv/Scripts/python.exe -m server.tests.export_planner_fixtures

The file name does not start with test_, so pytest does not collect it.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from server.parsers import dnipropetrovsk_yasno, kyiv_yasno, lviv_loe
from server.parsers.base import SourceParser
from server.tests.helpers import FIXTURES, kyiv

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "app" / "src" / "planner" / "testing" / "real"

# name, parser, fixture, the moment the fixture was fetched (Kyiv time, from the file name)
SOURCES: list[tuple[str, SourceParser, str, datetime]] = [
    (
        "kyiv-city_yasno_20261202_2342",
        kyiv_yasno.parser,
        "kyiv-city/kyiv_yasno_20261202_2342.json",
        kyiv(2026, 12, 2, 23, 42),
    ),
    (
        "kyiv-city_yasno_20261202_2327_emergency",
        kyiv_yasno.parser,
        "kyiv-city/kyiv_yasno_20261202_2327_emergency_reconstructed.json",
        kyiv(2026, 12, 2, 23, 27),
    ),
    (
        "dnipropetrovsk_yasno_dnem_20261202_2342",
        dnipropetrovsk_yasno.dnem_parser,
        "dnipropetrovsk/dnipropetrovsk_yasno_dnem_20261202_2342.json",
        kyiv(2026, 12, 2, 23, 42),
    ),
    (
        "dnipropetrovsk_yasno_cek_20261202_2342",
        dnipropetrovsk_yasno.cek_parser,
        "dnipropetrovsk/dnipropetrovsk_yasno_cek_20261202_2342.json",
        kyiv(2026, 12, 2, 23, 42),
    ),
    # The DTEK mirror (kyiv_oblast_dtek, odesa_dtek) is not used, D-013, so it is not exported.
    ("lviv_loe_20261202", lviv_loe.parser, "lviv/loe_menus_20261202.json", kyiv(2026, 12, 2, 23, 40)),
]


def export() -> list[Path]:
    OUT.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for name, parser, fixture, fetched_at in SOURCES:
        raw = (FIXTURES / fixture).read_bytes()
        days = parser.parse(raw, fetched_at)
        compact = {"ensure_ascii": False, "separators": (",", ":")}
        # One day per line: small files and readable diffs when a parser changes.
        lines = [
            "{",
            f' "source_id": {json.dumps(parser.info.source_id)},',
            f' "fixture": {json.dumps(f"server/tests/fixtures/{fixture}")},',
            f' "fetched_at": {json.dumps(fetched_at.isoformat())},',
            ' "days": [',
            ",\n".join(
                "  " + json.dumps(day.model_dump(mode="json", exclude={"source_updated_at"}), **compact) for day in days
            ),
            " ]",
            "}",
        ]
        path = OUT / f"{name}.json"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        written.append(path)
    return written


if __name__ == "__main__":
    for path in export():
        print(path.relative_to(ROOT).as_posix())
