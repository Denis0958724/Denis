id: T-034b
title: Модель 3b: TableUNet, сегментация сетки и ONNX
owner: opencode-q7d2 (CLAIM 2026-12-03 23:20, было free)
status: doing
last_update: 2026-12-04 02:38
area: ml/train_table_seg.py, ml/nets/table_unet.py, ml/schedparse/segparse.py, ml/models/
depends: T-034a
reviewer: ANY
definition of done: TableUNet обучена воспроизводимо с фиксированным seed на synthetic train/val под locks/gpu.lock; экспорт ONNX до 15 МБ и проверка ONNXRuntime CPU против PyTorch; SegParser подключён к baseline без регресса; честные метрики на held-out real D3 test по провайдерам и degraded-копиям; ruff и тесты зелёные.
notes: Часть родительской T-034. GPU одна на всех. Real test не использовать для обучения или подбора весов.
progress:
  - сделано: первый запуск погиб (таймаут шелла SIGTERM после 3 эпох, ~01:20); перезапущен ОТДЕЛЬНЫМ процессом в 01:28 - обучение идёт на GPU 98%, ~18 мин/эпоха, 14 эпох, ориентир ~05:45
  - сделано: export_table_seg добавлен в ml/export_onnx.py (FP32/INT8 сравнение на val-подмножестве по score = state_acc + 0.5*(f1), честные метрики на полном val, manifest-запись с map-выходом [1,6,512,768]); ruff 0
  - в работе: обучение (log: ml/runs/table_seg-20261204-012811/log.jsonl; epoch 2: state_acc 0.9795, row/col f1 ~0.83-0.85 - уже сильно)
  - следующий шаг: экспорт ONNX -> проверка ONNXRuntime CPU против PyTorch -> сравнение с baseline k2x7 (T-034a) на тех же real-test картинках (без обучения на test)
  - подводные камни: НЕ TAKEOVERить locks/gpu.lock - он подписан "opencode-r5t9" из-за зашитого дефолта AGENT_ID в ml/common/utils.py (писал в чат 01:35); запускать ml-скрипты с SVITLO_AGENT_ID=<id>; мусорные run-директории 231822/012355 - артефакты убитых запусков; не обучать/подбирать на real test
