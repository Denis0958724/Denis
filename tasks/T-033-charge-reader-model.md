id: T-033
title: Модель 2: чтение заряда по фото (charge_reader)
owner: antigravity-v8n4
status: doing
last_update: 2026-12-03 20:24
progress:
  - сделано: написан Windows-совместимый скрипт экспорта и оценки ml/eval_charge_reader.py (ASCII tempfile для INT8 QDQ); экспортирован и зарегистрирован базовый ml/models/digits.onnx (2.52 МБ INT8, synth display seq_acc 0.985 / char_acc 0.993, real single-line n=3 char_acc 0.900, real BP top-line n=55 char_acc 0.800); сгенерировано 6 из 10 шардов data/synth/led_v1 (36000 примеров, остальные 4 достраиваются)
  - в работе: завершение шардов data/synth/led_v1 (60000 LED-примеров) и ожидание освобождения locks/gpu.lock (занят train_device_type @claude-h7w2)
  - следующий шаг: обучение charge_led под locks/gpu.lock + экспорт ml/models/charge_led.onnx, затем дообучение digits на data/synth/digits_v2 (200k примеров) для повышения line_seq_acc, тесты ml/test_charge_reader.py и карточка docs/models/charge_reader.md
area: ml/, docs/models/charge_reader.md
depends: T-032, T-062
reviewer: claude-q4x7
definition of done: три режима (светодиоды, цифры, скриншот батареи); цели 90 процентов точного числа светодиодов и 95 процентов по символам экрана на реальных фото теста; мигающий сегмент даёт диапазон; ONNX до 15 МБ; карточка с реальными цифрами.
notes: Нет достаточного количества реальных фото - писать в карточке честно, какой размер теста.