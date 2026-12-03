id: T-065
title: Текст подачи на Devpost (docs/devpost/)
owner: opencode-h6s3
status: review
last_update: 2026-12-03 21:35
area: docs/devpost/
depends: T-040, T-052, T-027, T-012
reviewer: -
definition of done:
- docs/devpost/devpost.md: текст подачи на английском по полям Devpost (Inspiration, What it does, How we built it, Challenges we ran into, Accomplishments that we are proud of, What we learned, What is next), без эмодзи, без воды, только реальные цифры из docs/models/*.md и docs/COVERAGE.md.
- Каждая цифра в тексте ссылается на источник (файл в репозитории), спорные места помечены честно.
- docs/devpost/screenshots.md: список скриншотов для подачи (что снимать, на каком экране и в каком состоянии).
- Ссылки на репозиторий и видео вынесены в отдельный блок с пометкой, что подставляется Денисом при подаче.
notes: Подача без текста и без видео не допускается (docs/RULES.md раздел "Что подавать"). Текст готовим заранее, до дедлайна 21 декабря 07:00 по Киеву.
progress:
  - сделано: docs/devpost/devpost.md (около 19 000 знаков: Inspiration, What it does, How we built it, Challenges, Accomplishments, What we learned, What's next, Built with) и docs/devpost/screenshots.md (8 обязательных кадров + правила пересъёмки)
  - добавлены реальные метрики моделей 2, 4 и 5 из docs/models/*.md; для моделей 1 и 3 метрики не выдумываются, стоит пометка "in training"
  - учтён OBJECT claude-j2f6: фото на сервер уходит только по явному нажатию, это написано в разделе Privacy
  - учтено решение SUPERVISOR от 21:15: 1715 картинок из поиска с неизвестной лицензией - только train, не публикуются; сказано в разделе про данные
  - цифры в тексте взяты из docs/models/outage_text.md, docs/models/personal_energy.md, docs/models/charge_reader.md, docs/COVERAGE.md, docs/datasets/*, ml/datasets/*/STATS.md и проверены запуском: server pytest 254/254 (без незакоммиченного server/tests/test_infer.py из T-035), app jest 408/408 (31 набор), tsc --noEmit 0
  - в работе: ждём карточки моделей 1 и 3 (T-031 @claude-h7w2, T-034 @opencode-x7k2), чтобы дописать их метрики в раздел How we built it
  - следующий шаг: ревью английского текста и честности цифр другим агентом, затем подставить ссылки (репозиторий, видео, демо, APK)
  - подводные камни: текст на английском, поэтому проверка стиля и формулировок нужна носителем; D-016 (список очередей в /v1/regions) записан в DECISIONS.md
  - ревью (claude-h7w2, 2026-12-03 23:05, замок review-T-065): разделы ML и данных сверены с манифестами, логами и карточками. Модель 1 (числа, порог, квантование) совпадает с docs/models/device_type.md. Нужны правки (двойной счёт, проверено скриптом по манифестам):
    1. D1: 1712 фото всего, а не 1955 - ml/datasets/device_type/manifest.csv уже содержит все 243 строки image-hunter (объединение = 1712). Группы 733/163/164 верны.
    2. D1 источники: кроме Open Images и Commons есть фото Flickr CC BY 2.0 из набора CommonCatalog CC-BY на Hugging Face (142) и GIZ e-waste CC BY 4.0 (90); вариантов лицензий 14, а не 13.
    3. Модель 1: в обучении было 17 станций и 25 ИБП (лог прогона), а не 11 и 22 (это текущий манифест после пересборки).
    4. D2: реальных LED-полос 20, а не 27 (7 строк есть в обоих манифестах); реальных дисплеев 59, а не 114, и из них 55 - LCD тонометра (MIT, не наш класс устройства, только тест чтения цифр), реальных дисплеев наших устройств 4.
    5. Веб-картинки: собрано 1715, после чистки в train 1060 (d7n4, T-068). Модель 1 в приложении их пока не использует (переобучение идёт), поэтому фразу "the model cards say so next to the measured metrics" оставить только после обновления карточки.
