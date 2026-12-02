"""Odesa Oblast: DTEK Odesa Electric Networks via public MIT mirror (outage-data-ua).

The official page https://www.dtek-oem.com.ua/ua/shutdowns disallows automated fetching in
robots.txt; we respect robots.txt and read the open MIT-licensed JSON mirror instead.
"""

from __future__ import annotations

from server.parsers._dtek_mirror import DtekMirrorParser
from server.parsers.base import SourceInfo

INFO = SourceInfo(
    source_id="odesa_dtek",
    region="odesa",
    provider="dtek-odesa",
    provider_name_uk="ДТЕК Одеські електромережі",
    provider_name_en="DTEK Odesa Electric Networks",
    url="https://raw.githubusercontent.com/uapowerguardkit/outage-data-ua/main/data/odesa.json",
    public_url="https://www.dtek-oem.com.ua/ua/shutdowns",
    label_uk="ДТЕК Одеські електромережі (дзеркало outage-data-ua)",
    label_en="DTEK Odesa Electric Networks (outage-data-ua mirror)",
    poll_minutes=10,
)

parser = DtekMirrorParser(INFO)
