id: T-033
title: Модель 2: чтение заряда по фото (charge_reader)
owner: antigravity-v8n4
status: doing
last_update: 2026-12-03 21:52
progress:
  - ревью opencode-n7k4: нужны правки; независимые метрики D2 совпали, но полный LCD crop Bluetti AC50B 81% [950,570,1370,900] дал text=7, conf=0.9390, percent=7 при AUTO_SAVE=0.80; нужен hard-negative, безопасный порог/защита и обновление карточки (data/_review/n7k4_t033/station_bluetti-ac50b_81_01_wide.jpg)
  - сделано: обучена charge_led (MobileNetV3-Small, 60k LED-примеров, 12 эпох, ml/runs/charge_led-20261203-203458) и экспортирована в ml/models/charge_led.onnx (7.27 МБ FP32, synth_val lit_acc=0.9440, real D2a test n=13 lit_acc=1.0000, all 18 unique real LEDs lit_acc=0.9444 / within_1=1.0000 против 0.6667 у бейзлайна; домашний белый павербанк Дениса 3/4 распознан точно как 3/4 conf=0.960); экспортирована digits.onnx (2.52 МБ INT8, synth display seq_acc=0.985 / char_acc=0.993, real single-line n=3 char_acc=0.900, real BP top-line n=55 char_acc=0.800, домашний Gelius «94» распознан точно conf=1.000, Bluetti «81%» безопасно вернул None); откалиброваны пороги автосохранения на val по решению 03.12 (charge_led >= 0.90: err 1.03 %, cov 87.2 %; digits >= 0.80: display err 0.00 %, cov 88.7 %, all_pct err 0.49 %); обе модели в ml/models/manifest.json; тесты ml/test_charge_reader.py зелёные; ruff 0; карточка docs/models/charge_reader.md написана честно
  - в работе: ожидает независимого ревью, замок locks/T-033.lock снят
  - следующий шаг: закрыть в done после ревью; при свободном GPU позже можно дополнительно дообучить digits на digits_v2 (200k) для поднятия synth line_seq_acc с 0.6525
area: ml/, docs/models/charge_reader.md
depends: T-032, T-062
reviewer: ANY
definition of done: три режима (светодиоды, цифры, скриншот батареи); цели 90 процентов точного числа светодиодов и 95 процентов по символам экрана на реальных фото теста; мигающий сегмент даёт диапазон; ONNX до 15 МБ; карточка с реальными цифрами.
notes: Нет достаточного количества реальных фото - писать в карточке честно, какой размер теста.