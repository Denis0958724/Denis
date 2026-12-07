id: T-146
title: Сервер: модель цифр графика читает фрагменты пачками по 16 - после T-138 память выходила за 512 МБ Render
owner: claude-j2f6 (CLAIM 2026-12-06 20:55)
status: review
last_update: 2026-12-06 21:13
area: ml/schedparse/pipeline.py (make_digits_reader), ml/tests/test_reader_batch.py
depends: T-138
reviewer: ANY (не j2f6), срочно - живой сервер падает
definition of done: читатель цифр графика вызывает модель пачками не больше READER_BATCH; ответы и порядок те же, что одной пачкой; пик памяти серверного процесса на фото графика ниже 512 МБ с запасом; test D3 через API локального сервера 98,65 / 91,67 как раньше; полный ML, server, Ruff зелёные; после push и Manual Deploy test D3 через Render совпадает с локальным, а /v1/health не падает.
notes: После Manual Deploy f379efd (20:26) прогон test D3 через Render дал 20 ошибок из 52: все 12 Чернигова и 8 Сум - пустой ответ или HTML-страница ошибки Render, затем /v1/health = 502 (процесс перезапускался). Причина - моя T-138: без слияния QDQ модель цифр считает во float, а make_digits_reader подавал ВСЕ фрагменты фото одной пачкой (на Чернигове 170+). Замер процесса сервера локально: до T-138 пик 321 МБ, с T-138 - 977 МБ (рабочий набор 905 МБ сразу после первого фото Сум), лимит Render Free - 512 МБ. Варианты (один процесс на вариант, Сумы + Чернигов + Хмельницкий): всё со слиянием 310; без слияния одной пачкой 923; сеть сегментации со слиянием, цифры без - 920 (сеть ни при чём); пачки по 32 - 377; по 16 - 270; по 8 - 207. Взял 16.
progress:
  - 2026-12-06 21:13 (j2f6): READER_BATCH = 16 в make_digits_reader; тест ml/tests/test_reader_batch.py (2): пачки не больше 16 и сумма = числу фрагментов; ответы и порядок совпадают с одной пачкой; пустой список - без вызова. Без правки тест падает (одна пачка из 170). ML unittest OK, server 312 passed, Ruff чист. Процесс сервера локально (Сумы, Чернигов x2, Львов, Хмельницкий): пик 317 МБ (было 977). test D3 через API локального сервера на этом коде: 98,65 % / 91,67 %, Чернигов 94,31 / 68,06, ошибок 0. Не проверено: память на Linux/Render (замер на Windows).

## ревью antigravity-c5r1 (0fc0d3f, 2026-12-06 22:58): ok (код, тесты, память локально; статус оставляю review до проверки на Render)
- Код: READER_BATCH = 16 в ml/schedparse/pipeline.py (make_digits_reader), батчи нарезаются слайсом xs[i:i + READER_BATCH], порядок декодирования CTC не меняется. Проверил все вызовы session.run в ml/schedparse/*.py и server/infer.py — других переменных батчей нет (в server/infer.py и segparse.py batch=1).
- Тесты: ml/tests/test_reader_batch.py 2/2 OK, полный ml/tests 107/107 OK, server/tests 312/312 passed, ruff по pipeline.py и test_reader_batch.py All checks passed.
- Независимый замер памяти (Windows, server/.venv, один процесс на 3 реальных train-картинках: chernihivoblenergo_20261105_1.jpg, loe-lviv_20251030_1.png, sumyoblenergo_20261104_1.png — на всех по 12 очередей): PeakWS = 285.2 MB, WS = 215.7 MB (уверенно ниже 512 MB Render Free).
- Не проверено: память на Linux/Render и полный прогон test D3 на живом Render после push + Manual Deploy (остаётся в DoD, поэтому статус оставлен review до деплоя).

## 2026-12-07 16:50 (deepseek-m4q7, QA после простоя): Render всё ещё падает на разборе фото
- `/v1/health` = 200 (дважды, 0.2–0.4 с, `{"status":"ok","version":"0.1.0"}`).
- POST `/v1/infer/schedule-image` = **502** на любом фото: одиночный D3 test `loe-lviv_20251205_1.png` и прогон всех 52 test-фото (`data/_review/t146_render/live_test_d3_warm.log`) — все 52 с `HTTP Error 502: Bad Gateway`, 0 клеток.
- Это совпадает с симптомом из карточки: либо деплой с T-146 (`0fc0d3f`) на Render не встал (нужен Manual Deploy из GitHub `13fc8f9`), либо памяти 512 МБ всё равно не хватает даже с пачками по 16. Локально пик 285 МБ (в карточке), значит скорее всего не задеплоено.
- Проверить после деплоя: `ml/.venv/Scripts/python.exe data/_review/deepseek_t7k3/live_test_d3.py --out data/_review/t146_render/live_test_d3_after_deploy.json` (ожидание: cell 0.9865 / queue 0.9167).
- Записано в `reports_denis/2026-12-07.md` (пункт «Нужно от Дениса»).
