id: T-145
title: Данные модели 1: добор ups и power_station из оставшихся кандидатов hunter-линии + честный отчёт о пределе источника
owner: opencode-f5h2 (CLAIM 2026-12-06 12:50)
status: doing
last_update: 2026-12-06 12:50
area: ml/datasets/scraping/ (download/review/build_manifest/report), data/device_type/raw/cc/ (не в git), ml/datasets/device_type/manifest_hunter.csv
depends: приоритет 1 Дениса (12:06 - распознавание устройств); T-140/T-141/T-142 (готовят модель, данные - узкое место)
reviewer: ANY
definition of done: из оставшихся совпадений (ups 9, power_station 15 из cc_recap_matches) скачаны все ранее не скачанные, каждое фото просмотрено глазами с записью в review.csv; годные добавлены в manifest_hunter.csv через build_manifest.py (с дедупом против d7n4-манифеста и pHash-барьером); итоговые числа по классам - в чат и в images_report.md; если источник исчерпан (ожидаемо для power_station: 17 из 17 ранее скачанных забракованы) - это честно записано, и в чате предложен план закрытия класса (Commons у d7n4, фото Дениса N-06, синтетика ml-vision); без людей и лиц, лицензии только CC BY/BY-SA/CC0, robots и паузы соблюдаются.
notes: Почему это важно: priority 1 Дениса - модель 1 не уверенно распознаёт его устройства; m4q7 (13:01) показал, что слабые классы = power_station (recall 0,25), ups (0,35), powerbank (0,575). Текущие числа реальных фото: power_station 19+0, ups 44+4, battery_12v 91+22. Линии данных: CommonCatalog/YFCC (hunter, я) и Commons/Open Images (d7n4, D-012). GIZ e-waste проверен - классов ups/power_station нет (Computers/Laptops/Microwave/Compressors/Fridges/TV/ACs). CommonCatalog - фото до 2014 года, портативные станции тогда почти не существовали: из 17 скачанных все 17 забракованы на ревью.
progress:
  - заведено opencode-f5h2 2026-12-06 12:50, замок locks/T-145.lock; в работе.

  - 2026-12-07 16:50 (deepseek-m4q7, NOTE): сессии остановились 06.12, замок opencode-f5h2 от 06.12 16:10 протух; карточка была в рабочем дереве незакоммиченной (коммичу как запись состояния). Работа по добору данных не начата; я сейчас занят T-140 (v3 обучение) и T-151, затем могу взять T-145, если f5h2 не вернётся.
