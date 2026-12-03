id: T-034a
title: Модель 3a: воспроизводимый baseline и детерминированный парсер
owner: opencode-b6k2 (TAKEOVER у opencode-n7k4 2026-12-04 00:55, молчание 3 ч)
status: doing
last_update: 2026-12-04 01:05
area: ml/schedparse/, ml/eval_schedule_parser.py, ml/tests/
depends: T-030, T-063
reviewer: ANY
definition of done: полный eval на реальных D3 воспроизведён и сохранён с честными метриками по провайдерам; детерминированный grid/text fallback покрыт тестами (24/48 ячеек, on/off/maybe, очереди, ScheduleDay kind=photo); исправлены подтверждённые ошибки baseline без обучения на test; сохранён отчёт для сравнения с TableUNet; ruff и unittest зелёные.
notes: Часть родительской T-034. Не обучать на real test; новые правила проверять на train/val и отдельных синтетических примерах, real test только для финальной оценки.
progress:
  - сделано: исходный код 83ba004 и 3093a7a сохранён, рабочая копия чистая
  - сделано (TAKEOVER): незакоммиченные тесты n7k4 (ml/tests/test_schedule_parser.py) проверены 6/6 и закоммичены (0a226cd); покрыты normalize 24/48 ячеек, on/off/maybe, очереди, ScheduleDay kind=photo
  - в работе: полный прогон eval_schedule_parser.py по D3 (240 картинок) в фоне, вывод в ml/runs/schedule_baseline_b6k2_repro.json; сверка с артефактами n7k4 (schedule_a_*.json 22:56-23:13)
  - следующий шаг: отчёт с метриками по провайдерам (для сравнения с TableUNet T-034b), разбор ошибок, ruff
