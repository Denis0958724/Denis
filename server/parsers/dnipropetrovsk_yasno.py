"""Dnipropetrovsk Oblast: two distribution operators from the public YASNO JSON (region 3, DSO 301 and 303)."""

from __future__ import annotations

from server.parsers._yasno import YASNO_URL, YasnoPlannedParser
from server.parsers.base import SourceInfo

DNEM_INFO = SourceInfo(
    source_id="dnipropetrovsk_yasno_dnem",
    region="dnipropetrovsk",
    provider="dtek-dnipropetrovsk",
    provider_name_uk="ДТЕК Дніпровські електромережі",
    provider_name_en="DTEK Dnipro Electric Networks",
    url=YASNO_URL.format(region=3, dso=301),
    public_url="https://www.dtek-dnem.com.ua/ua/shutdowns",
    label_uk="ДТЕК Дніпровські електромережі, дані YASNO",
    label_en="DTEK Dnipro Electric Networks, YASNO data",
    poll_minutes=10,
    default_queues=tuple(f"{i}.1" for i in range(1, 19)),
)

CEK_INFO = SourceInfo(
    source_id="dnipropetrovsk_yasno_cek",
    region="dnipropetrovsk",
    provider="cek-dnipropetrovsk",
    provider_name_uk="ЦЕК",
    provider_name_en="CEK",
    url=YASNO_URL.format(region=3, dso=303),
    public_url="https://cek.dp.ua/",
    label_uk="ЦЕК, дані YASNO",
    label_en="CEK, YASNO data",
    poll_minutes=10,
)

dnem_parser = YasnoPlannedParser(DNEM_INFO)
cek_parser = YasnoPlannedParser(CEK_INFO)
