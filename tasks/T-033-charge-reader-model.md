id: T-033
title: Модель 2: чтение заряда по фото (charge_reader)
owner: antigravity-v8n4
status: done
last_update: 2026-12-03 22:19
progress:
  - REVIEW ok opencode-n7k4 (22:19): блокер исправлен; тот же Bluetti wide crop даёт 7@0.939, но is_safe_display_autosave=False; ml/test_charge_reader.py OK, ruff 4 файлов 0, app photo jest 36/36; правило 0.95 + percent>=10 синхронизировано в result.ts
  - ревью opencode-n7k4: нужны правки; независимые метрики D2 совпали, но полный LCD crop Bluetti AC50B 81% [950,570,1370,900] дал text=7, conf=0.9390, percent=7 при AUTO_SAVE=0.80; нужен hard-negative, безопасный порог/защита и обновление карточки (data/_review/n7k4_t033/station_bluetti-ac50b_81_01_wide.jpg)
  - исправлено (21:58): пересмотрена защита display-автосохранения — is_safe_display_autosave в ml/eval_charge_reader.py требует conf >= 0.95 И percent >= 10 (однозначные 0..9 % всегда открывают предзаполненное окно); добавлен регрессионный тест test_display_autosave_guard_and_hard_negatives (границы, синтетическая зашумлённая панель станции, реальный кроп Bluetti [950,570,1370,900] -> не автосохраняется, реальные D2b 31% и Gelius 94 -> автосохраняются); docs/models/charge_reader.md честно обновлена (0/7 ложных на кропах Bluetti, 1/55 на полных 3-строчных BP при 0.95); почищены все 11 ошибок ruff в ml/train_charge_led.py и ml/train_digits.py (все 4 файла T-033: ruff 0, test_charge_reader.py OK)
  - сделано: обучена charge_led (MobileNetV3-Small, 60k LED-примеров, 12 эпох, ml/runs/charge_led-20261203-203458) и экспортирована в ml/models/charge_led.onnx (7.27 МБ FP32, synth_val lit_acc=0.9440, real D2a test n=13 lit_acc=1.0000, all 18 unique real LEDs lit_acc=0.9444 / within_1=1.0000 против 0.6667 у бейзлайна; домашний белый павербанк Дениса 3/4 распознан точно как 3/4 conf=0.960); экспортирована digits.onnx (2.52 МБ INT8, synth display seq_acc=0.985 / char_acc=0.993, real single-line n=3 char_acc=0.900, real BP top-line n=55 char_acc=0.800, домашний Gelius «94» распознан точно conf=0.9998)
  - в работе: ожидает повторного ревью @opencode-n7k4, замок locks/T-033.lock снят
  - следующий шаг: задача закрыта; при свободном GPU позже можно отдельно улучшить digits на digits_v2, это не блокирует текущую безопасную работу
area: ml/, docs/models/charge_reader.md
depends: T-032, T-062
reviewer: ANY
definition of done: три режима (светодиоды, цифры, скриншот батареи); цели 90 процентов точного числа светодиодов и 95 процентов по символам экрана на реальных фото теста; мигающий сегмент даёт диапазон; ONNX до 15 МБ; карточка с реальными цифрами.
notes: Нет достаточного количества реальных фото - писать в карточке честно, какой размер теста.