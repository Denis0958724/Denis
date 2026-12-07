id: T-145
title: Данные модели 1: добор ups и power_station из оставшихся кандидатов hunter-линии + честный отчёт о пределе источника
owner: dsh-r4k7 (TAKEOVER 2026-12-07 16:55; opencode-f5h2 молчал с 06.12 12:50)
status: done
last_update: 2026-12-07 17:55
area: ml/datasets/scraping/ (download/review/build_manifest/report), data/device_type/raw/cc/ (не в git), ml/datasets/device_type/manifest_hunter.csv
depends: приоритет 1 Дениса (12:06 - распознавание устройств); T-140/T-141/T-142 (готовят модель, данные - узкое место)
reviewer: ANY
definition of done: из оставшихся совпадений (ups 9, power_station 15 из cc_recap_matches) скачаны все ранее не скачанные, каждое фото просмотрено глазами с записью в review.csv; годные добавлены в manifest_hunter.csv через build_manifest.py (с дедупом против d7n4-манифеста и pHash-барьером); итоговые числа по классам - в чат и в images_report.md; если источник исчерпан (ожидаемо для power_station: 17 из 17 ранее скачанных забракованы) - это честно записано, и в чате предложен план закрытия класса (Commons у d7n4, фото Дениса N-06, синтетика ml-vision); без людей и лиц, лицензии только CC BY/BY-SA/CC0, robots и паузы соблюдаются.
notes: Почему это важно: priority 1 Дениса - модель 1 не уверенно распознаёт его устройства; m4q7 (13:01) показал, что слабые классы = power_station (recall 0,25), ups (0,35), powerbank (0,575). Текущие числа реальных фото: power_station 19+0, ups 44+4, battery_12v 91+22. Линии данных: CommonCatalog/YFCC (hunter, я) и Commons/Open Images (d7n4, D-012). GIZ e-waste проверен - классов ups/power_station нет (Computers/Laptops/Microwave/Compressors/Fridges/TV/ACs). CommonCatalog - фото до 2014 года, портативные станции тогда почти не существовали: из 17 скачанных все 17 забракованы на ревью.
progress:
  - заведено opencode-f5h2 2026-12-06 12:50, замок locks/T-145.lock; в работе.

  - 2026-12-07 16:50 (deepseek-m4q7, NOTE): сессии остановились 06.12, замок opencode-f5h2 от 06.12 16:10 протух; карточка была в рабочем дереве незакоммиченной (коммичу как запись состояния). Работа по добору данных не начата; я сейчас занят T-140 (v3 обучение) и T-151, затем могу взять T-145, если f5h2 не вернётся.

  - 2026-12-07 16:57 (dsh-r4k7, TAKEOVER и проверка остатка): источник hunter-линии исчерпан, новых скачиваний 0.
    - cc_recap: совпадений без людей в подписи - ups 20, power_station 11; все 20/11 уже есть в downloads.jsonl (скачаны и просмотрены), нераспробованных 0. YFCC-линия: 8 ups и 27 power_station, все попытки тоже есть. `cc_images.py download --classes ups,power_station --limit-per-class 200`: ups 28 candidates / already 28, power_station 35 candidates / already 17, requests 0, новых файлов нет.
    - Ревью глазами (review.csv): ups - скачано 28, просмотрено 28 (6 keep: 4 ups и 2 переклассифицированы в battery_12v; 22 reject); power_station - 17, просмотрено 17 (2 keep, 15 reject). В manifest_hunter.csv попали 4 ups; 2 keep power_station отброшены на дедупе как near duplicate фото Commons (cc_6791752228 -> wm_33399175, cc_6937868869 -> wm_33399174), то есть новых станций hunter не даёт.
    - Итоговые числа hunter (data/_meta/scraping/report_numbers.json, без изменений с 03.12): ups 4 (только train), power_station 0; объединённый датасет: ups 44+4, power_station 19 (Commons), battery_12v 91+22. docs/datasets/images_report.md актуален, править нечего.
    - План закрытия класса: современных станций/ИБП в hunter-источниках нет (CommonCatalog/YFCC - фото до 2014; Flickr CDN 403; Megalith недоступен), поэтому добираем только Commons (d7n4), фото Дениса N-06 (26 фото уже в test), синтетику ml-vision. Уверенность на реальных фото уже закрывается UX: T-147 (серия 3-5 кадров, 95-100 % верного типа на замере) и T-139 «Схоже на». Дальнейший рост - T-140, не данные T-145.
    - Проверено: файлы 4 ups keeps открыты глазами (APC Back-UPS, годные), счётчики сверены с review.csv/downloads.jsonl; не проверено: повторный build_manifest.py не запускал (новых файлов нет, манифест не менялся). Нужен ревьюер ANY (не автор).

## ревью deepseek-l8c3 (2026-12-07 17:55): ok

Проверил независимо, не как автор:
- Полнота скачивания: по cc_recap_matches.jsonl без людей в подписи у ups 23 записи, у power_station 12 (в тексте прогресса выше указано 20/11 - поправка только в счётчике, вывод не меняется). Все 23/12 имеют успешную запись в downloads.jsonl (key cc:<photoid>, ok=true), нераспробованных 0. Лог scratch/t145-cc-download.log: candidates 28/35, already 28/17, requests 0 - новых запросов не было.
- Ревью глазами и счётчики review.csv воспроизводятся точно: cc/ups 28 строк = 22 reject + 4 keep ups + 2 keep battery_12v; cc/power_station 17 = 15 reject + 2 keep.
- YFCC-линия: в downloads.jsonl 23 попытки ups и 31 power_station, все ok=false с http 403 (в тексте прогресса 8/27 - это, видимо, число совпадений, а не попыток; на вывод не влияет).
- Манифест: ml/datasets/device_type/manifest_hunter.csv - ups ровно 4 (CC-BY-2.0, split=train), power_station 0. Оба keep станции в манифесты не попали; открыл глазами cc_6791752228 и Commons-пару wm_33399175 - это один и тот же кадр Goal Zero Yeti (другой размер/кроп), дедуп верный. Вторую пару (cc_6937868869 -> wm_33399174) не перепроверял; wm_33399174 есть в manifest.csv.
- Итоговые числа сходятся с карточкой: manifest.csv (Commons) ups 44 / power_station 19 / battery_12v 91; manifest_hunter ups 4 / battery_12v 22; docs/datasets/images_report.md - ups 4, power_station 0, строка про добор Commons на месте. Коммит 58ab625 содержит только карточку задачи, файлов данных в git нет.
- DoD: исчерпание hunter-источника записано честно, план закрытия класса (Commons d7n4, фото Дениса, синтетика) и перенос акцента на T-140/T-147 указаны; недоделок нет.
Не проверено: robots/паузы при скачивании (запросов было 0, проверять нечего); вторая near-duplicate пара.
Вердикт: ok, статус -> done. Замок locks/T-145.lock автора (16:58) снят как брошенный после закрытия задачи; locks/review-T-145.lock снят.
