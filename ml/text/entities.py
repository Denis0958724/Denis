"""Deterministic Ukrainian entity extractor for utility outage messages (Model 4 / T-027).

Extracts:
- QUEUE: subqueues ("1.1", "6.2"), group numbers ("10"), ranges ("1-3"), Roman queues ("II" -> "2").
  Excludes queue volume counts ("від 1 до 3 черг", "в обсязі 2,5 черги").
- START / END: outage time intervals normalized to HH:MM (end-of-day midnight as "24:00").
  Skips power-on schedules ("графік заживлення") and status timestamps ("станом на 06:00").
- REGION: normalized to server/regions.py slugs (kyiv-city, kyiv-oblast, dnipropetrovsk, ...).
- PLACE: cities, settlements, hromadas, and districts.
- DATE_REF: explicit and relative Ukrainian dates normalized to YYYY-MM-DD when reference date is given.

Pure Python stdlib (no torch/sklearn dependency) so both ml/ and server/ can run it directly.
"""

from __future__ import annotations

import contextlib
import re
from dataclasses import dataclass
from datetime import date, timedelta

FLAGS = re.IGNORECASE | re.UNICODE
AP = r"['’ʼ`]"

UK_MONTHS: dict[str, int] = {
    "січня": 1,
    "лютого": 2,
    "березня": 3,
    "квітня": 4,
    "травня": 5,
    "червня": 6,
    "липня": 7,
    "серпня": 8,
    "вересня": 9,
    "жовтня": 10,
    "листопада": 11,
    "грудня": 12,
}
_MONTH_ALT = "|".join(UK_MONTHS)

# Time interval patterns (hours + minutes or explicit "з HH до HH год").
_TIME = r"(?:[01]?\d|2[0-4])[:.][0-5]\d"
_DASH = r"\s*(?:-|–|—|−|до|по)\s*"
_RANGE_RES = (
    re.compile(r"(?<![\d:.])з\s+(" + _TIME + r")\s+(?:год\.?\s+)?до\s+(" + _TIME + r")(?![\d])", FLAGS),
    re.compile(r"(?<![\d:.])(" + _TIME + r")" + _DASH + r"(" + _TIME + r")(?![\d])", FLAGS),
    re.compile(r"(?<![\d:.])з\s+(\d{1,2})\s+до\s+(\d{1,2})\s*(?:год\w*)(?![\d])", FLAGS),
)
_QUEUE_LINE_HEAD = re.compile(
    r"(?im)^[^\S\n]*[-\u2022*]?[^\S\n]*(?:(?:під)?(?:черга|група)[^\S\n]*\d{1,2}(?:\.\d)?|(?:VI|IV|V|I{1,3})[^\S\n]+(?:під)?(?:черга|група))[^\S\n]*[:\-\u2013\u2014][^\n]*$"
)
_HOUR_RANGE = re.compile(r"(?<![\d:.])([01]?\d|2[0-4])\s*[-\u2013\u2014]\s*([01]?\d|2[0-4])(?![\d:.])")
_POWER_ON_SCHEDULE_RE = re.compile(r"графік\w*\s+заживлення", FLAGS)
_GOP_LINE_RE = re.compile(r"(?:графік\w*\s+обмеження\s+(?:споживання\s+)?(?:електричної\s+)?потужності|\bгоп\b)", FLAGS)
_GPV_LINE_RE = re.compile(r"(?:графік\w*\s+погодинних\s+відключень|\bгпв\b)", FLAGS)

