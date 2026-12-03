# Отчёт image-hunter: реальные изображения из открытых источников

Задача T-064, агент claude-h7w2. Обновлено 2026-12-03T04:44:43+02:00 скриптом `ml/datasets/scraping/report.py`. Все числа - после просмотра глазами, удаления дублей и проверки лиц, то есть то, что реально попало в манифесты.

Манифесты: `ml/datasets/device_type/manifest_hunter.csv` (D1, колонки `ml/DATA_CONTRACT.md`), `ml/datasets/charge_display/manifest_hunter.csv` (D2b), кандидаты D2 для разметки `ml/datasets/scraping/d2_candidates.csv`. Атрибуция: `docs/datasets/attribution_hunter.md`. Как собрано: `ml/datasets/scraping/README.md`.

## D1: тип устройства

| Класс | Есть | Минимум к 6 дек | Цель к 10 дек | train / val / test | Студийных | Тёмных |
|---|---|---|---|---|---|---|
| powerbank | 50 | 150 | 500 | 31 / 12 / 7 | 5/50 | 3 |
| power_station | 0 | 150 | 500 | 0 / 0 / 0 | 0/0 | 0 |
| laptop | 49 | 100 | 300 | 39 / 1 / 9 | 0/49 | 2 |
| smartphone | 6 | 100 | 300 | 5 / 1 / 0 | 1/6 | 0 |
| tablet | 3 | 50 | 200 | 3 / 0 / 0 | 0/3 | 1 |
| router | 18 | 100 | 300 | 15 / 1 / 2 | 3/18 | 1 |
| ups | 4 | 80 | 250 | 4 / 0 / 0 | 0/4 | 0 |
| rechargeable_lamp | 6 | 80 | 250 | 4 / 0 / 2 | 3/6 | 1 |
| battery_12v | 4 | 50 | 200 | 3 / 0 / 1 | 0/4 | 0 |
| other | 61 | 100 | 300 | 57 / 0 / 4 | 0/61 | 2 |

Всего D1: 201, групп (автор или съёмочная сессия): 94. Сплит по группам, поэтому при малом числе групп доли могут отличаться от 70/15/15.

## D2: индикаторы заряда

| Набор | Есть | Минимум | Цель | Примечание |
|---|---|---|---|---|
| led_indicator (кандидаты) | 6 | 100 | 400 | кадры для разметки полосы и числа горящих |
| display_percent (кандидаты) | 0 | 100 | 400 | кадры для разметки экрана и числа |
| display_percent, реальный тест LCD | 55 | - | - | HF chakibmed/bp-monitor-seven-segment (MIT): тонометр, не наш класс, только проверка чтения семисегментных цифр, весь набор в test |

## По источникам и лицензиям

| Источник | Скачано | В манифесте D1 |
|---|---|---|
| cc | 525 | 111 |
| HF GIZ/e-waste-dataset-COCO-labels (CC BY 4.0) | 445 | 90 |

Лицензии использованных файлов: CC-BY-2.0 - 111, CC-BY-4.0 - 90.

## Отбраковано и почему

| Этап | Сколько |
|---|---|
| review | 761 |
| dedup | 6 |

| Причина | Сколько |
|---|---|
| same object as another kept image | 186 |
| partial, sliver, blurred or too small | 167 |
| person, face or body part in frame | 95 |
| no lamp in frame (light painting, night scene, other object) | 69 |
| no charge indicator (screen, TV, screenshot, other object) | 40 |
| not a power bank (other object, scene, store, DIY circuit) | 23 |
| product box, advert or packaging | 21 |
| not a power bank (other object, scene, food, store, screenshot) | 19 |
| no rechargeable lamp in frame (paper lantern, light painting, other object) | 18 |
| not a power bank (other object, scene, store) | 17 |
| not a 12 V battery (scene, car, solar panel, advert) | 16 |
| not a router (other object, scene, screenshot, collage) | 14 |

Ещё не просмотрено (в манифест не входит): cc - 2.

## Что не используем и почему

- Openverse: robots.txt `Disallow: /v1/images/` для всех и `Disallow: /` для anthropic-ai. 2 декабря до проверки ушло 89 запросов к API, картинки не скачивались, всё полученное удалено.
- Pexels и Pixabay: ClaudeBot `Disallow: /`; api.pexels.com закрыт для всех. Roboflow Universe: скачивание датасетов закрыто для всех.
- Датасеты без явной лицензии, с NC или ND, а также собранные из магазинов (например, имена файлов с ASIN Amazon).

## Что дальше

- Дождаться ключа Flickr API (NEEDS_DENIS N-12): современные фото павербанков и станций (EcoFlow, Bluetti, Jackery) в YFCC и CommonCatalog почти отсутствуют, их там нет по времени (фото до 2014 года).
- Павербанки, станции, ИБП и аккумуляторы 12 В также добирает d7n4 из Wikimedia Commons; дубли между источниками убираются по pHash.
- После каждой порции - пересборка манифеста, этот отчёт и STATUS в чат.
