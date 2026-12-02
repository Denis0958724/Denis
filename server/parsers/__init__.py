"""Registry of schedule sources.

To add a region: create `server/parsers/<region>_<source>.py` with a SourceInfo and a parser
object, put raw examples into `server/tests/fixtures/<region>/`, add tests, list the parser here.
"""

from __future__ import annotations

from server.parsers import dnipropetrovsk_yasno, kyiv_yasno
from server.parsers.base import ParseError, SourceInfo, SourceParser

ALL_PARSERS: list[SourceParser] = [
    kyiv_yasno.parser,
    dnipropetrovsk_yasno.dnem_parser,
    dnipropetrovsk_yasno.cek_parser,
]

PARSERS_BY_ID: dict[str, SourceParser] = {parser.info.source_id: parser for parser in ALL_PARSERS}

if len(PARSERS_BY_ID) != len(ALL_PARSERS):
    raise RuntimeError("duplicate source_id in server.parsers.ALL_PARSERS")


def parsers_for_region(region: str) -> list[SourceParser]:
    return [parser for parser in ALL_PARSERS if parser.info.region == region]


__all__ = ["ALL_PARSERS", "PARSERS_BY_ID", "ParseError", "SourceInfo", "SourceParser", "parsers_for_region"]