# Queue patterns (excludes counts like "в обсязі 2 черг", "від 1 до 3 черг").
_QNUM = r"(?:[1-5]\d|60|[1-9])(?:\.[1-4])?"
_QITEM = _QNUM + r"(?:\s*(?:-|–|—)\s*" + _QNUM + r")?"
_Q_AFTER = re.compile(
    r"(?<![\w])(?:під)?(?:черг\w*|груп\w*)\s*(?:№\s*)?"
    r"(" + _QITEM + r"(?:\s*(?:,|та|і|й)\s*" + _QITEM + r")*)(?![\d.]\d|\d|:\d)",
    FLAGS,
)
_Q_BEFORE = re.compile(
    r"(?<![\w.,:])(" + _QITEM + r")(?:\s*-?\s*(?:а|я|тя|ша|га|та|ої|ій))?\s+"
    r"(?:під)?(?:черга|черзі|чергу|чергою|група|групі|групу)(?!\w)",
    FLAGS,
)
_Q_ORD_BEFORE = re.compile(
    r"(?<![\w.,:])(" + _QNUM + r")\s*-?\s*(?:а|я|тя|ша|га|та|ої|ій)\s+(?:під)?(?:черг\w*|груп\w*)",
    FLAGS,
)
_Q_PREP = re.compile(
    r"(?<![\w])(?:для|у|в|по)\s+(" + _QITEM + r")\s+(?:під)?(?:черги|групи)(?!\w)",
    FLAGS,
)
_ROMAN = {"I": "1", "II": "2", "III": "3", "IV": "4", "V": "5", "VI": "6"}
_Q_ROMAN = re.compile(
    r"(?<![\w])(VI|IV|V|I{1,3})\s*(?:-?\s*(?:а|я|тя|ша|га))?\s+(?:під)?(?:черг\w*|груп\w*)(?!\w)",
    re.UNICODE,
)
_Q_LINE = re.compile(
    r"(?m)^[\s\-•*·>]*(?:(?:під)?черга\s*)?((?:[1-5]\d|60|[1-9])\.[1-4])"
    r"(?=\.?\s*(?:[:)\-–—]|черг|підчерг)|\s+\d{1,2}[:.]\d{2})",
    FLAGS,
)
_Q_SLASH = re.compile(r"(?<![\w\d])(?:під)?черг\w*\s+([1-6])/([12])(?![\d/])", FLAGS)
_Q_ITEM_SPLIT = re.compile(_QITEM)
_VOLUME_PREFIX_RE = re.compile(r"(?:обсяз\w*|обсяг\w*|від\s+\d+(?:[.,]\d+)?\s+до|одночасно)\s+$", FLAGS)

# Date patterns.
_DATE_NUM = re.compile(r"(?<![\d.:])(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2})(?![\d])")
_DATE_NUM_SHORT = re.compile(r"(?<![\w])(?:на|з|до|від|за|по)\s+(\d{1,2})\.(\d{1,2})(?![\d.:])", FLAGS)
_DATE_WORD = re.compile(r"(?<!\d)(\d{1,2})\s+(" + _MONTH_ALT + r")(?:\s+(\d{4})(?:\s*р(?:оку|\.)?)?)?", FLAGS)
_DATE_REL = re.compile(r"(?<![\w])(сьогодні|завтра|післязавтра|вчора|сьогоднішн\w+|завтрашн\w+)(?![\w])", FLAGS)
_REL_DAYS = {"сьогодні": 0, "завтра": 1, "післязавтра": 2, "вчора": -1}

