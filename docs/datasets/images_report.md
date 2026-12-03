# Отчёт image-hunter: реальные изображения из открытых источников

Задача T-064, агент claude-h7w2. Обновлено 2026-12-03T03:45:23+02:00 скриптом `ml/datasets/scraping/report.py`. Все числа - после просмотра глазами, удаления дублей и проверки лиц, то есть то, что реально попало в манифесты.

Манифесты: `ml/datasets/device_type/manifest_hunter.csv` (D1, колонки `ml/DATA_CONTRACT.md`), `ml/datasets/charge_display/manifest_hunter.csv` (D2b), кандидаты D2 для разметки `ml/datasets/scraping/d2_candidates.csv`. Атрибуция: `docs/datasets/attribution_hunter.md`. Как собрано: `ml/datasets/scraping/README.md`.

## D1: тип устройства

| Класс | Есть | Минимум к 6 дек | Цель к 10 дек | train / val / test | Студийных | Тёмных |
|---|---|---|---|---|---|---|
| powerbank | 35 | 150 | 500 | 22 / 7 / 6 | 4/35 | 2 |
| power_station | 0 | 150 | 500 | 0 / 0 / 0 | 0/0 | 0 |
| laptop | 45 | 100 | 300 | 36 / 1 / 8 | 0/45 | 1 |
| smartphone | 2 | 100 | 300 | 1 / 1 / 0 | 0/2 | 0 |
| tablet | 1 | 50 | 200 | 1 / 0 / 0 | 0/1 | 1 |
| router | 18 | 100 | 300 | 15 / 1 / 2 | 3/18 | 1 |
| ups | 1 | 80 | 250 | 1 / 0 / 0 | 0/1 | 0 |
| rechargeable_lamp | 6 | 80 | 250 | 4 / 0 / 2 | 3/6 | 1 |
| battery_12v | 3 | 50 | 200 | 2 / 0 / 1 | 0/3 | 0 |
| other | 55 | 100 | 300 | 51 / 0 / 4 | 0/55 | 1 |

Всего D1: 166, групп (автор или съёмочная сессия): 69. Сплит по группам, поэтому при малом числе групп доли могут отличаться от 70/15/15.

## D2: индикаторы заряда

| Набор | Есть | Минимум | Цель | Примечание |
|---|---|---|---|---|
| led_indicator (кандидаты) | 4 | 100 | 400 | кадры для разметки полосы и числа горящих |
| display_percent (кандидаты) | 0 | 100 | 400 | кадры для разметки экрана и числа |
| display_percent, реальный тест LCD | 55 | - | - | HF chakibmed/bp-monitor-seven-segment (MIT): тонометр, не наш класс, только проверка чтения семисегментных цифр, весь набор в test |

## По источникам и лицензиям

| Источник | Скачано | В манифесте D1 |
|---|---|---|
| cc | 374 | 76 |
| HF GIZ/e-waste-dataset-COCO-labels (CC BY 4.0) | 445 | 90 |

Лицензии использованных файлов: CC-BY-2.0 - 76, CC-BY-4.0 - 90.

## Отбраковано и почему

| Этап | Сколько |
|---|---|
| review | 644 |
| dedup | 3 |

| Причина | Сколько |
|---|---|
| same object as another kept image | 186 |
| partial, sliver, blurred or too small | 159 |
| person, face or body part in frame | 93 |
| no lamp in frame (light painting, night scene, other object) | 69 |
| not a power bank (other object, scene, store, DIY circuit) | 23 |
| no rechargeable lamp in frame (paper lantern, light painting, other object) | 18 |
| not a power bank (other object, scene, store) | 17 |
| not a 12 V battery (scene, car, solar panel, advert) | 16 |
| not a router (other object, scene, screenshot, collage) | 14 |
| product box, advert or packaging | 12 |
| not a power bank (camera, scene, room, food) | 10 |
| document, badge, network key or serial label in frame | 8 |

Ещё не просмотрено (в манифест не входит): cc - 6.

## Что не используем и почему

- Openverse: robots.txt `Disallow: /v1/images/` для всех и `Disallow: /` для anthropic-ai. 2 декабря до проверки ушло 89 запросов к API, картинки не скачивались, всё полученное удалено.
- Pexels и Pixabay: ClaudeBot `Disallow: /`; api.pexels.com закрыт для всех. Roboflow Universe: скачивание датасетов закрыто для всех.
- Датасеты без явной лицензии, с NC или ND, а также собранные из магазинов (например, имена файлов с ASIN Amazon).

## Что дальше

- Дождаться ключа Flickr API (NEEDS_DENIS N-12): современные фото павербанков и станций (EcoFlow, Bluetti, Jackery) в YFCC и CommonCatalog почти отсутствуют, их там нет по времени (фото до 2014 года).
- Павербанки, станции, ИБП и аккумуляторы 12 В также добирает d7n4 из Wikimedia Commons; дубли между источниками убираются по pHash.
- После каждой порции - пересборка манифеста, этот отчёт и STATUS в чат.
