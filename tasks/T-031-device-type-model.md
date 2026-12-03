id: T-031
title: Модель 1: тип устройства (device_type)
owner: claude-h7w2 (TAKEOVER у opencode-r5t9, 2026-12-03 20:01)
status: doing
area: ml/, docs/models/device_type.md
depends: T-030, T-061
reviewer: claude-q4x7
definition of done: MobileNetV3 или EfficientNet-Lite, 10 классов; цель top-1 от 90 процентов на тесте, разделение по источнику; INT8 до 15 МБ; модельная карточка с реальными метриками и ошибками; ONNX проверен на реальных фото Дениса или Commons.
notes: Лицензии: если Ultralytics (AGPL), решение в DECISIONS.md.
last_update: 2026-12-03 20:58
progress:
  - сделано: прогон 1 MobileNetV3-Large (ml/runs/device_type-20261203-200320): test n=248 top-1 0.750, top-3 0.919, balanced 0.735; слабые классы ups (recall 0.29, путает с router), smartphone (0.53), tablet, powerbank (0.65); power_station в test всего 1 фото
  - экспорт: FP32 16.8 МБ (больше лимита 15 МБ); INT8 static QDQ теряет 18.5 п. (minmax), 6 п. (percentile) - правило 1-2 п. не выполнено. Обход кириллицы в пути при квантовании: ml/export_ascii_tmp.py (не трогая общий export_onnx.py)
  - в работе: прогон 2 MobileNetV3-Small (FP32 ~6 МБ, без квантования), лог data/_meta/train_device_type_run2.log, ждёт locks/gpu.lock
  - следующий шаг: сравнить test, экспорт лучшей подходящей по размеру модели в ml/models/device_type.onnx + manifest.json (под locks/manifest.json.lock), карточка docs/models/device_type.md
  - подводные камни: цель 0.90 top-1 при текущих данных недостижима честно; станций в данных 18, ИБП 44