# Region stems -> server/regions.py IDs.
_REGION_ADJ: dict[str, str] = {
    "вінницьк": "vinnytsia",
    "волинськ": "volyn",
    "дніпропетровськ": "dnipropetrovsk",
    "донецьк": "donetsk",
    "житомирськ": "zhytomyr",
    "закарпатськ": "zakarpattia",
    "запорізьк": "zaporizhzhia",
    "івано-франківськ": "ivano-frankivsk",
    "київськ": "kyiv-oblast",
    "кіровоградськ": "kirovohrad",
    "луганськ": "luhansk",
    "львівськ": "lviv",
    "миколаївськ": "mykolaiv",
    "одеськ": "odesa",
    "полтавськ": "poltava",
    "рівненськ": "rivne",
    "сумськ": "sumy",
    "тернопільськ": "ternopil",
    "харківськ": "kharkiv",
    "херсонськ": "kherson",
    "хмельницьк": "khmelnytskyi",
    "черкаськ": "cherkasy",
    "чернівецьк": "chernivtsi",
    "чернігівськ": "chernihiv",
}
_REGION_SHCHYNA: dict[str, str] = {
    "вінниччин": "vinnytsia",
    "волин": "volyn",
    "дніпропетровщин": "dnipropetrovsk",
    "донеччин": "donetsk",
    "житомирщин": "zhytomyr",
    "закарпатт": "zakarpattia",
    "прикарпатт": "ivano-frankivsk",
    "івано-франківщин": "ivano-frankivsk",
    "київщин": "kyiv-oblast",
    "кіровоградщин": "kirovohrad",
    "луганщин": "luhansk",
    "львівщин": "lviv",
    "миколаївщин": "mykolaiv",
    "одещин": "odesa",
    "полтавщин": "poltava",
    "рівненщин": "rivne",
    "сумщин": "sumy",
    "тернопільщин": "ternopil",
    "харківщин": "kharkiv",
    "херсонщин": "kherson",
    "хмельниччин": "khmelnytskyi",
    "черкащин": "cherkasy",
    "буковин": "chernivtsi",
    "чернігівщин": "chernihiv",
}
_ADJ_ALT = "|".join(sorted(_REGION_ADJ, key=len, reverse=True))
_REGION_LIST = re.compile(
    r"(?<![\w-])((?:(?:"
    + _ADJ_ALT
    + r")\w*(?:\s*,\s*|\s+(?:та|і|й)\s+))*(?:"
    + _ADJ_ALT
    + r")\w*)\s+(?:област\w*|обл\.)",
    FLAGS,
)
_REGION_ADJ_TOKEN = re.compile(r"(?<![\w-])(" + _ADJ_ALT + r")\w*", FLAGS)
_REGION_SHCH = re.compile(
    r"(?<![\w-])(" + "|".join(sorted(_REGION_SHCHYNA, key=len, reverse=True)) + r")\w{0,3}(?![\w-])",
    FLAGS,
)
_KYIV_CITY = re.compile(r"(?<![\w-])(?:м\.\s*)?(?:Київ|Києва|Києві|Києву|Києвом|столиц[яіюею]+)(?![\w-])", FLAGS)

