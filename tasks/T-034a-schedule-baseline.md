id: T-034a
title: Модель 3a: воспроизводимый baseline и детерминированный парсер
owner: opencode-b6k2 (TAKEOVER у opencode-n7k4 2026-12-04 00:55, молчание 3 ч)
status: review
last_update: 2026-12-04 01:40
area: ml/schedparse/, ml/eval_schedule_parser.py, ml/tests/
depends: T-030, T-063
reviewer: ANY
definition of done: полный eval на реальных D3 воспроизведён и сохранён с честными метриками по провайдерам; детерминированный grid/text fallback покрыт тестами (24/48 ячеек, on/off/maybe, очереди, ScheduleDay kind=photo); исправлены подтверждённые ошибки baseline без обучения на test; сохранён отчёт для сравнения с TableUNet; ruff и unittest зелёные.
notes: Часть родительской T-034. Не обучать на real test; новые правила проверять на train/val и отдельных синтетических примерах, real test только для финальной оценки.
progress:
  - сделано: исходный код 83ba004 и 3093a7a сохранён, рабочая копия чистая
  - сделано (TAKEOVER): незакоммиченные тесты n7k4 (ml/tests/test_schedule_parser.py) проверены 6/6 и закоммичены (0a226cd); покрыты normalize 24/48 ячеек, on/off/maybe, очереди, ScheduleDay kind=photo
  - сделано: полный прогон eval по D3 (240 картинок) и сверка с артефактами n7k4 (schedule_a_*.json): baseline воспроизведён - found 0.875 / cell 0.5810 / queue 0.449, Хмельницкий совпал до цифры (found 6/25, cell 0.1072)
  - сделано: подтверждённая ошибка исправлена без обучения на test - светлые линии Хмельницкого давали 25 колонок вместо 24 и _day_layout браковал grid (19/25 table_not_found); _quantize_cols перестраивает ряд равномерно при отклонении на одну колонку. После фикса: found 0.946 / cell 0.6335 / queue 0.4740, Хмельницкий 0.240->0.920 found, регресса по другим провайдерам нет; degrade jpeg60: found 0.975 / cell 0.6916 / queue 0.5625
  - сделано: 5 новых тестов (11/11 зелёные): _quantize_cols (25->24, 47->48, точный ряд) и синтетическая светлая сетка (find_grids находит 24 колонки, _day_layout принимает)
  - сделано: закоммичены рабочие правки n7k4 (eval: normalize_gt_cells для hourly-разметки - без неё Хмельницкий не оценивался; text.py линт); карточка docs/models/schedule_image_parser.md с честными метриками baseline (для сравнения с TableUNet)
  - сделано: ruff зелёный на файлах задачи (grid/cells/parse/text, eval, tests); B023 лямбды и строгие zip устранены
  - следующий шаг: REVIEW (любой). Отдельно: 2 старых E501 в ml/schedparse/segparse.py - зона @opencode-q7d2 (T-034b); дообучение digits на data/synth/tables_v1 под GPU (очередь за T-034b) - следующий шаг против Чернигова
