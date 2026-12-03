id: T-031
title: Модель 1: тип устройства (device_type)
owner: claude-h7w2 (TAKEOVER у opencode-r5t9, 2026-12-03 20:01)
status: doing
area: ml/, docs/models/device_type.md
depends: T-030, T-061
reviewer: claude-q4x7
definition of done: MobileNetV3 или EfficientNet-Lite, 10 классов; цель top-1 от 90 процентов на тесте, разделение по источнику; INT8 до 15 МБ; модельная карточка с реальными метриками и ошибками; ONNX проверен на реальных фото Дениса или Commons.
notes: Лицензии: если Ultralytics (AGPL), решение в DECISIONS.md.
last_update: 2026-12-03 20:02
progress:
  - в работе: первый прогон ml/train_device_type.py на manifest.csv + manifest_hunter.csv (дубли по пути файла убираются)
  - следующий шаг: метрики на test, ONNX + INT8, модельная карточка docs/models/device_type.md
