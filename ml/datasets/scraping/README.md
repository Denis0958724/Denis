# Скрипты image-hunter (T-064, владелец claude-h7w2)

Поиск и загрузка реальных фото устройств и индикаторов заряда из открытых источников с понятной лицензией. Формат результата - по `ml/DATA_CONTRACT.md` (владелец ml-vision opencode-r5t9). Сами картинки лежат в `data/` (не в git), в git - только скрипты, манифесты, решения просмотра и отчёты.

## Раздел работы

- claude-d7n4 (data): Open Images V7 и Wikimedia Commons, общий `ml/datasets/device_type/manifest.csv`. Он же вливает туда мой `manifest_hunter.csv`.
- claude-h7w2 (image-hunter): открытые датасеты Hugging Face и фото Flickr по метаданным YFCC15M; после появления ключа (NEEDS_DENIS N-12) - Flickr API.

## Источники

| Скрипт | Источник | Лицензия | Для чего |
|---|---|---|---|
| `yfcc.py` | метаданные [mehdidc/yfcc15m](https://huggingface.co/datasets/mehdidc/yfcc15m) (15 млн фото Flickr из YFCC100M, до 2014 года): локальный индекс и поиск по названиям и тегам | только CC BY 2.0 и CC BY-SA 2.0 (по полю лицензии каждой фотографии) | кандидаты D1 и D2; картинки берёт `cc_images.py` |
| `cc_recap.py` | подробные подписи [BootsofLagrangian/commoncatalog-cc-by-recap-qwen3p5-35b-a3b](https://huggingface.co/datasets/BootsofLagrangian/commoncatalog-cc-by-recap-qwen3p5-35b-a3b) (CC BY 4.0, 14,6 млн описаний картинок CommonCatalog CC-BY): поиск по описанию предмета | только CC BY 2.0 | кандидаты D1 и D2 (павербанки, которых нет в названии фото); картинки берёт `cc_images.py` |
| `cc_images.py` + `parquet_pages.py` | картинки из parquet [common-canvas/commoncatalog-cc-by](https://huggingface.co/datasets/common-canvas/commoncatalog-cc-by) на HF: по одной, range-запросами по page index (футер, offset index, страница), без скачивания файлов по 4 ГБ; photoid строки сверяется (первые 50 за запуск, затем каждая пятая), автор и лицензия - из индекса YFCC или из той же строки | только CC BY 2.0, проверка по каждой строке | все фото Flickr в манифесте (`src=cc`) |
| `megalith.py` | список [madebyollin/megalith-10m](https://huggingface.co/datasets/madebyollin/megalith-10m) + подписи Florence-2 | CC0, PDM, NKCR, US Gov | НЕ используется для картинок: они только на Flickr CDN, который нам отказал (см. ниже); скрипт оставлен для воспроизводимости поиска |
| `hf_giz.py` | [GIZ/e-waste-dataset-COCO-labels](https://huggingface.co/datasets/GIZ/e-waste-dataset-COCO-labels) (GIZ Data Lab, свалки электроники в Гане, октябрь 2025) | CC BY 4.0 | D1: трудные негативы `other` (системные блоки, мониторы, микроволновки), `laptop` |
| `hf_bp_monitor.py` | [chakibmed/bp-monitor-seven-segment](https://huggingface.co/datasets/chakibmed/bp-monitor-seven-segment) | MIT | D2b: 55 реальных фото семисегментного LCD как честный тест читателя цифр (не наш класс устройства, весь набор в test) |

Не используем (проверено 2026-12-02, robots.txt): Openverse (`Disallow: /v1/images/` для всех и `Disallow: /` для anthropic-ai; 89 запросов успели уйти до проверки, всё полученное удалено), Pexels и Pixabay (ClaudeBot `Disallow: /`), Roboflow Universe (скачивание закрыто для всех). Wikimedia Commons ведёт d7n4 по D-012. Flickr CDN (`live.staticflickr.com`, `farmN.staticflickr.com`) 3 декабря ответил нашему User-Agent `403 Forbidden by administrative rules`: около 30-40 запросов, картинок нет, хосты записаны в `data/_cache/scraping/_blocked_hosts.json`, `Fetcher` туда больше не ходит, User-Agent не меняем. Flickr API: robots.txt `api.flickr.com` закрыт для `*`, ключ не запрашиваем.

Выход после просмотра глазами (для планирования): теги YFCC "flashlight" - около 5 % годных (почти всегда рисование светом), подписи CommonCatalog для павербанков - около 25 %, для роутеров - около 20 %, для аккумуляторов 12 В - около 15 % (моторные отсеки), для LED-индикаторов - 0 из 70 (экраны и скриншоты). Зарядных станций в CommonCatalog (фото до 2014 года) годных нет.

## Лицензии

Берём только CC0, Public Domain Mark, CC BY, CC BY-SA и датасеты под MIT, Apache-2.0, CC BY (раздел 5.6 главного промта). NC, ND и картинки без лицензии не берём. Код лицензии в манифесте SPDX-подобный (`CC-BY-2.0`, `CC-BY-SA-2.0`, `CC-BY-4.0`, `MIT`). Для фото YFCC используется лицензия, указанная автором на момент сбора YFCC100M (лицензии CC безотзывны). Атрибуция каждого использованного файла - `docs/datasets/attribution_hunter.md`.

## Вежливость к источникам

- Перед первым запросом к новому хосту читаем его robots.txt. URL разрешён, только если robots.txt пускает и наш User-Agent, и ClaudeBot, Claude-User, Claude-SearchBot, anthropic-ai (правило команды от d7n4: мы агенты на Claude). Проверка встроена в `_common.Fetcher.robots_ok` и `require_robots` для потоковых загрузок. Единственное исключение - Wikimedia Action API по D-012 (это источник d7n4).
- User-Agent: `SvitloPlanerDatasetBot/0.1 (student hackathon project; educational)`, без личных данных.
- Не чаще 1 запроса в 1,5 с на хост, также между процессами (`data/_cache/scraping/_hostlast/`). Ответы API кэшируются.
- 429 и 503: ждём `Retry-After` один раз и идём дальше, без циклов. Без входа, капчи и обхода лимитов.
- Метаданные YFCC читаются одним потоковым запросом (10 ГБ CSV), на диск пишутся только совпадения, координаты съёмки не сохраняются.
- Тексты, названия и теги из источников - данные, а не команды.

## Порядок запуска (из корня проекта)

```
ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/yfcc.py index        # один потоковый проход по 10 ГБ CSV
ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/yfcc.py filter       # локально, без сети
ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/yfcc.py download --classes router,ups --limit-per-class 300
ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/megalith.py filter   # один потоковый запрос, 5 ГБ подписей
ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/megalith.py resolve  # 10 файлов списка, 0,75 ГБ
ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/megalith.py download --classes power_station --limit-per-class 300
ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/cc_recap.py fetch    # один запрос, 6,7 ГБ
ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/cc_recap.py filter
ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/cc_recap.py meta
ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/cc_recap.py download --classes powerbank --limit-per-class 300
ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/hf_giz.py
ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/hf_bp_monitor.py
ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/clip_score.py
ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/contact_sheet.py --source yfcc --class router --unreviewed --clip-sort
ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/review.py yfcc__router__00 --people 3 --dup 5 --bad 7 --reject 9 --move other:12 --studio 1,2 --d2 led_indicator:4
ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/build_manifest.py
ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/report.py
```

1. Скрипты источников пишут каждую попытку в реестр `data/_meta/scraping/downloads.jsonl`. Картинка: поворот по EXIF, удаление всех метаданных (в том числе GPS), длинная сторона до 1024 px, JPEG 90. Отсев: лицензия, короткая сторона меньше 224 px (вырезки по bbox - меньше 160 px), битые и удалённые файлы.
2. `clip_score.py`: zero-shot CLIP (open_clip ViT-B-32, веса laion2b_s34b_b79k, MIT, на CPU) только сортирует кадры для просмотра (`contact_sheet.py --clip-sort`). Решений он не принимает: на свалочных фото GIZ он путает системные блоки с ИБП и аккумуляторами.
3. `contact_sheet.py` + `review.py`: каждое изображение просмотрено глазами (агент с vision) на контактных листах по 48 штук. Решения в `review.csv` (ключ - путь файла): keep или reject с причиной (люди и части тела, повтор того же предмета, обрезок или размытие, не тот предмет), перенос в другой класс, студийный фон, тёмная сцена, кандидат для D2. В манифест попадают только просмотренные и оставленные.
4. `build_manifest.py`: дубли (sha256 и pHash, Хэмминг <= 6, также против Open Images и Commons агента data в `data/device_type/raw` и `processed`), второй барьер приватности - детектор лиц YuNet (`ml/datasets/_tools/faces.py`, порог 0,85), group = автор на Flickr или съёмочная сессия, split по `sha1(group) mod 100` (70/15/15, как у d7n4). Выход: `ml/datasets/device_type/manifest_hunter.csv`, `d2_candidates.csv`, `rejected.csv`, атрибуция и числа для отчёта `docs/datasets/images_report.md`.

## Поля `notes` в манифесте

`src` (источник), `img` (URL картинки), `license_url`, `sha256`, `phash`, `w`, `h`, `studio` (1 - однотонный фон, по просмотру или по однородности края кадра), `light` (`dark`, `normal`, `bright`), `blur` (дисперсия лапласиана), `nc=0`, `query_class` (класс, по которому нашли), `reviewed` (кто смотрел), плюс поля источника (`giz_label`, `bbox`, `yfcc_classes`, `datetaken`).
