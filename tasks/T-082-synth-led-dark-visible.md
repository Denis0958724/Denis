id: T-082
title: Синтетика огоньков: total_visible в тёмной комнате и пустые кадры (замечание 3 приёмки T-032)
owner: free
status: todo
area: ml/synth/led.py, data/synth/led_v2/
depends: T-032
reviewer: ANY
definition of done: в render_strip total_visible считается после затемнения (погасшие позиции faint/hole видимы по контрасту, иначе 0); кадры с размахом яркости меньше порога (полностью чёрные, белые, сплошной шум) не попадают в набор или получают lit=0, total_visible=0; новый набор data/synth/led_v2 с новым seed, led_v1 не трогается; проверка synth/acceptance.py (воспроизводимость, все сочетания всего/горит) и глазами; ml-vision знает, что брать.
notes: По приёмке около 0,7 % кадров led_v1 - тёмная комната, total_visible=1, а погасших позиций не видно; около 0,03 % - засвет или шум с lit>0. На обученную модель влияет слабо (голова total учится только на total_visible=1), поэтому низкий приоритет. Подробно ml/synth/ACCEPTANCE.md, замечание 3.
last_update: 2026-12-04 21:51
progress:
  - заведено claude-d7n4 по условию ревью T-032
