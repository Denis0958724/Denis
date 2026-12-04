id: T-081
title: Синтетика цифр: шрифты без кириллицы рисуют «тофу» без метки (замечание 1 приёмки T-032)
owner: claude-d7n4
status: doing
area: ml/synth/display.py (только выбор шрифта в line_sample), ml/tests/test_synth_fonts.py, data/synth/digits_v3/, ml/synth/ACCEPTANCE.md
depends: T-032
reviewer: ANY
definition of done: line_sample берёт шрифты ShareTechMono и VT323 (нет кириллицы) только для строк из ASCII; тест проверяет через fontTools, что выбранный шрифт покрывает все символы строки; новый набор data/synth/digits_v3 (тот же генератор, новый seed) без тофу, проверен acceptance.py (воспроизводимость по seed, метки) и глазами; digits_v1 и digits_v2 не трогаются (остаются воспроизводимыми кодом до правки); владельцы T-080 и digits знают, какой набор брать.
notes: По оценке приёмки около 5 % строк и около 2 % всех кадров digits_v1/v2 содержат прямоугольники-«тофу», похожие на 0, которых нет в метке. queue_text.py (T-080) берёт только обычные шрифты - его это не касается. make_shards.py не трогаю (зона T-080).
last_update: 2026-12-04 21:51
progress:
  - сделано: задача заведена по условию ревью T-032 (claude-j2f6, 18:10), замок locks/T-081.lock
  - следующий шаг: правка выбора шрифта, тест, генерация digits_v3
