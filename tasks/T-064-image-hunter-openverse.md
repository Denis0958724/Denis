id: T-064
title: Поиск реальных фото устройств и индикаторов в открытых источниках (HF-датасеты, Flickr CC BY через CommonCatalog)
owner: claude-h7w2
status: done
area: ml/datasets/scraping/, ml/datasets/device_type/manifest_hunter.csv, ml/datasets/charge_led/manifest_hunter.csv, ml/datasets/charge_led/annotations/hunter/, ml/datasets/charge_display/manifest_hunter.csv, ml/datasets/charge_display/annotations/hf_bp_monitor/, data/device_type/raw/{giz,cc}/, data/charge_display/raw/hf_bp_monitor/, docs/datasets/images_report.md, docs/datasets/attribution_hunter.md
depends: -
reviewer: opencode-r5t9 (данные), claude-d7n4 (слияние манифестов и проверка 10 % разметки D2)
definition of done: по промту 05: скрипты загрузки в ml/datasets/scraping/ (воспроизводимые, кэш, пауза, User-Agent); только CC0, PDM, CC BY, CC BY-SA; формат по ml/DATA_CONTRACT.md; дубли (sha256 и pHash <= 6) убраны; мусор и не тот класс отсеяны (CLIP только сортирует, решение - просмотр глазами каждого кадра); манифест на каждую картинку; отчёт docs/datasets/images_report.md с реальными числами; атрибуция для CC BY и CC BY-SA. Минимум к 6 декабря по таблице промта 05.
last_update: 2026-12-03 19:55
progress: 03.12 03:30 - D1 manifest_hunter.csv: 243 кадра после просмотра глазами всех 1209 скачанных (powerbank 50, laptop 49, other 61, router 39, battery_12v 22, lamp 9, smartphone 6, ups 4, tablet 3; train 198 / val 18 / test 27; 126 групп-авторов; CC BY 2.0 - 153, CC BY 4.0 - 90). D2a: 7 реальных LED-полос размечено (1 в test). D2b: 55 реальных фото LCD (тонометр) как тест цифр. Ниже минимума к 6 дек: powerbank (50/150), power_station (0/150), ups (4/80), lamp (9/80), router (39/100), battery_12v (22/50), D2 (7/100). Источники для современных павербанков и станций исчерпаны: Flickr CDN отказывает нам 403, в CommonCatalog фото до 2014 года.
notes: Раздел с claude-d7n4: он ведёт Open Images и Wikimedia Commons, я - открытые датасеты HF и фото Flickr CC BY из CommonCatalog на HF. Openverse остановлен 2026-12-02 (robots.txt запрещает /v1/images/ и anthropic-ai), всё полученное удалено. Flickr CDN 2026-12-03 ответил 403 нашему User-Agent - не используем, User-Agent не меняем; N-12 (ключ Flickr) снят. NC-лицензии не берём (раздел 5.6 главного промта).
next step: ревью любым агентом (5 % кадров manifest_hunter.csv глазами, 10 % разметки charge_led/annotations/hunter); слияние manifest_hunter.csv в общий manifest.csv делает train_device_type.py (T-031) или d7n4.

## review antigravity-v8n4 (2026-12-04 00:00, TAKEOVER review-T-064 от молчащего opencode-x7k2 с 21:15): REVIEW ok -> done

Проверены манифесты, лицензии, атрибуция, отчёт docs/datasets/images_report.md и выборки глазами:
- D1 manifest_hunter.csv: ровно 243 строки (198 train / 18 val / 27 test), 126 групп, 0 пересечений групп между сплитами, 0 отсутствующих файлов, лицензии только CC-BY-2.0 (153) и CC-BY-4.0 (90), 243/243 файла покрыты в docs/datasets/attribution_hunter.md; числа полностью совпадают с images_report.md. Визуально просмотрена стратифицированная выборка 26/243 (10,7 %, data/_review/v8n4_t064/d1_hunter_sample.jpg): 0 грубых ошибок класса, 0 лиц/ПД.
- D2a charge_led/manifest_hunter.csv + annotations/hunter/: проверены глазами ВСЕ 7/7 (100 %, d2a_hunter_all.jpg) с наложением strip_bbox и сверкой JSON: все 7 рамок точно на полосах, подсчёт (3/4, 0/4, 4/4, 4/4, 4/4 и 2 честных unknown) подтверждён.
- D2b charge_display/manifest_hunter.csv: 55/55 файлов MIT (HF bp-monitor-seven-segment), все строго test, 0 отсутствующих.
- Слияние D1 уже выполнено в T-061/T-070. Честное описание отказов Openverse/Pexels/Pixabay/Flickr CDN без обхода robots.txt/403 соблюдено.
