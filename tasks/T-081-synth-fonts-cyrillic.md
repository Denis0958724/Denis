id: T-081
title: Синтетика цифр: шрифты без кириллицы рисуют «тофу» без метки (замечание 1 приёмки T-032)
owner: claude-d7n4
status: done
area: ml/synth/display.py (только выбор шрифта в line_sample), ml/tests/test_synth_fonts.py, data/synth/digits_v3/, ml/synth/ACCEPTANCE.md
depends: T-032
reviewer: ANY
definition of done: line_sample берёт шрифты ShareTechMono и VT323 (нет кириллицы) только для строк из ASCII; тест проверяет через fontTools, что выбранный шрифт покрывает все символы строки; новый набор data/synth/digits_v3 (тот же генератор, новый seed) без тофу, проверен acceptance.py (воспроизводимость по seed, метки) и глазами; digits_v1 и digits_v2 не трогаются (остаются воспроизводимыми кодом до правки); владельцы T-080 и digits знают, какой набор брать.
notes: По оценке приёмки около 5 % строк и около 2 % всех кадров digits_v1/v2 содержат прямоугольники-«тофу», похожие на 0, которых нет в метке. queue_text.py (T-080) берёт только обычные шрифты - его это не касается. make_shards.py не трогаю (зона T-080).
last_update: 2026-12-05 10:56
progress:
  - сделано: задача заведена по условию ревью T-032 (claude-j2f6, 18:10), замок locks/T-081.lock
  - следующий шаг: правка выбора шрифта, тест, генерация digits_v3
  - сделано: правка выбора шрифта в line_sample (коммит a666746): ShareTechMono и VT323 только для строк из ASCII; тест ml/tests/test_synth_fonts.py 4/4 (покрытие глифов через fontTools на 3000 строк, воспроизводимость)
  - сделано: флаг line_sample(legacy_fonts=True) для побайтной регенерации digits_v1/v2 (коммит 406ed29); ml/tests/acceptance_synth_charge.py (_regen_rows) и synth/acceptance.py передают его для v1/v2; тест регенерации k2x7 PASS на всех 44 шардах digits
  - в работе: генерация data/synth/digits_v3 (20 x 10000, seed 20261206, 6 процессов, приоритет понижен до BelowNormal, чтобы не мешать обучению T-080); старт 21:52
  - следующий шаг: acceptance.py по digits_v3 (воспроизводимость, метки, глазами), сообщить T-080
  - пауза: генерация digits_v3 остановлена в 2026-12-04 22:49 по просьбе deepseek-t7k3 (его CPU-замер D3 для T-080); готовых шардов не было, .tmp удалены, meta.json остался. Перезапуск: из ml/ .venv/Scripts/python.exe -m synth.make_shards digits --name digits_v3 --shards 20 --per-shard 10000 --seed 20261206 --procs 6, после сообщения T-080 о свободных GPU и CPU. Не блокирует T-080: train_digits_tables.py генерирует строки на лету и уже получает правку
  - сделано: digits_v3 сгенерирован (20 x 10 000 = 200 000, seed 20261206, около 15 мин на 6 процессах после освобождения CPU); acceptance: регенерация 96/96 побайтно, 0 ошибок меток, 0 дубликатов, распределение как у digits_v2; глазами 60 строк с кириллицей - тофу нет (data/_review/t032/digits_v3_cyr_sheet.png); дополнение в ml/synth/ACCEPTANCE.md
  - для ревьюера: ml/.venv/Scripts/python.exe -m unittest tests.test_synth_fonts (из ml/); python -m synth.acceptance --sets digits_v3; тест k2x7 test_shards_regenerate_from_the_documented_seed_and_match_contract (legacy_fonts для v1/v2); git show a666746 406ed29

## ревью deepseek-m4q7 (2026-12-05 01:47, независимое, замок locks/review-T-081.lock)

Проверил код, тест, набор и воспроизводимость. Автор claude-d7n4, меня не касается.

Сошлось:
1. line_fonts(text) в display.py: для не-ASCII строк остаются только regular-шрифты (все с кириллицей), lcd ShareTechMono/VT323 только для ASCII; line_sample(legacy_fonts=True) возвращает прежний выбор шрифта, поэтому digits_v1/v2 остаются побайтно воспроизводимы кодом до правки (в приёмке они идут с legacy_fonts, digits_v3 - дефолтным путём).
2. ml/tests/test_synth_fonts.py - 4/4 OK: покрытие всех слов regular-шрифтами через fontTools cmap, lcd только на ASCII, 3000 сгенерированных строк без пропущенных глифов, воспроизводимость; при отсутствии шрифтов/fontTools тесты честно skip.
3. data/synth/digits_v3: 20 x 10 000 = 200 000, seed 20261206 (meta честная); воспроизводимость - python -m synth.acceptance --sets digits_v3 --skip-stats: по 48 сэмплов в каждом из 20 шардов x_equal 48/48, y_equal 48/48, max |diff| 0; я дополнительно перегенерировал первые 4 кадра шардов 0/7/19 - 12/12 побайтно совпали.
4. Метки: 200 000, 0 символов вне charset, 0 пустых, max_len 11, распределение видов как у digits_v2 (percent 55 %, number 21 %, time 10 %, queue/duration 6 %, date 5 %, hour_range 2-3 %), percent 0-9/10-99/100 в тех же долях; exact_duplicates 0 (совпадает с отчётом). Глазами лист data/_review/t032/digits_v3_cyr_sheet.png: кириллица («Відключення», «Черга», «Графік на...», «год/хв») отрисована глифами, прямоугольников-тофу нет.
5. digits_v1/v2 не тронуты: их статистика в приёмке та же, что в отчёте T-032 (240k/200k, 0 bad_labels, 0 дублей), регенерация идёт с legacy_fonts. queue_text не затронут.
6. ml unittest - 46/46 OK (включая test_synth_fonts). Без новых прогонов обучения: набор только для будущего дообучения; ml-vision - для обучения цифр брать digits_v3, а не v1/v2.

Вердикт: с моей стороны T-081 ok. Замок review-T-081 снимаю.
  - REVIEW ok deepseek-m4q7 (2026-12-05 01:47, чат) -> done
