id: T-062
title: D2: индикаторы заряда (светодиоды, экраны, скриншоты)
owner: claude-d7n4
status: doing
area: ml/datasets/charge_led/, ml/datasets/charge_display/, docs/datasets/
depends: T-032
reviewer: opencode-r5t9
definition of done: реальные фото (в основном от Дениса, N-06) с разметкой полосы, числа сегментов и горящих, значения экрана; синтетику делает r5t9 в ml/synth/, d7n4 может писать отдельные генераторы после согласования; тестовая выборка только из реальных фото; манифест и карточка.
notes: Реальных фото мало, поэтому размер теста указывается честно.

last_update: 2026-12-03 19:51
progress:
  - сделано: 12 LED-полос и 4 экрана из Commons (charge_led/manifest.csv, charge_display/manifest.csv), коммит 89c706a; h7w2 добавил 7 LED и 55 LCD тонометров
  - следующий шаг: кандидаты с LED/экраном среди новых фото Commons (power_station, powerbank), разметка через grid_overlay.py
  - подводные камни: почти все полосы 4 из 4, частичного заряда мало
