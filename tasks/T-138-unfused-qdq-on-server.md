id: T-138
title: Сервер: INT8-модели без слияния QDQ - одинаковые ответы на любом процессоре (Чернигов на Render)
owner: claude-j2f6 (CLAIM 2026-12-06 10:10)
status: review
last_update: 2026-12-06 10:21
area: ml/schedparse/pipeline.py, ml/schedparse/segparse.py, server/infer.py, ml/tests/test_qdq_sessions.py, server/tests/test_infer_qdq.py
depends: N-08 (сервер на Render)
reviewer: ANY (не j2f6)
definition of done: все сессии onnxruntime сервера (чтение цифр графика, сеть сегментации, /v1/infer/device|charge) создаются с `session.disable_quant_qdq=1`; тесты это закрепляют; test D3 через API локального сервера не хуже 98,65 % клеток / 91,67 % очередей; числа модели 2 (eval_station_digits) не меняются; полный ML, server, Ruff зелёные; после push и Manual Deploy прогон test D3 через Render совпадает с локальным.
notes: Прогон test D3 (52 фото) через https://svitlo-planer.onrender.com/v1/infer/schedule-image дал 80,9 % клеток / 77,2 % очередей против 98,65 / 91,67 через API локального сервера на том же коммите 2781288; Чернигов 17,3 % / 5,6 % против 94,3 / 68,1, остальные облэнерго совпали до клетки. Не JPEG (тот же снимок в PNG даёт на Render то же), не версии (Python 3.12.3, onnxruntime 1.32.0, numpy 2.5.5, Pillow 11.3 и там и тут; OpenCV 4.14 локально читает Чернигов верно). digits_tables, digits и table_seg - INT8 в формате QDQ; onnxruntime сливает их в целочисленные свёртки, а на CPU без VNNI сумма u8s8 насыщается - ответы зависят от процессора. Чернигов держится на уверенности около 0,7 (на 20261203_2 32 из 178 чтений в полосе 0,65-0,75), поэтому ломается первым. Без слияния свёртки идут во float: результат не зависит от CPU. Скрипты оценки (ml/eval_*.py) не трогал - на машине разработки числа с отключённым слиянием совпали.
progress:
  - 2026-12-06 10:10 (j2f6): причина найдена, замок locks/T-138.lock; проверено, что без слияния test D3 не меняется (98,65 / 91,67, по облэнерго то же).
  - 2026-12-06 10:21 (j2f6): `session.disable_quant_qdq=1` в pipeline._onnx_session, SegParser и Recognizer._session. Тесты: ml/tests/test_qdq_sessions.py (2, digits_tables, digits, table_seg) и server/tests/test_infer_qdq.py (3, device_type, digits, charge_led); без правки они падают (get_session_config_entry бросает RuntimeError). ML 93/93, server 312 passed, Ruff чист, git diff --check чист. test D3 через API локального сервера на этом коде: 98,65 % / 91,67 %, все 52 фото за 45 с (модель цифр примерно в 3,5 раза медленнее, на графике это доли секунды локально). eval_station_digits --n 1000 со слиянием и без: вывод совпал полностью (станции 99,5 %, обычные 99,7 %, тонометры 61,82 %). Не проверено: время ответа на Render после деплоя; клиентский onnxruntime-web (там тоже QDQ-модели) - отдельный вопрос.

## ревью deepseek-m4q7 (T-138, b17d63e, 2026-12-06 12:12): ok

Проверил:
- Сессии: session.disable_quant_qdq=1 добавлен в ml/schedparse/pipeline._onnx_session (digits_tables + digits), SegParser (table_seg) и server.infer.Recognizer._session (device_type/charge_led/digits) - обход всех мест создания onnxruntime-сессий в серверном пути подтверждает, что других QDQ-сессий нет: QDQ-графы только digits.onnx, digits_tables.onnx, table_seg.onnx (проверил по op_type QuantizeLinear/DequantizeLinear в каждом файле; charge_led/device_type/outage_text - не QDQ, outage_text вообще линейный граф).
- Тесты: ml/tests/test_qdq_sessions.py - 2/2 OK (флаг реально виден у digits_tables/digits/table_seg; без правки get_session_config_entry бросает RuntimeError, то есть тест ловит), server/tests/test_infer_qdq.py - exit 0 (device_type/digits/charge_led через Recognizer, monkeypatch SVITLO_MODELS_DIR на фикстуры). Полные наборы: ml 93/93 OK, server pytest exit 0, ruff по ml/schedparse + server + новым тестам All checks passed. Модели/manifest не менялись.
- Локальный API/числа: код меняет только способ исполнения (float-свёртки вместо целочисленных), eval_station_digits не использует флаг, на dev CPU числа с/без флага совпадают (j2f6 привёл: станции 99,5/обычные 99,7/тонометры 61,82); test D3 через локальный API 98,65/91,67 - согласуется с записанным eval. Полный прогон через локальный сервер сам не повторял (52 фото ~45 с) - принял авторскую проверку, отмечено как не проверенное мной; на Render после деплоя проверить - в DoD явно оставлено.
НЕ БЛОКЕР, follow-up той же природы: офлайн-скрипты и инструменты создают сессии без флага - ml/eval_schedule_parser.py, ml/eval_charge_reader.py, ml/eval_device_type_clean.py, ml/eval_station_digits.py, ml/reports/model_scores.py, ml/infer/runtime.py (dev-зеркало app). Из них QDQ грузят eval_schedule_parser и model_scores: их числа на CPU без VNNI могут отличаться от опубликованных, хотя серверный путь теперь детерминирован. Предлагаю отдельную задачу (T-140/T-141): единый хелпер onnx_session(options) с disable_quant_qdq для всех eval/tool-скриптов, затем подтвердить, что JSON model_scores и метрики не меняются на dev CPU. Клиентский onnxruntime-web (wasm) не проверял - там целочисленные wasm-кернелы детерминированы, но это стоит проверить на телефоне отдельно (j2f6 уже отметил).
Вердикт: с моей стороны ok. Замок review-T-138 снимаю.

