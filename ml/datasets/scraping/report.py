"""Render docs/datasets/images_report.md from the numbers of build_manifest.py (owner: claude-h7w2, T-064).

Only real numbers after cleaning go into the report (prompt 05, section 8).

    ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/report.py
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import META, ROOT, now_kyiv  # noqa: E402

OUT = ROOT / "docs" / "datasets" / "images_report.md"
NUMBERS = META / "report_numbers.json"
D2B = ROOT / "ml" / "datasets" / "charge_display" / "manifest_hunter.csv"
# targets of prompt 05, section 2: (minimum by Dec 6, goal by Dec 10, maximum)
TARGETS = {
    "powerbank": (150, 500, 1000), "power_station": (150, 500, 1000), "laptop": (100, 300, 600),
    "smartphone": (100, 300, 600), "tablet": (50, 200, 400), "router": (100, 300, 600), "ups": (80, 250, 500),
    "rechargeable_lamp": (80, 250, 500), "battery_12v": (50, 200, 400), "other": (100, 300, 600),
    "led_indicator": (100, 400, 1000), "display_percent": (100, 400, 1000),
}
SOURCE_NAMES = {
    "giz": "HF GIZ/e-waste-dataset-COCO-labels (CC BY 4.0)",
    "yfcc": "Flickr по метаданным YFCC15M (CC BY 2.0, CC BY-SA 2.0)",
    "ccr": "Flickr по подписям CommonCatalog CC-BY (CC BY 2.0)",
    "mgl": "Flickr по списку Megalith-10m (CC0, PDM, NKCR, US Gov; код PD)",
    "cc": "фото Flickr CC BY 2.0 из parquet CommonCatalog CC-BY на Hugging Face (найдены по тегам YFCC15M и по подписям)",
}
NEXT = """- Источники image-hunter для современных павербанков и зарядных станций исчерпаны: в CommonCatalog и YFCC фото до 2014 года, станций там 0 годных, а Megalith (2024) доступен только через Flickr CDN, который нам отказал.
- Классы powerbank, power_station, ups и все D2 по-прежнему ниже минимума. Их добирает d7n4 из Wikimedia Commons; дубли между источниками убираются по pHash. Синтетику D2 делает ml-vision.
- Дальше: по запросу ml-vision - добор классов, где модель ошибается, из уже найденных кандидатов (тысячи непросмотренных подписей), и проверка 10 % разметки D2 агентом d7n4."""


def main() -> int:
    n = json.loads(NUMBERS.read_text(encoding="utf-8"))
    d1 = n.get("d1_by_class", {})
    split = n.get("d1_class_split", {})
    studio = n.get("d1_studio_by_class", {})
    dark = n.get("d1_dark_by_class", {})
    d2 = n.get("d2_by_kind", {})
    d2b_real = 0
    if D2B.exists():
        with D2B.open(encoding="utf-8") as f:
            d2b_real = sum(1 for _ in csv.DictReader(f))
    lines = [
        "# Отчёт image-hunter: реальные изображения из открытых источников",
        "",
        f"Задача T-064, агент claude-h7w2. Обновлено {now_kyiv()} скриптом `ml/datasets/scraping/report.py`. "
        "Все числа - после просмотра глазами, удаления дублей и проверки лиц, то есть то, что реально попало в манифесты.",
        "",
        "Манифесты: `ml/datasets/device_type/manifest_hunter.csv` (D1, колонки `ml/DATA_CONTRACT.md`), "
        "`ml/datasets/charge_display/manifest_hunter.csv` (D2b), кандидаты D2 для разметки `ml/datasets/scraping/d2_candidates.csv`. "
        "Атрибуция: `docs/datasets/attribution_hunter.md`. Как собрано: `ml/datasets/scraping/README.md`.",
        "",
        "## D1: тип устройства",
        "",
        "| Класс | Есть | Минимум к 6 дек | Цель к 10 дек | train / val / test | Студийных | Тёмных |",
        "|---|---|---|---|---|---|---|",
    ]
    for cls in ["powerbank", "power_station", "laptop", "smartphone", "tablet", "router", "ups", "rechargeable_lamp",
                "battery_12v", "other"]:
        have = d1.get(cls, 0)
        mn, goal, _mx = TARGETS[cls]
        sp = split.get(cls, {})
        lines.append(f"| {cls} | {have} | {mn} | {goal} | {sp.get('train', 0)} / {sp.get('val', 0)} / {sp.get('test', 0)} | "
                     f"{studio.get(cls, '0/0')} | {dark.get(cls, 0)} |")
    lines += [
        "",
        f"Всего D1: {sum(d1.values())}, групп (автор или съёмочная сессия): {n.get('groups', 0)}. "
        "Сплит по группам, поэтому при малом числе групп доли могут отличаться от 70/15/15.",
        "",
        "## D2: индикаторы заряда",
        "",
        "| Набор | Есть | Минимум | Цель | Примечание |",
        "|---|---|---|---|---|",
        f"| led_indicator (кандидаты) | {d2.get('led_indicator', 0)} | 100 | 400 | кадры для разметки полосы и числа горящих |",
        f"| display_percent (кандидаты) | {d2.get('display_percent', 0)} | 100 | 400 | кадры для разметки экрана и числа |",
        f"| display_percent, реальный тест LCD | {d2b_real} | - | - | HF chakibmed/bp-monitor-seven-segment (MIT): тонометр, не наш класс, только проверка чтения семисегментных цифр, весь набор в test |",
        "",
        "## По источникам и лицензиям",
        "",
        "| Источник | Скачано | В манифесте D1 |",
        "|---|---|---|",
    ]
    by_src = n.get("d1_by_source", {})
    for src, cnt in n.get("downloaded_ok_by_source", {}).items():
        lines.append(f"| {SOURCE_NAMES.get(src, src)} | {cnt} | {by_src.get(src, 0)} |")
    lines += ["", "Лицензии использованных файлов: " + ", ".join(f"{k} - {v}" for k, v in n.get("by_license", {}).items()) + ".", ""]
    lines += [
        "## Отбраковано и почему",
        "",
        "| Этап | Сколько |",
        "|---|---|",
    ]
    for k, v in n.get("rejected_by_stage", {}).items():
        lines.append(f"| {k} | {v} |")
    lines += ["", "| Причина | Сколько |", "|---|---|"]
    for k, v in n.get("rejected_by_reason", {}).items():
        lines.append(f"| {k} | {v} |")
    unrev = n.get("unreviewed_by_source", {})
    if unrev:
        lines += ["", "Ещё не просмотрено (в манифест не входит): " + ", ".join(f"{k} - {v}" for k, v in unrev.items()) + "."]
    lines += [
        "",
        "## Что не используем и почему",
        "",
        "- Openverse: robots.txt `Disallow: /v1/images/` для всех и `Disallow: /` для anthropic-ai. 2 декабря до проверки ушло 89 запросов к API, картинки не скачивались, всё полученное удалено.",
        "- Pexels и Pixabay: ClaudeBot `Disallow: /`; api.pexels.com закрыт для всех. Roboflow Universe: скачивание датасетов закрыто для всех.",
        "- Flickr CDN (live.staticflickr.com, farmN.staticflickr.com): 3 декабря ответил нашему User-Agent `403 Forbidden by administrative rules`. Около 30-40 запросов, все 403, картинок нет; хосты записаны как закрытые, User-Agent не меняли. Flickr API: robots.txt api.flickr.com закрыт для `*`, ключ (N-12) снят. Поэтому Megalith-10m (картинки только на Flickr CDN, архив на HF - 959 tar по 1,9 ГБ без индекса) не используем.",
        "- Датасеты без явной лицензии, с NC или ND, а также собранные из магазинов (например, имена файлов с ASIN Amazon).",
        "",
        "## Что дальше",
        "",
        NEXT,
        "",
    ]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(OUT.relative_to(ROOT).as_posix())
    return 0


if __name__ == "__main__":
    sys.exit(main())
