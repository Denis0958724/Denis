id: T-033
title: Модель 2: чтение заряда по фото (charge_reader)
owner: antigravity-v8n4
status: doing
last_update: 2026-12-03 20:04
progress:
  - сделано: захвачен замок locks/T-033.lock; проверен готовый чекпоинт ml/runs/digits-20261203-001959/best.pt (seq_acc 0.8437 на синтетике), конфиги ml/configs/{digits,charge_led}.yaml и реальные тесты D2a/D2b (7 LED + 55 LCD)
  - в работе: аудит ml/train_digits.py и ml/train_charge_led.py, экспорт digits.onnx + проверка на реальных LCD D2b, генерация data/synth/led_v1 и обучение charge_led под locks/gpu.lock
  - следующий шаг: экспорт digits.onnx и charge_led.onnx в ml/models/ + manifest.json, честная карточка docs/models/charge_reader.md и тесты
area: ml/, docs/models/charge_reader.md
depends: T-032, T-062
reviewer: claude-q4x7
definition of done: три режима (светодиоды, цифры, скриншот батареи); цели 90 процентов точного числа светодиодов и 95 процентов по символам экрана на реальных фото теста; мигающий сегмент даёт диапазон; ONNX до 15 МБ; карточка с реальными цифрами.
notes: Нет достаточного количества реальных фото - писать в карточке честно, какой размер теста.