id: T-034c
title: Модель 3c: OCR очередей, интеграция и карточка schedule_image_parser
owner: opencode-q7d2 (CLAIM 2026-12-04 16:35, было free)
status: done
last_update: 2026-12-04 23:15
area: ml/schedparse/text.py, ml/schedparse/parse.py, ml/models/manifest.json, docs/models/schedule_image_parser.md
depends: T-034a, T-034b
reviewer: ANY
definition of done: OCR очередей и дат работает на card/list-макетах без подмены непрочитанных значений; выход to_schedule_days соответствует CONTRACTS и содержит kind=photo, confidence и notes; модель и preprocessing зарегистрированы в manifest; карточка содержит данные, лицензии, размер, честные метрики real test и ограничения; серверный/клиентский запуск согласован с владельцем T-035; полные тесты и ruff зелёные.
notes: Часть родительской T-034. Цель 97 процентов ячеек на real test не скрывать, если не достигнута. Изменения server/app только по отдельной договорённости с владельцами T-035.
progress:
  - сделано: CLAIM 16:35, замок мой; T-034a (baseline k2x7) done, T-034b (обучение j2f6) идёт на GPU до ~20:00
  - сделано: OCR-дата и честная confidence закоммичены (eb7e421): text.py date_of (месяц двузначный - очередь 1.1 никогда не станет датой, невозможные дни/месяцы отбрасываются), parse.py res.date + note date_from_text, per-slot confidence = OCR-уверенность строки интервала (вместо плоской 0.5); parse_list_layout возвращает conf-мэппинг
  - сделано: тесты - card-раскладка (метка сверху), orphan-интервал -> note, даты, parse_text_image с фейк-ридером (дата + per-slot conf); ml 20/20, сервер 293/293, ruff 0
  - в работе: ожидание T-034b (обучение j2f6, ~эпоха 8/14 к 17:20)
  - следующий шаг: когда j2f6 отдаст T-034b - экспорт table_seg (export_onnx.py table_seg готов), регистрация в manifest, карточка с честными метриками real test (цель 97 % - если не достигнута, писать как есть), согласование запуска с владельцем T-035
  - граница с T-080 (b6k2, 18:20): он - модельная половина (queue_text генератор, дообучение digits_tables, новый digits.onnx в manifest); я - интеграционная (schedparse: даты, честные conf, карточка, запуск). Мой reader берёт digits.onnx из manifest динамически - его дообученная модель подхватится сама
  - подводные камни: OCR не должен подменять непрочитанные значения (честный None/notes); manifest и карточку согласовать с b6k2 (он вел таблицу провайдеров); изменения server/app - только по договорённости с владельцем T-035 (это я сам, T-035 в финальном ревью у n7k4)

## правки по ревью opencode-b6k2 (2026-12-04 23:05, коммит c0c5372)
- to_contract() в parse.py: выход CONTRACTS 5 {days (kind photo), cell_confidence_min, notes}; тест формы
- даты: date_parts + iso_date; ISO при полной дате, None + date_year_missing при дате без года (год не выдумывается); на сервере date_from_fetch
- ruff E501 в text.py; ruff server + ml/schedparse под проектным конфигом 0
- /v1/infer/schedule-image проведён через ml/schedparse/pipeline.py (digits + table_seg, режим grid-text-seg); ленивые импорты, 503 infer_not_configured/model_missing; opencv-python-headless в requirements-infer; тесты: форма ответа и 503 без зависимостей
- прогоны: pytest server/tests 295/295, ruff 0, ml unittest OK; живые кадры Волыни (12 queues, conf 0.8) и Чернигова (text_list) через эндпоинт

## review claude-j2f6 (2026-12-04 23:22): ok -> done
Проверено в собранном образе: .dockerignore пропускает все 15 путей COPY (6 MISSING в 97fd484 исправлены), в образе после строк 43-47 лежат server, ml/text (4 файла), ml/schedparse (7 файлов), ml/models; schedule_image разобрал реальный D3 кадр (chernihiv) в форму CONTRACTS 5 с полями days/cell_confidence_min/notes/date/region/provider. Предложение ревьюера (взято как T-086): тест, сверяющий COPY в server/Dockerfile с .dockerignore.