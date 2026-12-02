"""Regions of Ukraine known to the server.

Ids follow docs/CONTRACTS.md: latin slug, lower case, hyphen. Kyiv city and Kyiv Oblast are
`kyiv-city` and `kyiv-oblast`; every other oblast is named by its centre or its own name.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Region:
    id: str
    name_uk: str
    name_en: str
    # False where Ukrainian operators publish no schedules (temporarily occupied territory).
    available: bool = True


# Kyiv first, then alphabetical order of the Ukrainian names.
REGIONS: list[Region] = [
    Region("kyiv-city", "м. Київ", "Kyiv city"),
    Region("vinnytsia", "Вінницька область", "Vinnytsia Oblast"),
    Region("volyn", "Волинська область", "Volyn Oblast"),
    Region("dnipropetrovsk", "Дніпропетровська область", "Dnipropetrovsk Oblast"),
    Region("donetsk", "Донецька область", "Donetsk Oblast"),
    Region("zhytomyr", "Житомирська область", "Zhytomyr Oblast"),
    Region("zakarpattia", "Закарпатська область", "Zakarpattia Oblast"),
    Region("zaporizhzhia", "Запорізька область", "Zaporizhzhia Oblast"),
    Region("ivano-frankivsk", "Івано-Франківська область", "Ivano-Frankivsk Oblast"),
    Region("kyiv-oblast", "Київська область", "Kyiv Oblast"),
    Region("kirovohrad", "Кіровоградська область", "Kirovohrad Oblast"),
    Region("luhansk", "Луганська область", "Luhansk Oblast"),
    Region("lviv", "Львівська область", "Lviv Oblast"),
    Region("mykolaiv", "Миколаївська область", "Mykolaiv Oblast"),
    Region("odesa", "Одеська область", "Odesa Oblast"),
    Region("poltava", "Полтавська область", "Poltava Oblast"),
    Region("rivne", "Рівненська область", "Rivne Oblast"),
    Region("sumy", "Сумська область", "Sumy Oblast"),
    Region("ternopil", "Тернопільська область", "Ternopil Oblast"),
    Region("kharkiv", "Харківська область", "Kharkiv Oblast"),
    Region("kherson", "Херсонська область", "Kherson Oblast"),
    Region("khmelnytskyi", "Хмельницька область", "Khmelnytskyi Oblast"),
    Region("cherkasy", "Черкаська область", "Cherkasy Oblast"),
    Region("chernivtsi", "Чернівецька область", "Chernivtsi Oblast"),
    Region("chernihiv", "Чернігівська область", "Chernihiv Oblast"),
    Region("crimea", "Автономна Республіка Крим", "Autonomous Republic of Crimea", available=False),
]

REGIONS_BY_ID: dict[str, Region] = {region.id: region for region in REGIONS}
