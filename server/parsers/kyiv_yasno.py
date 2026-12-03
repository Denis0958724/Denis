"""Kyiv city: DTEK Kyiv Electric Networks, data from the public YASNO JSON (region 25, DSO 902)."""

from __future__ import annotations

from server.parsers._yasno import YASNO_URL, YasnoPlannedParser
from server.parsers.base import SourceInfo

INFO = SourceInfo(
    source_id="kyiv_yasno",
    region="kyiv-city",
    provider="dtek-kyiv",
    provider_name_uk="ДТЕК Київські електромережі",
    provider_name_en="DTEK Kyiv Electric Networks",
    url=YASNO_URL.format(region=25, dso=902),
    public_url="https://www.dtek-kem.com.ua/ua/shutdowns",
    label_uk="ДТЕК Київські електромережі, дані YASNO",
    label_en="DTEK Kyiv Electric Networks, YASNO data",
    poll_minutes=10,
    default_queues=tuple(f"{i}.1" for i in range(1, 61)),
)

parser = YasnoPlannedParser(INFO)
