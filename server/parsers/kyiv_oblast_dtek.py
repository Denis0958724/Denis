"""Kyiv Oblast: DTEK Kyiv Regional Electric Networks via public MIT mirror (outage-data-ua).

The official page https://www.dtek-krem.com.ua/ua/shutdowns is behind Imperva bot protection;
we do not bypass it and read the open MIT-licensed JSON mirror instead.
"""

from __future__ import annotations

from server.parsers._dtek_mirror import DtekMirrorParser
from server.parsers.base import SourceInfo

INFO = SourceInfo(
    source_id="kyiv_oblast_dtek",
    region="kyiv-oblast",
    provider="dtek-kyiv-oblast",
    provider_name_uk="ДТЕК Київські регіональні електромережі",
    provider_name_en="DTEK Kyiv Regional Electric Networks",
    url="https://raw.githubusercontent.com/uapowerguardkit/outage-data-ua/main/data/kyiv-region.json",
    public_url="https://www.dtek-krem.com.ua/ua/shutdowns",
    label_uk="ДТЕК Київські регіональні електромережі (дзеркало outage-data-ua)",
    label_en="DTEK Kyiv Regional Electric Networks (outage-data-ua mirror)",
    poll_minutes=10,
)

parser = DtekMirrorParser(INFO)
