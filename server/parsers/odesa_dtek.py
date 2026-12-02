"""Odesa Oblast: DTEK Odesa Electric Networks via public MIT mirror (outage-data-ua).

DISABLED BY DECISION D-013 (DECISIONS.md): intentionally NOT registered in server.parsers.ALL_PARSERS.
Official https://www.dtek-oem.com.ua/ua/shutdowns disallows automated access in robots.txt; Odesa stays
on manual queue selection and schedule photo recognition.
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
