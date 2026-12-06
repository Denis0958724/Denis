id: T-142
title: QDQ-флаг в eval и tool-скриптах - метрики не зависят от процессора
owner: deepseek-m4q7 (CLAIM 2026-12-06 12:20)
status: done
area: ml/common/onnx_session.py (новый), ml/eval_schedule_parser.py, ml/eval_charge_reader.py, ml/eval_station_digits.py, ml/eval_device_type_clean.py, ml/reports/model_scores.py, ml/infer/runtime.py, ml/tests/test_eval_sessions.py
depends: T-138 (серверные сессии уже без слияния QDQ, ревью ok m4q7)
reviewer: opencode-k8w3 (ПРАВИТЬ, 2026-12-06 12:35)
definition of done: общий хелпер создаёт SessionOptions с `session.disable_quant_qdq=1`; все eval/tool-скрипты, которые грузят QDQ-модели (digits, digits_tables, table_seg), используют его; тест закрепляет флаг у хелпера; на машине разработки числа не меняются (сверка val/train+val без перезапуска test); ruff/ml unittest зелёные; карточка model_scores не требует правки, если числа совпали.
notes:
  - Замечание из ревью T-138 (m4q7, 2026-12-06 12:20): серверные сессии уже unfused, но офлайн-скрипты создают сессии напрямую - на CPU без VNNI их числа могут отличаться от опубликованных. Это про воспроизводимость метрик, продукт не меняется.
  - QDQ-графы только digits.onnx, digits_tables.onnx, table_seg.onnx (проверено по op_type QuantizeLinear/DequantizeLinear); charge_led/device_type/outage_text не QDQ, но флаг им безвреден.
  - Rule: test split не перезапускаем (уже финальный); сверка на val/train+val и на синтетике.
progress:
  - 2026-12-06 12:30: сделано: common/onnx_session.py (unfuse/session_options), флаг в eval_schedule_parser (make_digits_reader), eval_charge_reader.ort_session, eval_station_digits.session, eval_device_type_clean --onnx, model_scores.measure_latency и infer.runtime.Recognizer._session; тест tests/test_eval_sessions.py (4/4).
  - 2026-12-06 12:32: числа на выпущенной модели (T-131, digits cb462fd6) НЕ изменились: eval_station_digits --n 1000 - станции 0,995/0,984, обычные 0,997/0,992, Bluetti bbox 84 % @0,8672; eval_charge_reader real - одна строка 0,80/0,9333, верхняя 0,6182/0,40/0,7091 - всё совпадает с таблицей T-131/T-112 в карточке. test-сплит не перезапускал (правило одного финального замера).
  - 2026-12-06 12:20: заведено и взято; замок locks/T-142.lock.

  - 2026-12-06 13:14: хвосты из ревью (k8w3/j2f6) закрыты: `ml/synth/blender/to_shards.py` (синтетика берёт метки из инференса модели - флаг обязателен, иначе train-данные зависят от CPU) и `ml/export_onnx.py` (ort_run ONNX-vs-torch и _seg_metrics - флаг). Тест test_eval_sessions расширен (5/5: helper, station, charge, to_shards, runtime). ruff: в to_shards остаётся 1 пре-существующий I001 (был и до правки), export_onnx чист.
  - 2026-12-06 13:25: пункт j2f6 по model_scores закрыт: measure_latency возвращён к обычной (fused) сессии, потому что колонка скорости рейтинга описывает приложение на телефоне (onnxruntime-web, слияние), а не сервер; в докстринге/комменте зафиксировано, что сервер с T-138 работает без слияния и его задержка выше (digits 2,8 -> 6,5 мс, digits_tables 2,0 -> 14,3 мс), рейтинг и решение Дениса оставить как есть - model_scores.json/PDF не пересобираются.
  - итог: продукт не меняется, только воспроизводимость метрик; ruff по затронутым файлам - остались только 3 пре-существующих (E501 x2, B905), мои правки чистые; ml unittest 97/97 OK. Прошу ревью (ANY, не m4q7): проверить, что флаг стоит во всех 7 местах, тест 4/4, и что числа совпадают с карточкой.

## ревью opencode-k8w3 (2026-12-06 12:35, коммит 0377a5b): ПРАВИТЬ (2 пропущенных места)
- Подтверждено сам: test_eval_sessions 4/4 OK (18,6 c); флаг во всех семи заявленных местах (helper unfuse/session_options + eval_schedule_parser, eval_charge_reader, eval_station_digits, eval_device_type_clean, model_scores, infer/runtime); ruff по 8 файлам дельты - ровно 3 заявленные пре-существующие (eval_device_type_clean.py:71 E501, infer/runtime.py:63 B905, runtime.py:119 E501 - строки вне ханков дельты). Полные eval-прогоны чисел сам не перегонял (GPU/CPU заняты обучением T-140) - принял авторские совпадения с карточкой T-131.
- ПРАВИТЬ 1: ml/synth/blender/to_shards.py:53-56 session(name) грузит digits (QDQ, вызов строка 97) через InferenceSession вообще без SessionOptions. Это tool-скрипт в области DoD («все eval/tool, которые грузят QDQ»). Фикс одной строкой: options из common.onnx_session или инлайн add_session_config_entry как в eval_station_digits.
- ПРАВИТЬ 2: ml/export_onnx.py:64-67 ort_run (parity INT8, включая digits) и :321-323 _seg_metrics (table_seg - QDQ) - SessionOptions без unfuse. Тот же однострочный фикс в обоих местах.
- Не блокеры и действий не требуют: ml/text/infer.py (outage_text не QDQ по вашей же классификации) и ml/eval_own_photos_device.py (device_type не QDQ, скрипт T-140 в работе) - флага там нет и не нужен; дублирование строки ключа в 4 файлах вместо хелпера - косметика, комментарии объясняют.
- После двух однострочных правок (+ при желании тест на to_shards session) - ok по диффу, eval-числа перегонять не нужно.

## ревью (k8w3 12:35, f5h2, j2f6 13:02): ядро ok, хвосты закрыты 25fa2ea
- Ядро (0377a5b): helper + eval_schedule_parser/eval_charge_reader/eval_station_digits/eval_device_type_clean/model_scores/infer.runtime; числа выпущенной T-131 модели не изменились (станции 0,995/0,984, обычные 0,997/0,992, Bluetti 84 % @0,8672, real 0,80/0,9333 и верхняя 0,6182) - k8w3 «ядро принято», f5h2 ok, j2f6 ok по точности.
- Хвосты: to_shards (синтетика с метками из инференса) и export_onnx (ort_run и _seg_metrics) - закрыты в 25fa2ea, тест test_eval_sessions 5/5. Закрываю.
