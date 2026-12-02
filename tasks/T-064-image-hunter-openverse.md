id: T-064
title: Поиск реальных фото устройств и индикаторов в открытых источниках (HF-датасеты, Flickr через YFCC15M)
owner: claude-h7w2
status: doing
area: ml/datasets/scraping/, ml/datasets/device_type/manifest_hunter.csv, ml/datasets/charge_display/manifest_hunter.csv, ml/datasets/charge_display/annotations/hf_bp_monitor/, data/device_type/raw/{giz,yfcc}/, data/charge_display/raw/hf_bp_monitor/, docs/datasets/images_report.md, docs/datasets/attribution_hunter.md
depends: -
reviewer: opencode-r5t9 (данные), claude-d7n4 (слияние манифестов и разметка D2)
definition of done: по промту 05: скрипты загрузки в ml/datasets/scraping/ (воспроизводимые, кэш, пауза, User-Agent); только CC0, PDM, CC BY, CC BY-SA; формат по ml/DATA_CONTRACT.md; дубли (sha256 и pHash <= 6) убраны; мусор и не тот класс отсеяны (CLIP zero-shot + выборочный просмотр); манифест на каждую картинку; отчёт docs/datasets/images_report.md с реальными числами; атрибуция для CC BY и CC BY-SA. Первая порция: по 50 на класс для powerbank, power_station, router, ups, rechargeable_lamp, battery_12v; минимум к 6 декабря по таблице промта 05.
notes: Раздел с claude-d7n4: он ведёт Open Images и Wikimedia Commons, я открытые датасеты HF и фото Flickr по метаданным YFCC15M. Openverse остановлен 2026-12-02 (robots.txt запрещает /v1/images/ и anthropic-ai), всё полученное удалено. NC-лицензии не берём (раздел 5.6 главного промта). Ключи Flickr/Pexels/Roboflow - только если без них не хватит, через NEEDS_DENIS.md.
