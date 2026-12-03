"""Registry of schedule sources.

To add a region: create `server/parsers/<region>_<source>.py` with a SourceInfo and a parser
object, put raw examples into `server/tests/fixtures/<region>/`, add tests, list the parser here.
A parser is listed here only after review (see server/README.md, "Как добавить источник").

Not listed on purpose: kyiv_oblast_dtek and odesa_dtek. They read a third-party mirror of
DTEK sites; see server/SOURCES.md, "Сторонние зеркала данных ДТЕК".
"""

from __future__ import annotations

from server.parsers import (
    cherkasy_oblenergo,
    chernivtsi_cv,
    dnipropetrovsk_yasno,
    ivano_frankivsk_oe,
    kharkiv_rss,
    khmelnytskyi_hoe,
    kyiv_yasno,
    lviv_loe,
    mykolaiv_mk,
    rivne_roe,
    zaporizhzhia_zoe,
)
from server.parsers.base import ParseError, SourceInfo, SourceParser

ALL_PARSERS: list[SourceParser] = [
    kyiv_yasno.parser,
    dnipropetrovsk_yasno.dnem_parser,
    dnipropetrovsk_yasno.cek_parser,
    kharkiv_rss.parser,
    lviv_loe.parser,
    zaporizhzhia_zoe.parser,
    mykolaiv_mk.parser,
    rivne_roe.parser,
    chernivtsi_cv.parser,
    khmelnytskyi_hoe.parser,
    cherkasy_oblenergo.parser,
    ivano_frankivsk_oe.parser,
]

PARSERS_BY_ID: dict[str, SourceParser] = {parser.info.source_id: parser for parser in ALL_PARSERS}

if len(PARSERS_BY_ID) != len(ALL_PARSERS):
    raise RuntimeError("duplicate source_id in server.parsers.ALL_PARSERS")


def parsers_for_region(region: str) -> list[SourceParser]:
    return [parser for parser in ALL_PARSERS if parser.info.region == region]


__all__ = ["ALL_PARSERS", "PARSERS_BY_ID", "ParseError", "SourceInfo", "SourceParser", "parsers_for_region"]
