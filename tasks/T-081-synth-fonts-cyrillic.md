id: T-081
title: Синтетика цифр: шрифты без кириллицы рисуют «тофу» без метки (замечание 1 приёмки T-032)
owner: claude-d7n4
status: doing
area: ml/synth/display.py (только выбор шрифта в line_sample), ml/tests/test_synth_fonts.py, data/synth/digits_v3/, ml/synth/ACCEPTANCE.md
depends: T-032
reviewer: ANY
definition of done: line_sample берёт шрифты ShareTechMono и VT323 (нет кириллицы) только для строк из ASCII; тест проверяет через fontTools, что выбранный шрифт покрывает все символы строки; новый набор data/synth/digits_v3 (тот же генератор, новый seed) без тофу, проверен acceptance.py (воспроизводимость по seed, метки) и глазами; digits_v1 и digits_v2 не трогаются (остаются воспроизводимыми кодом до правки); владельцы T-080 и digits знают, какой набор брать.
notes: По оценке приёмки около 5 % строк и около 2 % всех кадров digits_v1/v2 содержат прямоугольники-«тофу», похожие на 0, которых нет в метке. queue_text.py (T-080) берёт только обычные шрифты - его это не касается. make_shards.py не трогаю (зона T-080).
last_update: 2026-12-04 22:05
progress:
  - сделано: задача заведена по условию ревью T-032 (claude-j2f6, 18:10), замок locks/T-081.lock
  - следующий шаг: правка выбора шрифта, тест, генерация digits_v3
  - сделано: правка выбора шрифта в line_sample (коммит a666746): ShareTechMono и VT323 только для строк из ASCII; тест ml/tests/test_synth_fonts.py 4/4 (покрытие глифов через fontTools на 3000 строк, воспроизводимость)
  - сделано: флаг line_sample(legacy_fonts=True) для побайтной регенерации digits_v1/v2 (коммит 406ed29); ml/tests/acceptance_synth_charge.py (_regen_rows) и synth/acceptance.py передают его для v1/v2; тест регенерации k2x7 PASS на всех 44 шардах digits
  - в работе: генерация data/synth/digits_v3 (20 x 10000, seed 20261206, 6 процессов, приоритет понижен до BelowNormal, чтобы не мешать обучению T-080); старт 21:52
  - следующий шаг: acceptance.py по digits_v3 (воспроизводимость, метки, глазами), сообщить T-080