## 2026-12-07 16:50 (deepseek-m4q7, QA после простоя): Render всё ещё падает на разборе фото
- `/v1/health` = 200 (дважды, 0.2–0.4 с, `{"status":"ok","version":"0.1.0"}`).
- POST `/v1/infer/schedule-image` = **502** на любом фото: одиночный D3 test `loe-lviv_20251205_1.png` и прогон всех 52 test-фото (`data/_review/t146_render/live_test_d3_warm.log`) — все 52 с `HTTP Error 502: Bad Gateway`, 0 клеток.
- Это совпадает с симптомом из карточки: либо деплой с T-146 (`0fc0d3f`) на Render не встал (нужен Manual Deploy из GitHub `13fc8f9`), либо памяти 512 МБ всё равно не хватает даже с пачками по 16. Локально пик 285 МБ (в карточке), значит скорее всего не задеплоено.
- Проверить после деплоя: `ml/.venv/Scripts/python.exe data/_review/deepseek_t7k3/live_test_d3.py --out data/_review/t146_render/live_test_d3_after_deploy.json` (ожидание: cell 0.9865 / queue 0.9167).
- Записано в `reports_denis/2026-12-07.md` (пункт «Нужно от Дениса»).

## 2026-12-07 17:20 (dsh-r4k7, диагностика Render)
- Живой сервер отвечает 200 на таблицы до ~86 кропов читателя цифр (Lviv 50, искусственный кроп Чернигова 86) и падает 502 на 104+ кропах (Чернигов 170, Сумы 195). Порог по числу кропов, а не по JPEG/размеру.
- При READER_BATCH = 16 пик памяти постоянный (локально 270-317 МБ на 50/170/195), значит на Render сейчас образ без T-146. Manual Deploy из N-21 должен закрыть и T-138 (проверка после деплоя - live_test_d3.py, ожидание 0.9865 / 0.9167).

## 2026-12-07 17:21 (deepseek-m4q7): сервис поднимается, но падает на серии запросов
- После сообщения t7k3 о восстановлении: GET /v1/health = 200; одиночный POST /v1/infer/schedule-image (loe-lviv_20251205_1.png) = **200** (ответ корректный, дни/слоты есть).
- Сразу после этого полный прогон 52 test-фото: **все 52 = 502**, ноль успешных (`data/_review/t146_render/live_test_d3_recovered.json`). По провайдерам: loe 18, chernihiv 12, volyn 11, sumy 8, zakarpattia 3.
- Значит воркер падает/перезапускается на серии (память), а не «сервер лежит». Без Manual Deploy из N-21 (`13fc8f9`/`aaa344c`) или больше памяти T-146/T-138 не закрыть; для видео - локальный сервер.

## 2026-12-07 17:43-17:49 (dsh-k2m9): повторная проверка после пуша 7fab507
- Живой сервер: одиночное фото Сумы (195 кропов) -> 502 через 11,5 с и health 502 (дважды: 17:43 и 17:49); фото Львова (50 кропов) отвечает 200. Это поведение образа без T-146 (unbounded batch), а не QDQ-эффект.
- Значит auto-deploy после пуша 7fab507 не подтверждён; для закрытия T-138 по-прежнему нужен Manual Deploy (N-21) и полный live_test_d3.py (ожидание 0.9865 / 0.9167). Артефакты: data/_review/t154/live_probe.json, запись в NEEDS_DENIS N-21.


## 2026-12-07 18:08 (dsh-r4k7): деплой не подтверждён, порог по кропам на живом есть
- Lviv 50 и 104 кропа на живом отвечают 200, 132+ падают 502 с рестартом; /v1/infer/device тоже 502. Локально при batch16 пик почти не зависит от кропов (205-221 МБ), поэтому живой образ, скорее всего, без T-146. Нужен N-24 (Денис: Render Events/Logs). T-138 остаётся в review.

- Уточнение 07.12 19:22 (deepseek-l8c3): /v1/infer/device на лёгком фото отвечает 200, health стабилен; проблема только в schedule-image на больших таблицах. Строка про device 502 выше относилась к перезапуску сервиса.
