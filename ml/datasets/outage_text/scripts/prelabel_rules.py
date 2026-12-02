"""Deterministic rule-based pre-labeler for dataset D4 (annotator "rules-v1").

Usage (from the project root):
  ml/.venv/Scripts/python.exe -I ml/datasets/outage_text/scripts/prelabel_rules.py [--in PATH] [--out PATH] [--selftest]

Input : data/outage_text/interim/posts_raw.jsonl (fetch_telegram.py) and
        data/outage_text/interim/posts_web_raw.jsonl (fetch_websites.py), when present
Output: data/outage_text/interim/posts_prelabeled.jsonl
Stats : printed and saved to data/outage_text/interim/prelabel_stats.json

Labels (agreed with ml-text, overrides FORMATS.md v1):
  new_schedule | schedule_change | emergency_outage | restoration | offtopic
Entities: REGION, PLACE (settlements and addresses), QUEUE, START, END, DATE_REF.
  - offsets are Python str indices into "text";
  - QUEUE norm "3.1" or "3"; a range like "1-3" keeps norm "1-3";
  - START / END norm HH:MM (24:00 kept as is);
  - DATE_REF norm YYYY-MM-DD resolved against published_at (relative words too);
  - REGION norm is a backend region id (kyiv-city, kyiv-oblast, dnipropetrovsk, ...);
    PLACE norm is the text as written with whitespace collapsed (GUIDELINES.md);
  - record field date_ref: the most frequent DATE_REF norm (YYYY-MM-DD) or null.
Labelling follows ml/datasets/outage_text/GUIDELINES.md (owner claude-d7n4).
Every record gets rule_confidence high|low and rule_hits (names of the rules that fired).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[4]
INTERIM = PROJECT_ROOT / "data" / "outage_text" / "interim"
DEFAULT_IN = [INTERIM / "posts_raw.jsonl", INTERIM / "posts_web_raw.jsonl"]
DEFAULT_OUT = INTERIM / "posts_prelabeled.jsonl"
STATS_OUT = INTERIM / "prelabel_stats.json"

FLAGS = re.I | re.U
AP = "['’ʼ`]"  # apostrophe variants
W = r"[^\s.!?;]+"  # a token (word, possibly with brackets or quotes), not crossing a sentence end
GAP = r"(?:\s+" + W + r"){0,%d}\s+"  # up to N words in between

MONTHS = {
    "січня": 1, "лютого": 2, "березня": 3, "квітня": 4, "травня": 5, "червня": 6,
    "липня": 7, "серпня": 8, "вересня": 9, "жовтня": 10, "листопада": 11, "грудня": 12,
}
MONTH_RE = "|".join(MONTHS)


def rx(pattern: str) -> re.Pattern:
    return re.compile(pattern, FLAGS)


# ---------------------------------------------------------------- label cues
SCHED = r"(?:графік\w*|ГПВ|погодинн\w+\s+відключен\w*)"
OUTAGE_WORD = r"(?:відключен\w*|вимкнен\w*|знеструмлен\w*)"
POWER = r"(?:електропостачання|електроживлення|живлення|світло|електроенергі\w+|енергопостачання|електрик\w*)"
CHANGE_WORD = (
    r"(?:змін\w*|оновлення|оновлено|оновлений|оновлена|оновлені|оновили|оновлюємо|скориговано|скоригован\w*|коригуванн\w*|"
    r"корекці\w*|розширен\w*|перенесен\w*|збільшен\w*|зменшен\w*|продовжен\w*|додатков\w*)"
)
# Text right before a change word that turns it into "in case of changes" / "will be updated".
NOT_A_CHANGE_BEFORE = re.compile(r"(?:у\s+разі|в\s+разі|за|буде|будуть|можлив\w*|можуть\s+бути|про|щодо|без|стежте\s+за)\s+$", re.I)

CUES: dict[str, list[tuple[str, re.Pattern]]] = {
    "restoration": [
        ("power_restored", rx(POWER + GAP % 3 + r"(?:відновлено|відновлене|відновили|відновлюємо|повернули|повернуто|повністю відновлен\w*)")),
        ("restored_power", rx(r"(?:відновлено|відновили|повернули|повернуто|вдалося відновити|вдалося повернути)" + GAP % 4 + POWER)),
        ("sched_cancelled", rx(r"(?:" + SCHED + r"|" + OUTAGE_WORD + r"|ГАВ|обмежен\w*)" + GAP % 5 + r"(?:скасован\w*|скасовуються|скасували|скасовано)")),
        ("cancelled_sched", rx(r"(?:скасован\w*|скасовуються|скасували|скасовано|скасування)" + GAP % 4 + r"(?:" + SCHED + r"|" + OUTAGE_WORD + r"|ГАВ|обмежен\w*)")),
        ("not_applied", rx(r"(?:" + SCHED + r"|" + OUTAGE_WORD + r"|ГАВ|обмежен\w*)" + GAP % 6 + r"не\s+(?:застосовуються|застосовуватимуться|застосовуватиметься|будуть\s+застосовуватися|діятимуть|прогнозуються|плануються|запроваджуватимуться|вводитимуться|заплановані|заплановано|передбачено|передбачаються)")),
        ("no_outages", rx(r"(?:без\s+відключень|відключень\s+не\s+(?:буде|прогнозується|передбачається|плануєм\w*)|світло\s+буде\s+у\s+всіх)")),
        ("emergency_cancelled", rx(r"(?:скасован\w*|скасовано|скасування|відмін\w*)\s+(?:[^\s.!?;]+\s+){0,3}(?:С?ГАВ|аварійн\w+|екстрен\w+|стабілізаційн\w+)(?![\w-])")),
        ("emergency_ended", rx(r"(?:аварійн\w+|екстрен\w+|стабілізаційн\w+)\s+(?:відключен\w+\s+)?(?:[^\s.!?;]+\s+){0,3}(?:скасовано|скасували|завершено|завершилися|припинено|не\s+застосовуються)")),
        ("reenergised", rx(r"(?:заживлено|заживили|знову\s+зі\s+світлом|знову\s+з\s+електрикою|світло\s+повернулося)")),
        ("returned_to_schedules", rx(r"(?:повернення|повертаємося|повертаються|повернулися)\s+(?:[^\s.!?;]+\s+){0,2}до\s+(?:графік\w*|ГПВ)")),
    ],
    "emergency_outage": [
        ("emergency_outages", rx(r"(?:аварійн\w+|екстрен\w+)\s+(?:[^\s.!?;]+\s+){0,2}(?:відключен\w*|вимкнен\w*|знеструмлен\w*)")),
        ("stabilization", rx(r"стабілізаційн\w+\s+(?:[^\s.!?;]+\s+){0,2}(?:відключен\w*|вимкнен\w*)")),
        ("gav", rx(r"(?<![\w-])С?ГАВ(?![\w-])|графік\w*\s+аварійних\s+відключень")),
        ("forced_emergency", rx(r"вимушен\w*\s+(?:[^\s.!?;]+\s+){0,3}(?:аварійн\w+|екстрен\w+)")),
    ],
    "neutral": [  # recorded in rule_hits only, does not decide the label
        ("ukrenergo_command", rx(r"за\s+(?:командою|розпорядженням|вимогою|вказівкою)\s+(?:[^\s.!?;]+\s+){0,2}[«\"\u201c]?Укренерго")),
        ("overview", rx(r"СТАН\s+ЕНЕРГОСИСТЕМИ|НАСЛІДКИ\s+ОБСТРІЛІВ|Споживання\s+електроенергії\s+(?:демонструє|зростає|знижується)")),
        ("summary", rx(r"підсумк\w*|за\s+(?:місяць|тиждень|рік)|(?:у|в)\s+(?:січні|лютому|березні|квітні|травні|червні|липні|серпні|вересні|жовтні|листопаді|грудні)\s+енергетик\w*|\d+(?:[.,]\d+)?\s+млн\s+(?:родин|домівок|осель)")),
        ("gop", rx(r"графік\w*\s+обмеження\s+(?:споживання\s+)?(?:електричної\s+)?потужності|(?<![\w-])ГОП(?![\w-])")),
    ],
    "damage_outage": [  # unplanned outage caused by attacks / weather (weaker emergency cue)
        ("damage", rx(r"(?:знеструмлен\w*|без\s+світла|без\s+електропостачання)" + r"[^.\n]{0,120}?(?:обстріл\w*|атак\w*|удар\w*|негод\w*|пошкоджен\w*|аварі\w*|ворож\w*|дрон\w*|ракет\w*|шахед\w*)")),
        ("damage_rev", rx(r"(?:обстріл\w*|атак\w*|удар\w*|негод\w*|ворож\w*|дрон\w*|ракет\w*)" + r"[^.\n]{0,120}?(?:знеструмлен\w*|без\s+світла|без\s+електропостачання)")),
    ],
    "schedule_change": [
        ("change_sched", rx(CHANGE_WORD + GAP % 4 + r"(?:" + SCHED + r"|черг\w*|підчерг\w*|відключен\w*|обсяг\w*\s+відключень)")),
        ("sched_changed", rx(r"(?:" + SCHED + r"|черг\w*)" + GAP % 4 + r"(?:змінено|змінився|змінюється|змінились|змінилися|оновлено|скориговано|розширено|збільшено|зменшено|продовжено)")),
        ("attention_changes", rx(r"(?:увага|важливо)[,!:\s]+(?:[^\s.!?;]+\s+){0,2}змін\w*")),
        ("cancel_for_queue", rx(r"(?:скасован\w*|скасовуються|скасували|скасовано|не\s+застосовуватимуться|не\s+знеструмлюватим\w*)\s+(?:[^\s.!?;]+\s+){0,4}(?:для|у|в)?\s*(?:\d+(?:\.\d)?\s*(?:-?\w{0,3}\s+)?(?:під)?черг\w*|(?:під)?черг\w*\s+\d)")),
        ("extra_queues", rx(r"(?:додатково|додатков\w*)\s+(?:[^\s.!?;]+\s+){0,3}(?:черг\w*|підчерг\w*|відключ\w*)")),
    ],
    "new_schedule": [
        ("sched_for_date", rx(r"(?:" + SCHED + r")" + GAP % 5 + r"(?:на|для|в|у)\s+(?:сьогодні|завтра|післязавтра|\d{1,2}\s+(?:" + MONTH_RE + r")|\d{1,2}\.\d{2}(?:\.\d{2,4})?|понеділок|вівторок|середу|четвер|п" + AP + r"ятницю|суботу|неділю)")),
        ("sched_apply", rx(r"(?<!не\s)(?:застосовуватимуться|діятимуть|будуть\s+застосовуватися|будуть\s+застосовуватись|будуть\s+діяти|застосовуються|запроваджуються|вводяться|застосовуватимемо|запроваджено|застосовано|буде\s+діяти|буде\s+застосовано|будуть\s+застосовані|діятиме|буде\s+застосовуватись)\s+(?:[^\s.!?;]+\s+){0,5}(?:" + SCHED + r"|черг\w*)")),
        ("sched_apply_rev", rx(r"(?:" + SCHED + r")\s+(?:[^\s.!?;]+\s+){0,5}(?<!не\s)(?:застосовуватимуться|діятимуть|будуть\s+застосовуватися|будуть\s+діяти|застосовуються|діють)(?!\w)")),
        ("published_sched", rx(r"(?:опубліков\w*|публікуємо|оприлюднен\w*|перелік|ознайомит\w*)\s+(?:[^\s.!?;]+\s+){0,4}(?:" + SCHED + r")")),
        ("queues_off", rx(r"(?:вимикатимуть|вимикатимуться|знеструмлюватимуть|відключатимуть|відключатимуться|будуть\s+відключені|не\s+буде\s+світла)\s+(?:[^\s.!?;]+\s+){0,4}(?:черг\w*|підчерг\w*)")),
    ],
    "maintenance": [  # planned repair works at addresses: hard negatives (offtopic)
        ("planned_works", rx(r"(?:планов\w+|ремонтн\w+|профілактичн\w+)\s+(?:[^\s.!?;]+\s+){0,2}(?:робіт|роботи|роботами|ремонт\w*|обслуговуванн\w*)")),
        ("repair_works", rx(r"(?:у\s+зв" + AP + r"язку\s+з|через)\s+(?:[^\s.!?;]+\s+){0,2}(?:ремонт\w*|роботами|реконструкці\w*|заміною)")),
    ],
    "offtopic": [
        ("billing", rx(r"тариф\w*|оплат\w*|рахун\w*|показ\w*\s+лічильник\w*|борг\w*|заборгован\w*|абонплат\w*|особов\w+\s+рахун\w*")),
        ("hr_pr", rx(r"ваканс\w*|працевлаштуванн\w*|вітаємо|привітанн\w*|зі\s+святом|днем\s+енергетика|конкурс\w*|навчанн\w*")),
        ("safety", rx(r"шахра\w*|безпек\w*\s+(?:поблизу|біля)|не\s+наближайтеся|обірван\w+\s+провод\w*|електротравм\w*")),
    ],
}
OUTAGE_VOCAB = rx(r"відключ\w*|вимкнен\w*|знеструм\w*|графік\w*|черг\w*|ГПВ|ГАВ|без\s+світла|електропостачанн\w*")

# ---------------------------------------------------------------- entities
TIME = r"(?:[01]?\d|2[0-4])[:.][0-5]\d"
DASH = r"\s*(?:-|–|—|−|до|по)\s*"
RANGE_RES = [
    rx(r"(?<![\d:.])з\s+(" + TIME + r")\s+(?:год\.?\s+)?до\s+(" + TIME + r")(?![\d])"),
    rx(r"(?<![\d:.])(" + TIME + r")" + DASH + r"(" + TIME + r")(?![\d])"),
    rx(r"(?<![\d:.])з\s+(\d{1,2})\s+до\s+(\d{1,2})\s*(?:год\w*)(?![\d])"),
]

QUEUE_LINE_HEAD = re.compile(r"(?im)^[^\S\n]*[-\u2022*]?[^\S\n]*(?:під)?(?:черга|група)[^\S\n]*\d{1,2}(?:\.\d)?[^\S\n]*[:\-\u2013\u2014][^\n]*$")
HOUR_RANGE = re.compile(r"(?<![\d:.])([01]?\d|2[0-4])\s*[-\u2013\u2014]\s*([01]?\d|2[0-4])(?![\d:.])")
QNUM = r"(?:1[0-2]|[1-9])(?:\.[1-4])?"
QITEM = QNUM + r"(?:\s*(?:-|–|—)\s*" + QNUM + r")?"
Q_AFTER = rx(r"(?<![\w])(?:під)?(?:черг\w*|груп\w*)\s*(?:№\s*)?(" + QITEM + r"(?:\s*(?:,|та|і|й|та\s+і)\s*" + QITEM + r")*)(?![\d.]\d|\d|:\d)")
Q_BEFORE = rx(r"(?<![\w.,:])(" + QITEM + r")(?:\s*-?\s*(?:а|я|тя|ша|га|та|ої|ій))?\s+(?:під)?(?:черга|черзі|чергу|чергою|група|групі|групу)(?!\w)")
Q_ORD_BEFORE = rx(r"(?<![\w.,:])(" + QNUM + r")\s*-?\s*(?:а|я|тя|ша|га|та|ої|ій)\s+(?:під)?(?:черг\w*|груп\w*)")
Q_PREP = rx(r"(?<![\w])(?:для|у|в|по)\s+(" + QITEM + r")\s+(?:під)?(?:черги|групи)(?!\w)")
ROMAN = {"I": "1", "II": "2", "III": "3", "IV": "4", "V": "5", "VI": "6"}
Q_ROMAN = re.compile(r"(?<![\w])(VI|IV|V|I{1,3})\s*(?:-?\s*(?:а|я|тя|ша|га))?\s+(?:під)?(?:черг\w*|груп\w*)(?!\w)", re.U)
Q_LINE = rx(r"(?m)^[\s\-•*·>]*(?:(?:під)?черга\s*)?((?:1[0-2]|[1-9])\.[1-4])(?=\.?\s*(?:[:)\-–—]|черг|підчерг)|\s+\d{1,2}[:.]\d{2})")
Q_ITEM_SPLIT = re.compile(QITEM)

DATE_NUM = rx(r"(?<![\d.:])(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2})(?![\d])")
DATE_NUM_SHORT = rx(r"(?<![\w])(?:на|з|до|від|за|по)\s+(\d{1,2})\.(\d{1,2})(?![\d.:])")
DATE_WORD = rx(r"(?<!\d)(\d{1,2})\s+(" + MONTH_RE + r")(?:\s+(\d{4})(?:\s*р(?:оку|\.)?)?)?")
DATE_REL = rx(r"(?<![\w])(сьогодні|завтра|післязавтра|вчора|сьогоднішн\w+|завтрашн\w+)(?![\w])")
REL_DAYS = {"сьогодні": 0, "завтра": 1, "післязавтра": 2, "вчора": -1}

REGION_ADJ = {
    "вінницьк": "vinnytsia", "волинськ": "volyn", "дніпропетровськ": "dnipropetrovsk", "донецьк": "donetsk",
    "житомирськ": "zhytomyr", "закарпатськ": "zakarpattia", "запорізьк": "zaporizhzhia",
    "івано-франківськ": "ivano-frankivsk", "київськ": "kyiv-oblast", "кіровоградськ": "kirovohrad",
    "луганськ": "luhansk", "львівськ": "lviv", "миколаївськ": "mykolaiv", "одеськ": "odesa",
    "полтавськ": "poltava", "рівненськ": "rivne", "сумськ": "sumy", "тернопільськ": "ternopil",
    "харківськ": "kharkiv", "херсонськ": "kherson", "хмельницьк": "khmelnytskyi", "черкаськ": "cherkasy",
    "чернівецьк": "chernivtsi", "чернігівськ": "chernihiv",
}
REGION_SHCHYNA = {
    "вінниччин": "vinnytsia", "волин": "volyn", "дніпропетровщин": "dnipropetrovsk", "донеччин": "donetsk",
    "житомирщин": "zhytomyr", "закарпатт": "zakarpattia", "прикарпатт": "ivano-frankivsk",
    "івано-франківщин": "ivano-frankivsk", "київщин": "kyiv-oblast", "кіровоградщин": "kirovohrad",
    "луганщин": "luhansk", "львівщин": "lviv", "миколаївщин": "mykolaiv", "одещин": "odesa",
    "полтавщин": "poltava", "рівненщин": "rivne", "сумщин": "sumy", "тернопільщин": "ternopil",
    "харківщин": "kharkiv", "херсонщин": "kherson", "хмельниччин": "khmelnytskyi", "черкащин": "cherkasy",
    "буковин": "chernivtsi", "чернігівщин": "chernihiv",
}
_ADJ_ALT = "|".join(sorted(REGION_ADJ, key=len, reverse=True))
REGION_LIST = rx(
    r"(?<![\w-])((?:(?:" + _ADJ_ALT + r")\w*(?:\s*,\s*|\s+(?:та|і|й)\s+))*(?:" + _ADJ_ALT + r")\w*)\s+(?:област\w*|обл\.)"
)
REGION_ADJ_TOKEN = rx(r"(?<![\w-])(" + _ADJ_ALT + r")\w*")
REGION_SHCH = rx(
    r"(?<![\w-])(" + "|".join(k for k in sorted(REGION_SHCHYNA, key=len, reverse=True) if REGION_SHCHYNA[k]) + r")\w{0,3}(?![\w-])"
)
KYIV_CITY = rx(r"(?<![\w-])(?:Київ|Києва|Києві|Києву|Києвом|столиц[яіюею]+)(?![\w-])")

CITIES = {
    "Харків": "Харків|Харкова|Харкові|Харкову|Харковом",
    "Одеса": "Одеса|Одеси|Одесі|Одесу|Одесою",
    "Дніпро": "Дніпро|Дніпра|Дніпрі|Дніпру|Дніпром",
    "Львів": "Львів|Львова|Львові|Львову|Львовом",
    "Запоріжжя": "Запоріжжя|Запоріжжі|Запоріжжям",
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
    "Знам'янка": "Знам" + AP + "янка|Знам" + AP + "янки|Знам" + AP + "янці|Знам" + AP + "янку",
    "Умань": "Умань|Умані",
    "Мукачево": "Мукачево|Мукачева|Мукачеві",
    "Бровари": "Бровари|Броварів|Броварах",
    "Бориспіль": "Бориспіль|Борисполя|Борисполі",
    "Ірпінь": "Ірпінь|Ірпеня|Ірпені",
    "Нікополь": "Нікополь|Нікополя|Нікополі",
    "Павлоград": "Павлоград|Павлограда|Павлограді",
    "Кам'янське": "Кам" + AP + "янське|Кам" + AP + "янського|Кам" + AP + "янському",
    "Ізмаїл": "Ізмаїл|Ізмаїла|Ізмаїлі",
    "Чорноморськ": "Чорноморськ|Чорноморська|Чорноморську",
    "Конотоп": "Конотоп|Конотопа|Конотопі",
    "Шостка": "Шостка|Шостки|Шостці",
    "Ніжин": "Ніжин|Ніжина|Ніжині",
    "Бердичів": "Бердичів|Бердичева|Бердичеві",
    "Коростень": "Коростень|Коростеня|Коростені",
    "Ковель": "Ковель|Ковеля|Ковелі",
    "Кам'янець-Подільський": "Кам" + AP + "янець-Подільський|Кам" + AP + "янця-Подільського|Кам" + AP + "янці-Подільському",
    "Сміла": "Сміла|Сміли|Смілі",
    "Новоукраїнка": "Новоукраїнка|Новоукраїнки|Новоукраїнці",
}
CITY_RE = re.compile(  # case-sensitive on purpose: lowercase "суми" means "sums of money"
    r"(?<![\w-])(" + "|".join(f"(?P<c{i}>{forms})" for i, forms in enumerate(CITIES.values())) + r")(?![\w-])(?!\s+област)",
    re.U,
)
CITY_NAMES = list(CITIES)
UPPER = "А-ЯІЇЄҐ"
NAME = r"[" + UPPER + r"][\w'’ʼ-]+(?:\s+[" + UPPER + r"][\w'’ʼ-]+)?"
SETTLEMENT_RE = re.compile(
    r"(?<![\w\d])(?:м\.|міст[оаі]|с\.|сел[оаі]|смт\.?|с-ще|сел\.|селищ[еаі]|с\.\s*м\.\s*т\.)\s*(" + NAME + r")", re.U
)
DISTRICT_RE = re.compile(
    r"(?<![\w-])[" + UPPER + r"][\w'’ʼ-]+(?:ськ|цьк|зьк)\w{0,3}\s+(?:район|району|районі|районом|районах|районів|райони|районами|(?:сільськ\w+|селищн\w+|міськ\w+)?\s*(?:територіальн\w+\s+)?громад\w*|ТГ|ОТГ)(?!\w)",
    re.U,
)
STREET_RE = re.compile(
    r"(?<![\w])(?:вул\.|вулиц[яіюе]|просп\.|проспект\w*|пров\.|провулок|провулку|бульв\.|бульвар\w*|пл\.|площ[аі]|узвіз|шосе)\s*"
    r"([" + UPPER + r"0-9][\w'’ʼ.-]*(?:\s+[" + UPPER + r"][\w'’ʼ-]*){0,2})"
    r"(?:\s*,?\s*(?:буд\.\s*)?(\d+[\w/-]*(?:\s*,\s*\d+[\w/-]*)*))?",
    re.U,
)


def _norm_time(t: str) -> str:
    t = t.replace(".", ":")
    if ":" not in t:
        t = t + ":00"
    h, m = t.split(":")
    return f"{int(h):02d}:{m}"


def _resolve_year(day: int, month: int, pub: date) -> date | None:
    try:
        cand = date(pub.year, month, day)
    except ValueError:
        return None
    if (cand - pub).days > 180:
        cand = cand.replace(year=pub.year - 1)
    elif (pub - cand).days > 180:
        try:
            cand = cand.replace(year=pub.year + 1)
        except ValueError:
            return None
    return cand


def extract_entities(text: str, pub: date | None) -> list[dict]:
    ents: list[dict] = []
    taken = [False] * (len(text) + 1)

    def add(etype: str, start: int, end: int, norm: str) -> bool:
        if start >= end or any(taken[start:end]):
            return False
        for i in range(start, end):
            taken[i] = True
        ents.append({"type": etype, "start": start, "end": end, "text": text[start:end], "norm": norm})
        return True

    # Times first (so "08.00" is not read as a date).
    for pat in RANGE_RES:
        for m in pat.finditer(text):
            a, b = m.group(1), m.group(2)
            try:
                na, nb = _norm_time(a), _norm_time(b)
            except ValueError:
                continue
            if int(na[:2]) > 24 or int(nb[:2]) > 24:
                continue
            if any(taken[m.start(1):m.end(2)]):
                continue
            if nb == "00:00" and na != "00:00":
                nb = "24:00"  # midnight at the end of the day (GUIDELINES.md)
            add("START", m.start(1), m.end(1), na)
            add("END", m.start(2), m.end(2), nb)

    # Hour-only ranges, only on lines that start with "Черга X.Y:" ("Черга 1.1: 06-08, 10-12").
    for line in QUEUE_LINE_HEAD.finditer(text):
        colon = re.search(r"[:\-–—]", line.group(0))
        base = line.start() + (colon.end() if colon else 0)
        for m in HOUR_RANGE.finditer(text, base, line.end()):
            a, b = int(m.group(1)), int(m.group(2))
            if a >= b and b != 0:
                continue
            if any(taken[m.start(1):m.end(2)]):
                continue
            nb = "24:00" if b in (0, 24) else f"{b:02d}:00"
            add("START", m.start(1), m.end(1), f"{a:02d}:00")
            add("END", m.start(2), m.end(2), nb)

    # Dates.
    for m in DATE_NUM.finditer(text):
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        y = y + 2000 if y < 100 else y
        try:
            add("DATE_REF", m.start(), m.end(), date(y, mo, d).isoformat())
        except ValueError:
            pass
    for m in DATE_WORD.finditer(text):
        d, mo = int(m.group(1)), MONTHS[m.group(2).lower()]
        if m.group(3):
            try:
                norm = date(int(m.group(3)), mo, d).isoformat()
            except ValueError:
                continue
        elif pub:
            res = _resolve_year(d, mo, pub)
            if res is None:
                continue
            norm = res.isoformat()
        else:
            norm = m.group(0)
        add("DATE_REF", m.start(), m.end(), norm)
    for m in DATE_NUM_SHORT.finditer(text):
        d, mo = int(m.group(1)), int(m.group(2))
        if not (1 <= mo <= 12 and 1 <= d <= 31) or m.group(2) == "00":
            continue
        res = _resolve_year(d, mo, pub) if pub else None
        add("DATE_REF", m.start(1), m.end(2), res.isoformat() if res else text[m.start(1):m.end(2)])
    for m in DATE_REL.finditer(text):
        word = m.group(1).lower()
        key = "сьогодні" if word.startswith("сьогоднішн") else "завтра" if word.startswith("завтрашн") else word
        norm = (pub + timedelta(days=REL_DAYS[key])).isoformat() if pub else word
        add("DATE_REF", m.start(), m.end(), norm)

    # Queues.
    def add_queue_items(group_start: int, group_text: str) -> None:
        for it in Q_ITEM_SPLIT.finditer(group_text):
            s, e = group_start + it.start(), group_start + it.end()
            norm = re.sub(r"\s+", "", it.group(0)).replace("–", "-").replace("—", "-")
            add("QUEUE", s, e, norm)

    for pat in (Q_AFTER, Q_BEFORE, Q_ORD_BEFORE, Q_PREP):
        for m in pat.finditer(text):
            add_queue_items(m.start(1), m.group(1))
    for m in Q_LINE.finditer(text):
        add("QUEUE", m.start(1), m.end(1), m.group(1))
    for m in Q_ROMAN.finditer(text):
        add("QUEUE", m.start(1), m.end(1), ROMAN[m.group(1)])

    # Regions.
    for m in REGION_LIST.finditer(text):
        for t in REGION_ADJ_TOKEN.finditer(m.group(1)):
            rid = REGION_ADJ[t.group(1).lower()]
            add("REGION", m.start(1) + t.start(), m.start(1) + t.end(), rid)
    for m in REGION_SHCH.finditer(text):
        rid = REGION_SHCHYNA.get(m.group(1).lower())
        if rid:
            add("REGION", m.start(), m.end(), rid)
    for m in KYIV_CITY.finditer(text):
        add("REGION", m.start(), m.end(), "kyiv-city")

    # Places: settlements with a prefix, streets / addresses, then known cities.
    for m in SETTLEMENT_RE.finditer(text):
        add("PLACE", m.start(1), m.end(1), m.group(1))
    for m in DISTRICT_RE.finditer(text):
        add("PLACE", m.start(), m.end(), re.sub(r"\s+", " ", m.group(0)))
    for m in STREET_RE.finditer(text):
        end = m.end(2) if m.group(2) else m.end(1)
        add("PLACE", m.start(), end, re.sub(r"\s+", " ", text[m.start():end]))
    for m in CITY_RE.finditer(text):
        add("PLACE", m.start(), m.end(), re.sub(r"\s+", " ", m.group(0)))

    ents.sort(key=lambda e: (e["start"], e["end"]))
    return ents


# ---------------------------------------------------------------- labelling
def find_cues(text: str) -> dict[str, list[str]]:
    hits: dict[str, list[str]] = {}
    for group, rules in CUES.items():
        for name, pat in rules:
            for m in pat.finditer(text):
                if group == "schedule_change" and NOT_A_CHANGE_BEFORE.search(text[max(0, m.start() - 25):m.start()]):
                    continue
                hits.setdefault(group, []).append(name)
                break
    return hits


def schedule_lines(text: str, ents: list[dict]) -> int:
    """Number of lines that hold a queue and a time range (a schedule table)."""
    line_starts = [0] + [i + 1 for i, c in enumerate(text) if c == "\n"]

    def line_of(pos: int) -> int:
        lo, hi = 0, len(line_starts) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if line_starts[mid] <= pos:
                lo = mid
            else:
                hi = mid - 1
        return lo

    q_lines = {line_of(e["start"]) for e in ents if e["type"] == "QUEUE"}
    t_lines = {line_of(e["start"]) for e in ents if e["type"] == "START"}
    both = q_lines & t_lines
    # Also "Черга 1:" on one line followed by times on the next line.
    follow = {q for q in q_lines if (q + 1) in t_lines and (q + 1) not in q_lines}
    return len(both | follow)


def decide(text: str, ents: list[dict]) -> tuple[str, str, list[str]]:
    hits = find_cues(text)
    flat = [f"{g}:{n}" for g, names in hits.items() for n in names]
    n_table = schedule_lines(text, ents)
    if n_table:
        flat.append(f"table:{n_table}")
    R = hits.get("restoration", [])
    E = hits.get("emergency_outage", [])
    D = hits.get("damage_outage", [])
    C = hits.get("schedule_change", [])
    N = hits.get("new_schedule", [])
    M = hits.get("maintenance", [])
    X = hits.get("neutral", [])
    has_q = any(e["type"] == "QUEUE" for e in ents)
    has_t = any(e["type"] == "START" for e in ents)
    overview = "overview" in X
    summary = "summary" in X
    gop_only = "gop" in X and not re.search(r"ГПВ|погодинн\w+\s+відключен|черг|підчерг", text, FLAGS)

    if E and R:
        if "emergency_ended" in R or "emergency_cancelled" in R:
            return "restoration", "low", flat
        return "emergency_outage", "low", flat
    if E:
        if n_table >= 2:
            return ("schedule_change" if C else "new_schedule"), "low", flat
        conf = "high" if not (N or C or n_table) else "low"
        return "emergency_outage", conf, flat
    if R and "cancel_for_queue" in C:
        return "schedule_change", "low", flat
    if R:
        if n_table >= 2:
            return ("schedule_change" if C else "new_schedule"), "low", flat
        conf = "high" if not (N or C or D or M or summary or overview) else "low"
        return "restoration", conf, flat
    if C and (N or n_table or has_q or re.search(SCHED, text, FLAGS)):
        conf = "high" if (n_table or has_q or len(C) >= 2) and not M else "low"
        return "schedule_change", conf, flat
    if gop_only and n_table < 2:
        return "offtopic", "low", flat  # industry power-limit schedules (ГОП), not household outages
    if n_table >= 2 or N or (n_table and (has_q and has_t)):
        if M and not N and n_table < 2:
            return "offtopic", "low", flat
        if overview and "sched_for_date" not in N and not n_table:
            return "offtopic", "low", flat
        explicit_date = bool(re.search(SCHED + GAP % 5 + r"(?:на|для)\s+\d", text, FLAGS))
        strong = n_table >= 2 or (N and n_table) or len(N) >= 2 or ("sched_for_date" in N and explicit_date)
        conf = "high" if strong and not (M or D or overview) else "low"
        return "new_schedule", conf, flat
    if D:
        if overview or summary:
            return "offtopic", "low", flat
        return "emergency_outage", "low", flat
    if M:
        return "offtopic", "high", flat
    if OUTAGE_VOCAB.search(text):
        return "offtopic", "low", flat
    return "offtopic", "high", flat


def label_record(rec: dict) -> dict:
    text = rec["text"]
    pub = None
    if rec.get("published_at"):
        pub = datetime.fromisoformat(rec["published_at"]).date()
    ents = extract_entities(text, pub)
    label, conf, hits = decide(text, ents)
    dates = [e["norm"] for e in ents if e["type"] == "DATE_REF" and re.fullmatch(r"\d{4}-\d{2}-\d{2}", e["norm"])]
    date_ref = Counter(dates).most_common(1)[0][0] if dates else None
    out = {
        "id": rec["id"],
        "source": rec["source"],
        "source_url": rec["source_url"],
        "channel": rec.get("channel"),
        "post_id": rec.get("post_id"),
        "provider": rec["provider"],
        "region": rec["region"],
        "published_at": rec.get("published_at"),
        "text": text,
        "label": label,
        "entities": ents,
        "date_ref": date_ref,
        "annotator": "rules-v1",
        "reviewed": False,
        "split": "",
        "rule_confidence": conf,
        "rule_hits": hits,
        "has_media": rec.get("has_media", False),
    }
    if rec.get("published_at_precision"):
        out["published_at_precision"] = rec["published_at_precision"]
    return out


# ---------------------------------------------------------------- self test
SELFTEST = [
    ("Завтра, 3 грудня, діятимуть графіки погодинних відключень.\nЧерга 1.1: 08:00-12:00\nЧерга 1.2: з 12:00 до 16:00", "new_schedule"),
    ("Увага! Зміни в графіку на сьогодні: додатково знеструмлюватимуть 3.1 підчергу з 18.00 – 20.00", "schedule_change"),
    ("У Києві та частині Київської області діють аварійні відключення. Графіки погодинних відключень не діють.", "emergency_outage"),
    ("Аварійні відключення скасовано. Електропостачання відновлено у повному обсязі.", "restoration"),
    ("Завтра відключення не застосовуватимуться.", "restoration"),
    ("Нагадуємо про оплату за розподіл електроенергії до 20 числа.", "offtopic"),
    ("У зв'язку з плановими ремонтними роботами 5 грудня з 09:00 до 17:00 не буде світла: с. Вишневе, вул. Шевченка, 12, 14", "offtopic"),
    ("За командою НЕК Укренерго застосовано екстрені відключення. Графіки погодинних відключень скасовано.", "emergency_outage"),
    ("Скасовано відключення для 3 черги з 16:00 до 20:00.", "schedule_change"),
    ("Графік на 05.12", "new_schedule"),
    ("Завтра відключення: I черга 20:00-00:00, Бучанський район, Київщина, Дніпропетровщині", "new_schedule"),
    ("Внаслідок ворожої атаки знеструмлено 12 тисяч споживачів у Харківській та Сумській областях.", "emergency_outage"),
]


def selftest() -> None:
    pub = date(2026, 12, 2)
    ok = 0
    for text, want in SELFTEST:
        ents = extract_entities(text, pub)
        label, conf, hits = decide(text, ents)
        ok += label == want
        print(f"{'OK ' if label == want else 'BAD'} {label:17s} {conf:4s} want={want} hits={hits}")
        for e in ents:
            assert text[e["start"]:e["end"]] == e["text"]
            print(f"      {e['type']:9s} {e['text']!r:28s} -> {e['norm']}")
    print(f"selftest {ok}/{len(SELFTEST)}")


# ---------------------------------------------------------------- main
def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", nargs="+", default=[str(p) for p in DEFAULT_IN])
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--keep-cross-dupes", action="store_true",
                    help="keep exact duplicate texts that appear in several channels (default: keep the first only)")
    args = ap.parse_args()
    if args.selftest:
        selftest()
        return
    raw = []
    for path in args.inp:
        if not Path(path).exists():
            print(f"skip missing input {path}")
            continue
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    raw.append(json.loads(line))
    # Exact duplicates across channels (district channels cross-post the same notices): keep the
    # earliest post (ties: channel name), drop the rest so one notice cannot land in two splits.
    raw.sort(key=lambda r: (r.get("published_at") or "", r.get("channel") or "", r["id"]))
    seen_text: dict[str, str] = {}
    cross_dupes: Counter = Counter()
    rows = []
    for rec in raw:
        key = re.sub(r"\s+", " ", rec["text"]).strip().lower()
        if key in seen_text and not args.keep_cross_dupes:
            cross_dupes[rec.get("channel")] += 1
            continue
        seen_text.setdefault(key, rec["id"])
        rows.append(label_record(rec))
    rows.sort(key=lambda r: (r["provider"], r["channel"] or "", r["published_at"] or ""))
    with open(args.out, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    per_source = Counter(r["source"] for r in rows)
    per_provider = Counter(r["provider"] for r in rows)
    per_channel = Counter(r["channel"] for r in rows)
    per_region = Counter(r["region"] for r in rows)
    per_month = Counter((r["published_at"] or "unknown")[:7] for r in rows)
    per_label = Counter(r["label"] for r in rows)
    low = sum(r["rule_confidence"] == "low" for r in rows)
    label_conf = defaultdict(Counter)
    for r in rows:
        label_conf[r["label"]][r["rule_confidence"]] += 1
    ent_types = Counter(e["type"] for r in rows for e in r["entities"])
    stats = {
        "raw_total": len(raw),
        "cross_channel_duplicates_dropped": dict(cross_dupes.most_common()),
        "total": len(rows),
        "per_source": dict(per_source.most_common()),
        "per_provider": dict(per_provider.most_common()),
        "per_channel": dict(per_channel.most_common()),
        "per_region": dict(per_region.most_common()),
        "per_month": dict(sorted(per_month.items())),
        "per_label": dict(per_label.most_common()),
        "label_confidence": {k: dict(v) for k, v in label_conf.items()},
        "low_confidence_share": round(low / len(rows), 3) if rows else 0,
        "entities": dict(ent_types.most_common()),
        "with_media": sum(r["has_media"] for r in rows),
    }
    STATS_OUT.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"raw posts: {len(raw)}; cross-channel duplicates dropped: {sum(cross_dupes.values())} {dict(cross_dupes)}")
    print(f"posts: {len(rows)} -> {args.out}")
    for key in ("per_source", "per_provider", "per_channel", "per_region", "per_month", "per_label", "label_confidence", "entities"):
        print(f"\n{key}:")
        for k, v in stats[key].items():
            print(f"  {k:32s} {v}")
    print(f"\nlow-confidence share: {stats['low_confidence_share']:.1%} ({low} of {len(rows)})")


if __name__ == "__main__":
    main()
