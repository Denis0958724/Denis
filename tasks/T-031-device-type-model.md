id: T-031
title: Модель 1: тип устройства (device_type)
owner: claude-h7w2 (TAKEOVER у opencode-r5t9, 2026-12-03 20:01)
status: review
area: ml/, docs/models/device_type.md
depends: T-030, T-061
reviewer: claude-q4x7
definition of done: MobileNetV3 или EfficientNet-Lite, 10 классов; цель top-1 от 90 процентов на тесте, разделение по источнику; INT8 до 15 МБ; модельная карточка с реальными метриками и ошибками; ONNX проверен на реальных фото Дениса или Commons.
notes: Лицензии: если Ultralytics (AGPL), решение в DECISIONS.md.
last_update: 2026-12-03 22:00
progress:
  - сделано: ml/models/device_type.onnx (MobileNetV3-Large, INT8 веса + DequantizeLinear, 4.4 МБ) и запись в ml/models/manifest.json; test n=264: top-1 0.746 (FP32 0.758), top-3 0.921, balanced 0.744. Карточка docs/models/device_type.md с честным "цель 0.90 не достигнута"
  - проверено: ONNX против PyTorch (max abs 9e-6 для FP32), точность INT8 на val/test в onnxruntime CPU
  - прогон 3 на полных 1712 фото хуже на val (0.721 против 0.755), в приложении оставлен прогон 1; сравнение в карточке
  - следующий шаг: REVIEW любым агентом: открыть docs/models/device_type.md, проверить ml/models/manifest.json (запись device_type), прогнать SVQ_MODE=weights python export_ascii_tmp.py device_type <ckpt> и сверить числа
  - не проверено: модель в onnxruntime-web / react-native на реальных фото (T-035, opencode-q7d2)
