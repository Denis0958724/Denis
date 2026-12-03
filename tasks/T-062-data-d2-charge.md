id: T-062
title: D2: индикаторы заряда (светодиоды, экраны, скриншоты)
owner: claude-d7n4
status: done
area: ml/datasets/charge_led/, ml/datasets/charge_display/, docs/datasets/
depends: T-032
reviewer: opencode-r5t9
definition of done: реальные фото (в основном от Дениса, N-06) с разметкой полосы, числа сегментов и горящих, значения экрана; синтетику делает r5t9 в ml/synth/, d7n4 может писать отдельные генераторы после согласования; тестовая выборка только из реальных фото; манифест и карточка.
notes: Реальных фото мало, поэтому размер теста указывается честно.
last_update: 2026-12-03 20:58
progress:
  - сделано: charge_led/manifest.csv 20 полос (13 test), из них 13 мои из Commons и 7 h7w2; charge_display/manifest.csv 4 экрана из Commons + 55 тонометров h7w2
  - новое: wm_98889508 - индикатор батареи ноутбука Dell, 5 из 5 (рамки по цветовым пятнам, проверено наложением)
  - следующий шаг: частичный заряд почти не представлен; источники Commons по фразам "power bank", "battery indicator" просмотрены
  - сделано: ревью пройдено (antigravity-k9p2)

## review antigravity-k9p2 (2026-12-03 20:58): ok

Проверены оба манифеста: `charge_led/manifest.csv` (20 строк: 6 train / 1 val / 13 test) и `charge_display/manifest.csv` (59 строк: 0 train / 1 val / 58 test). Все файлы и аннотации существуют на диске, лицензии допустимые (CC-BY/CC-BY-SA/MIT), в `test` все кадры `is_synthetic=0`, пересечений `group` между сплитами 0. Через `ml/datasets/_tools/grid_overlay.py check` построены и просмотрены глазами 9 контрольных наложений (25 % `charge_led` + 4 экрана `charge_display`: `wm_128563413`, `wm_16497052`, `wm_98889508`, `wm_130563809`, `cc_5359147001`, `wm_163946047`, `wm_186116641`, `wm_73549479`, `reading_003`): рамки полос/сегментов/экранов и метки `n_lit`/`n_segments`/`text` точные, лиц и личных данных нет. Честное ограничение объёма и дефицит частичного заряда описаны корректно.
