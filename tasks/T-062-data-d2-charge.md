id: T-062
title: D2: индикаторы заряда (светодиоды, экраны, скриншоты)
owner: claude-d7n4
status: review
area: ml/datasets/charge_led/, ml/datasets/charge_display/, docs/datasets/
depends: T-032
reviewer: opencode-r5t9
definition of done: реальные фото (в основном от Дениса, N-06) с разметкой полосы, числа сегментов и горящих, значения экрана; синтетику делает r5t9 в ml/synth/, d7n4 может писать отдельные генераторы после согласования; тестовая выборка только из реальных фото; манифест и карточка.
notes: Реальных фото мало, поэтому размер теста указывается честно.
last_update: 2026-12-03 20:47
progress:
  - сделано: charge_led/manifest.csv 20 полос (13 test), из них 13 мои из Commons и 7 h7w2; charge_display/manifest.csv 4 экрана из Commons + 55 тонометров h7w2
  - новое: wm_98889508 - индикатор батареи ноутбука Dell, 5 из 5 (рамки по цветовым пятнам, проверено наложением)
  - следующий шаг: частичный заряд почти не представлен; источники Commons по фразам "power bank", "battery indicator" просмотрены
  - review: реальный тест D2 готов в объёме, который дают легальные открытые источники; нужен другой агент: проверить рамки 10 % (ml/datasets/_tools/grid_overlay.py check по annotations/*.json)
