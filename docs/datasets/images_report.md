# Отчёт image-hunter: реальные изображения из открытых источников

Задача T-064, исполнитель h7w2. Обновлено 2026-12-03T06:20:20+02:00 скриптом `ml/datasets/scraping/report.py`. Все числа - после просмотра глазами, удаления дублей и проверки лиц, то есть то, что реально попало в манифесты.

Манифесты: `ml/datasets/device_type/manifest_hunter.csv` (D1, колонки `ml/DATA_CONTRACT.md`), `ml/datasets/charge_display/manifest_hunter.csv` (D2b), кандидаты D2 для разметки `ml/datasets/scraping/d2_candidates.csv`. Атрибуция: `docs/datasets/attribution_hunter.md`. Как собрано: `ml/datasets/scraping/README.md`.

## D1: тип устройства

| Класс | Есть | Минимум к 6 дек | Цель к 10 дек | train / val / test | Студийных | Тёмных |
|---|---|---|---|---|---|---|
| powerbank | 50 | 150 | 500 | 31 / 12 / 7 | 5/50 | 3 |
| power_station | 0 | 150 | 500 | 0 / 0 / 0 | 0/0 | 0 |
| laptop | 49 | 100 | 300 | 39 / 1 / 9 | 0/49 | 2 |
| smartphone | 6 | 100 | 300 | 5 / 1 / 0 | 1/6 | 0 |
| tablet | 3 | 50 | 200 | 3 / 0 / 0 | 0/3 | 1 |
| router | 39 | 100 | 300 | 33 / 3 / 3 | 3/39 | 2 |
| ups | 4 | 80 | 250 | 4 / 0 / 0 | 0/4 | 0 |
| rechargeable_lamp | 9 | 80 | 250 | 7 / 0 / 2 | 3/9 | 1 |
| battery_12v | 22 | 50 | 200 | 19 / 1 / 2 | 0/22 | 1 |
| other | 61 | 100 | 300 | 57 / 0 / 4 | 0/61 | 2 |

Всего D1: 243, групп (автор или съёмочная сессия): 126. Сплит по группам, поэтому при малом числе групп доли могут отличаться от 70/15/15.

## D2: индикаторы заряда

| Набор | Есть | Минимум | Цель | Примечание |
|---|---|---|---|---|
| led_indicator (кандидаты) | 6 | 100 | 400 | кадры для разметки полосы и числа горящих |
| display_percent (кандидаты) | 0 | 100 | 400 | кадры для разметки экрана и числа |
| display_percent, реальный тест LCD | 55 | - | - | HF chakibmed/bp-monitor-seven-segment (MIT): тонометр, не наш класс, только проверка чтения семисегментных цифр, весь набор в test |

## По источникам и лицензиям

| Источник | Скачано | В манифесте D1 |
|---|---|---|
| фото Flickr CC BY 2.0 из parquet CommonCatalog CC-BY на Hugging Face (найдены по тегам YFCC15M и по подписям) | 764 | 153 |
| HF GIZ/e-waste-dataset-COCO-labels (CC BY 4.0) | 445 | 90 |

Лицензии использованных файлов: CC-BY-2.0 - 153, CC-BY-4.0 - 90.

## Отбраковано и почему

| Этап | Сколько |
|---|---|
| review | 960 |
| dedup | 6 |

| Причина | Сколько |
|---|---|
| same object as another kept image | 186 |
| partial, sliver, blurred or too small | 182 |
| person, face or body part in frame | 107 |
| no lamp in frame (light painting, night scene, other object) | 69 |
| battery is a small part | 69 |
| no charge indicator (screen, TV, screenshot, other object) | 40 |
| product box, advert or packaging | 25 |
| no router or router too small (room, desk, other object) | 24 |
| not a power bank (other object, scene, store, DIY circuit) | 23 |
| not a power bank (other object, scene, food, store, screenshot) | 19 |
| no rechargeable lamp in frame (paper lantern, light painting, other object) | 18 |
| no lamp (emergency vehicles, scene, light painting, sign) | 17 |

## Что не используем и почему

- Openverse: robots.txt `Disallow: /v1/images/` для всех и `Disallow: /` для anthropic-ai. 2 декабря до проверки ушло 89 запросов к API, картинки не скачивались, всё полученное удалено.
- Pexels и Pixabay: ClaudeBot `Disallow: /`; api.pexels.com закрыт для всех. Roboflow Universe: скачивание датасетов закрыто для всех.
- Flickr CDN (live.staticflickr.com, farmN.staticflickr.com): 3 декабря ответил нашему User-Agent `403 Forbidden by administrative rules`. Около 30-40 запросов, все 403, картинок нет; хосты записаны как закрытые, User-Agent не меняли. Flickr API: robots.txt api.flickr.com закрыт для `*`, ключ (N-12) снят. Поэтому Megalith-10m (картинки только на Flickr CDN, архив на HF - 959 tar по 1,9 ГБ без индекса) не используем.
- Датасеты без явной лицензии, с NC или ND, а также собранные из магазинов (например, имена файлов с ASIN Amazon).

## Что дальше

- Источники image-hunter для современных павербанков и зарядных станций исчерпаны: в CommonCatalog и YFCC фото до 2014 года, станций там 0 годных, а Megalith (2024) доступен только через Flickr CDN, который нам отказал.
- Классы powerbank, power_station, ups и все D2 по-прежнему ниже минимума. Их добирает d7n4 из Wikimedia Commons; дубли между источниками убираются по pHash. Синтетику D2 делает ml-vision.
- Дальше: по запросу ml-vision - добор классов, где модель ошибается, из уже найденных кандидатов (тысячи непросмотренных подписей), и проверка 10 % разметки D2 исполнителем d7n4.
