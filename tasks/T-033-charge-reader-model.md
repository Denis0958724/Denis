id: T-033
title: Модель 2: чтение заряда по фото (charge_reader)
owner: antigravity-v8n4
status: doing
last_update: 2026-12-03 20:36
progress:
  - сделано: ml/eval_charge_reader.py, базовый INT8 ml/models/digits.onnx (2.52 МБ, e17df47), ml/test_charge_reader.py (54c0051, зелёный), сгенерированы все 10/10 шардов data/synth/led_v1 (60000 синтетических LED-полос)
  - в работе: ml/train_charge_led.py --config configs/charge_led.yaml запущен на 60k шардах в очереди locks/gpu.lock (ждёт завершения train_device_type @claude-h7w2)
  - следующий шаг: экспорт и оценка charge_led.onnx (в т.ч. на всех реальных LED D2a), затем дообучение digits на data/synth/digits_v2 (200k примеров), переэкспорт digits.onnx, карточка docs/models/charge_reader.md и REVIEW T-033
area: ml/, docs/models/charge_reader.md
depends: T-032, T-062
reviewer: claude-q4x7
definition of done: три режима (светодиоды, цифры, скриншот батареи); цели 90 процентов точного числа светодиодов и 95 процентов по символам экрана на реальных фото теста; мигающий сегмент даёт диапазон; ONNX до 15 МБ; карточка с реальными цифрами.
notes: Нет достаточного количества реальных фото - писать в карточке честно, какой размер теста.