# Major Ukrainian cities (case-sensitive to avoid matching common words like lowercase "суми").
_CITIES: dict[str, str] = {
    "Харків": "Харків|Харкова|Харкові|Харкову|Харковом",
    "Одеса": "Одеса|Одеси|Одесі|Одесу|Одесою",
    "Дніпро": "Дніпро|Дніпра|Дніпрі|Дніпру|Дніпром|ДНІПРО",
    "Львів": "Львів|Львова|Львові|Львову|Львовом",
    "Запоріжжя": "Запоріжжя|Запоріжжі|Запоріжжям|Запоріжжю",
    "Миколаїв": "Миколаїв|Миколаєва|Миколаєві|Миколаєву|Миколаєвом",
    "Херсон": "Херсон|Херсона|Херсоні|Херсону|Херсоном",
    "Полтава": "Полтава|Полтави|Полтаві|Полтаву|Полтавою",
    "Чернігів": "Чернігів|Чернігова|Чернігові|Чернігову|Черніговом",
    "Черкаси": "Черкаси|Черкас|Черкасах|Черкасам|Черкасами",
    "Суми": "Суми|Сумах|Сумам|Сумами",
    "Житомир": "Житомир|Житомира|Житомирі|Житомиру|Житомиром",
    "Вінниця": "Вінниця|Вінниці|Вінницю|Вінницею",
    "Рівне": "Рівне|Рівного|Рівному|Рівним",
    "Луцьк": "Луцьк|Луцька|Луцьку|Луцьком",
    "Тернопіль": "Тернопіль|Тернополя|Тернополі|Тернополю|Тернополем",
    "Хмельницький": "Хмельницький|Хмельницького|Хмельницькому|Хмельницьким",
    "Ужгород": "Ужгород|Ужгорода|Ужгороді|Ужгороду",
    "Івано-Франківськ": "Івано-Франківськ|Івано-Франківська|Івано-Франківську|Івано-Франківськом",
    "Чернівці": "Чернівці|Чернівців|Чернівцях|Чернівцям",
    "Кропивницький": "Кропивницький|Кропивницького|Кропивницькому|Кропивницьким",
    "Кременчук": "Кременчук|Кременчука|Кременчуці|Кременчуку",
    "Кривий Ріг": "Кривий Ріг|Кривого Рогу|Кривому Розі|Кривим Рогом",
    "Біла Церква": "Біла Церква|Білої Церкви|Білій Церкві|Білу Церкву",
    "Олександрія": "Олександрія|Олександрії|Олександрію",
    "Світловодськ": "Світловодськ|Світловодська|Світловодську",
    "Знам'янка": f"Знам{AP}янка|Знам{AP}янки|Знам{AP}янці|Знам{AP}янку",
    "Умань": "Умань|Умані",
    "Бровари": "Бровари|Броварів|Броварах",
    "Бориспіль": "Бориспіль|Борисполя|Борисполі",
    "Ірпінь": "Ірпінь|Ірпеня|Ірпені",
    "Нікополь": "Нікополь|Нікополя|Нікополі",
    "Павлоград": "Павлоград|Павлограда|Павлограді",
    "Кам'янське": f"Кам{AP}янське|Кам{AP}янського|Кам{AP}янському",
    "Ізмаїл": "Ізмаїл|Ізмаїла|Ізмаїлі",
    "Чорноморськ": "Чорноморськ|Чорноморська|Чорноморську",
    "Конотоп": "Конотоп|Конотопа|Конотопі",
    "Шостка": "Шостка|Шостки|Шостці",
    "Ніжин": "Ніжин|Ніжина|Ніжині",
    "Бердичів": "Бердичів|Бердичева|Бердичеві",
    "Коростень": "Коростень|Коростеня|Коростені",
    "Ковель": "Ковель|Ковеля|Ковелі",
    "Кам'янець-Подільський": f"Кам{AP}янець-Подільський|Кам{AP}янця-Подільського|Кам{AP}янці-Подільському",
    "Сміла": "Сміла|Сміли|Смілі",
}
_CITY_RE = re.compile(
    r"(?<![\w-])(" + "|".join(_CITIES.values()) + r")(?![\w-])(?!\s+област)",
    re.UNICODE,
)
_UPPER = "А-ЯІЇЄҐ"
_NAME = r"[" + _UPPER + r"][\w'’ʼ-]+(?:\s+[" + _UPPER + r"][\w'’ʼ-]+)?"
_SETTLEMENT_RE = re.compile(
    r"(?<![\w\d])(?:м\.|міст[оаі]|с\.|сел[оаі]|смт\.?|с-ще|сел\.|селищ[еаі])\s*(" + _NAME + r")",
    re.UNICODE,
)
_DISTRICT_RE = re.compile(
    r"(?<![\w-])[" + _UPPER + r"][\w'’ʼ-]+(?:ськ|цьк|зьк)\w{0,3}\s+"
    r"(?:район\w*|(?:сільськ\w+|селищн\w+|міськ\w+)?\s*(?:територіальн\w+\s+)?громад\w*|ТГ|ОТГ)(?!\w)",
    re.UNICODE,
)


@dataclass(frozen=True)
class EntitySpan:
    type: str
    start: int
    end: int
    text: str
    norm: str


def _norm_time(raw: str) -> str | None:
    cleaned = raw.replace(".", ":")
    if ":" not in cleaned:
        cleaned = f"{cleaned}:00"
    parts = cleaned.split(":")
    if len(parts) != 2:
        return None
    try:
        h, m = int(parts[0]), int(parts[1])
    except ValueError:
        return None
    if not (0 <= h <= 24 and 0 <= m <= 59) or (h == 24 and m != 0):
        return None
    return f"{h:02d}:{m:02d}"


