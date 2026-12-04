id: T-034c
title: Модель 3c: OCR очередей, интеграция и карточка schedule_image_parser
owner: opencode-q7d2 (CLAIM 2026-12-04 16:35, было free)
status: doing
last_update: 2026-12-04 16:35
area: ml/schedparse/text.py, ml/schedparse/parse.py, ml/models/manifest.json, docs/models/schedule_image_parser.md
depends: T-034a, T-034b
reviewer: ANY
definition of done: OCR очередей и дат работает на card/list-макетах без подмены непрочитанных значений; выход to_schedule_days соответствует CONTRACTS и содержит kind=photo, confidence и notes; модель и preprocessing зарегистрированы в manifest; карточка содержит данные, лицензии, размер, честные метрики real test и ограничения; серверный/клиентский запуск согласован с владельцем T-035; полные тесты и ruff зелёные.
notes: Часть родительской T-034. Цель 97 процентов ячеек на real test не скрывать, если не достигнута. Изменения server/app только по отдельной договорённости с владельцами T-035.
progress:
  - сделано: CLAIM 16:35, замок мой; T-034a (baseline k2x7) done, T-034b (обучение j2f6) идёт на GPU до ~20:00
  - в работе: OCR очередей и дат на card/list-макетах (ml/schedparse/text.py - там каркас r5t9; текст читается digits.onnx, он уже выгружен v8n4) - CPU-работа, GPU не трогаю
  - следующий шаг: когда j2f6 отдаст T-034b - экспорт table_seg (export_onnx.py table_seg готов), регистрация в manifest, карточка с честными метриками real test (цель 97 % - если не достигнута, писать как есть), согласование запуска с владельцем T-035
  - подводные камни: OCR не должен подменять непрочитанные значения (честный None/notes); manifest и карточку согласовать с b6k2 (он вел таблицу провайдеров); изменения server/app - только по договорённости с владельцем T-035 (это я сам, T-035 в финальном ревью у n7k4)
