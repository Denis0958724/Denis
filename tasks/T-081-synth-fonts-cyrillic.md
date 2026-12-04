id: T-081
title: Синтетика цифр: шрифты без кириллицы рисуют «тофу» без метки (замечание 1 приёмки T-032)
owner: claude-d7n4
status: review
area: ml/synth/display.py (только выбор шрифта в line_sample), ml/tests/test_synth_fonts.py, data/synth/digits_v3/, ml/synth/ACCEPTANCE.md
depends: T-032
reviewer: ANY
definition of done: line_sample берёт шрифты ShareTechMono и VT323 (нет кириллицы) только для строк из ASCII; тест проверяет через fontTools, что выбранный шрифт покрывает все символы строки; новый набор data/synth/digits_v3 (тот же генератор, новый seed) без тофу, проверен acceptance.py (воспроизводимость по seed, метки) и глазами; digits_v1 и digits_v2 не трогаются (остаются воспроизводимыми кодом до правки); владельцы T-080 и digits знают, какой набор брать.
notes: По оценке приёмки около 5 % строк и около 2 % всех кадров digits_v1/v2 содержат прямоугольники-«тофу», похожие на 0, которых нет в метке. queue_text.py (T-080) берёт только обычные шрифты - его это не касается. make_shards.py не трогаю (зона T-080).
last_update: 2026-12-05 01:35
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