def _resolve_year(day: int, month: int, pub: date) -> date | None:
    try:
        cand = date(pub.year, month, day)
    except ValueError:
        return None
    if (cand - pub).days > 180:
        try:
            cand = cand.replace(year=pub.year - 1)
        except ValueError:
            return None
    elif (pub - cand).days > 180:
        try:
            cand = cand.replace(year=pub.year + 1)
        except ValueError:
            return None
    return cand


def _line_is_gop_only(text: str, pos: int) -> bool:
    line_start = text.rfind("\n", 0, pos) + 1
    line_end = text.find("\n", pos)
    if line_end == -1:
        line_end = len(text)
    line = text[line_start:line_end]
    return bool(_GOP_LINE_RE.search(line) and not _GPV_LINE_RE.search(line))


def extract_entity_spans(
    text: str,
    *,
    published_date: date | None = None,
    msg_type: str | None = None,
) -> list[EntitySpan]:
    """Extract normalized entity spans from a Ukrainian utility post."""
    if msg_type == "offtopic":
        return []

    spans: list[EntitySpan] = []
    taken = [False] * (len(text) + 1)

    def add(etype: str, start: int, end: int, norm: str) -> bool:
        if start >= end or any(taken[start:end]):
            return False
        for i in range(start, end):
            taken[i] = True
        spans.append(EntitySpan(type=etype, start=start, end=end, text=text[start:end], norm=norm))
        return True

    # 1. Outage time intervals (skip power-on schedules "графік заживлення" and GOP-only lines).
    is_power_on_sched = bool(_POWER_ON_SCHEDULE_RE.search(text))
    if not is_power_on_sched:
        for pat in _RANGE_RES:
            for m in pat.finditer(text):
                if _line_is_gop_only(text, m.start()):
                    continue
                na = _norm_time(m.group(1))
                nb = _norm_time(m.group(2))
                if na is None or nb is None:
                    continue
                if any(taken[m.start(1) : m.end(2)]):
                    continue
                if nb == "00:00" and na != "00:00":
                    nb = "24:00"
                add("START", m.start(1), m.end(1), na)
                add("END", m.start(2), m.end(2), nb)

        for line in _QUEUE_LINE_HEAD.finditer(text):
            colon = re.search(r"[:\-–—]", line.group(0))
            base = line.start() + (colon.end() if colon else 0)
            for m in _HOUR_RANGE.finditer(text, base, line.end()):
                a, b = int(m.group(1)), int(m.group(2))
                if a >= b and b != 0:
                    continue
                if any(taken[m.start(1) : m.end(2)]):
                    continue
                nb = "24:00" if b in (0, 24) else f"{b:02d}:00"
                add("START", m.start(1), m.end(1), f"{a:02d}:00")
                add("END", m.start(2), m.end(2), nb)

    # 2. Dates.
    for m in _DATE_NUM.finditer(text):
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        y = y + 2000 if y < 100 else y
        with contextlib.suppress(ValueError):
            add("DATE_REF", m.start(), m.end(), date(y, mo, d).isoformat())
    for m in _DATE_WORD.finditer(text):
        d, mo = int(m.group(1)), UK_MONTHS[m.group(2).lower()]
        if m.group(3):
            try:
                norm = date(int(m.group(3)), mo, d).isoformat()
            except ValueError:
                continue
        elif published_date:
            res = _resolve_year(d, mo, published_date)
            if res is None:
                continue
            norm = res.isoformat()
        else:
            norm = m.group(0)
        add("DATE_REF", m.start(), m.end(), norm)
    for m in _DATE_NUM_SHORT.finditer(text):
        d, mo = int(m.group(1)), int(m.group(2))
        if not (1 <= mo <= 12 and 1 <= d <= 31) or m.group(2) == "00":
            continue
        res = _resolve_year(d, mo, published_date) if published_date else None
        add("DATE_REF", m.start(1), m.end(2), res.isoformat() if res else text[m.start(1) : m.end(2)])
    for m in _DATE_REL.finditer(text):
        word = m.group(1).lower()
        key = "сьогодні" if word.startswith("сьогоднішн") else "завтра" if word.startswith("завтрашн") else word
        norm = (published_date + timedelta(days=_REL_DAYS[key])).isoformat() if published_date else word
        add("DATE_REF", m.start(), m.end(), norm)

    # 3. Queues (skipping volume phrases like "в обсязі 2 черг").
    def add_queue_items(group_start: int, group_text: str) -> None:
        prefix_ctx = text[max(0, group_start - 30) : group_start]
        if _VOLUME_PREFIX_RE.search(prefix_ctx):
            return
        for it in _Q_ITEM_SPLIT.finditer(group_text):
            s, e = group_start + it.start(), group_start + it.end()
            norm = re.sub(r"\s+", "", it.group(0)).replace("–", "-").replace("—", "-").rstrip(".")
            add("QUEUE", s, e, norm)

    for m in _Q_SLASH.finditer(text):
        add("QUEUE", m.start(1), m.end(2), f"{m.group(1)}.{m.group(2)}")
    for pat in (_Q_AFTER, _Q_BEFORE, _Q_ORD_BEFORE, _Q_PREP):
        for m in pat.finditer(text):
            add_queue_items(m.start(1), m.group(1))
    for m in _Q_LINE.finditer(text):
        add("QUEUE", m.start(1), m.end(1), m.group(1))
    for m in _Q_ROMAN.finditer(text):
        add("QUEUE", m.start(1), m.end(1), _ROMAN[m.group(1)])

    # 4. Regions.
    for m in _REGION_LIST.finditer(text):
        for tok in _REGION_ADJ_TOKEN.finditer(m.group(1)):
            rid = _REGION_ADJ[tok.group(1).lower()]
            add("REGION", m.start(1) + tok.start(), m.start(1) + tok.end(), rid)
    for m in _REGION_SHCH.finditer(text):
        rid = _REGION_SHCHYNA.get(m.group(1).lower())
        if rid:
            add("REGION", m.start(), m.end(), rid)
    for m in _KYIV_CITY.finditer(text):
        add("REGION", m.start(), m.end(), "kyiv-city")

    # 5. Places.
    for m in _SETTLEMENT_RE.finditer(text):
        name = re.sub(r"\s+", " ", m.group(1)).strip()
        if not name.lower().startswith("київ"):
            add("PLACE", m.start(1), m.end(1), name)
    for m in _DISTRICT_RE.finditer(text):
        add("PLACE", m.start(), m.end(), re.sub(r"\s+", " ", m.group(0)).strip())
    for m in _CITY_RE.finditer(text):
        add("PLACE", m.start(1), m.end(1), m.group(1))

    spans.sort(key=lambda sp: (sp.start, sp.end))
    return spans


def extract_contract_entities(
    text: str,
    *,
    default_region: str | None = None,
    published_date: date | None = None,
    msg_type: str | None = None,
) -> dict[str, object]:
    """Return entities formatted per docs/CONTRACTS.md section 5 (`outage_text`)."""
    spans = extract_entity_spans(text, published_date=published_date, msg_type=msg_type)
    regions = [s.norm for s in spans if s.type == "REGION"]
    places = list(dict.fromkeys(s.norm for s in spans if s.type == "PLACE"))
    queues = list(dict.fromkeys(s.norm for s in spans if s.type == "QUEUE"))
    starts = [s.norm for s in spans if s.type == "START"]
    ends = [s.norm for s in spans if s.type == "END"]

    region = default_region if default_region is not None else (regions[0] if regions else None)
    return {
        "region": region,
        "places": places,
        "queues": queues,
        "start": starts[0] if starts else None,
        "end": ends[0] if ends else None,
    }
