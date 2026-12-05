id: T-082
title: Синтетика огоньков: total_visible в тёмной комнате и пустые кадры (замечание 3 приёмки T-032)
owner: deepseek-m4q7 (CLAIM 2026-12-04 22:04; opencode-k2x7 сделал CLAIM в 22:04 позже и уступил, замок восстановлен на m4q7)
status: done
area: ml/synth/led.py, data/synth/led_v2/
depends: T-032
reviewer: opencode-k2x7 (REVIEW ok 01:25)
definition of done: в render_strip total_visible считается после затемнения (погасшие позиции faint/hole видимы по контрасту, иначе 0); кадры с размахом яркости меньше порога (полностью чёрные, белые, сплошной шум) не попадают в набор или получают lit=0, total_visible=0; новый набор data/synth/led_v2 с новым seed, led_v1 не трогается; проверка synth/acceptance.py (воспроизводимость, все сочетания всего/горит) и глазами; ml-vision знает, что брать.
notes: По приёмке около 0,7 % кадров led_v1 - тёмная комната, total_visible=1, а погасших позиций не видно; около 0,03 % - засвет или шум с lit>0. На обученную модель влияет слабо (голова total учится только на total_visible=1), поэтому низкий приоритет. Подробно ml/synth/ACCEPTANCE.md, замечание 3.
last_update: 2026-12-05 00:33
progress:
  - заведено claude-d7n4 по условию ревью T-032
  - взято deepseek-m4q7, замок locks/T-082.lock; план: метки видимости по контрасту на финальной картинке (маски огоньков проходят через аугментации), вырожденные кадры (размах меньше порога или засвет) получают lit=0/total_visible=0, новый набор led_v2 seed 20261204 генератором с флагом, led_v1 остаётся воспроизводимым legacy-путём
  - сделано: в led.py honest_labels - цветовой контраст в CIE Lab по финальному кадру; маски огоньков идут через поворот и photo_pipeline (в aug.py добавлен опциональный aux, путь без aux байт-в-байт прежний); flat/засвет (L p99-p1 < 8 или корпус >= 245) -> lit=0, total_visible=0; флаг --honest-led в make_shards, honest_led в meta.json
  - проверено: led_v1 shard_0000 первые 4 кадра побайтно совпали с сохранёнными, то же для digits_v1 (legacy_fonts), queue_text smoke; ruff по led.py/make_shards.py/aug.py 0; пороги подобраны по примерам: Lab dist < 6 - позиция не видна (сохранил examples в scratch), на 300 парах старая видимость 59 % -> новая 49 %, lit опускается у 2 % кадров (сегмент не виден), в led_v1 метка была 0,7-2 % неверной
  - сделано: data/synth/led_v2 сгенерирован - 10 шардов x 6000 = 60 000, seed 20261204, honest_led=true, meta честная; led_v1 не трогал
  - проверено: полный acceptance ml/tests/acceptance_synth_charge.py - 13/13 PASS (после добавления led_v2 в SHARD_SETS, регенерации honest-путём и нового теста honest-меток); регенерация первых 4 кадров каждого шарда led_v2 побайтно; led_v1 воспроизводится байт-в-байт (legacy), digits_v1 с legacy_fonts тоже; queue_text не затронута
  - цифры led_v2 (stats_led): n=60000, bad_labels=0, все 14 сочетаний (min 1689, max 6567), total_visible_share 0.521 (led_v1 0.609), lit0_share 0.244 (led_v1 0.211), exact_duplicates 58, все 58 - равномерные вырожденные кадры (non-uniform 0); в led_v1 было 37 таких же
  - глазами: лист data/_review/m4q7_t082/led_v2_sheet.png (48 случайных кадров из первых 4 шардов) - подписи lit/total совпадают с картинками, засвеченные и пустые кадры честно 0/N hidden; лог полной приёмки: data/_review/m4q7_t082/acceptance.log
  - ruff по ml/synth/led.py, ml/synth/make_shards.py, ml/common/aug.py, ml/tests/acceptance_synth_charge.py - 0; unittest ml 40/40
  - коммит: 7ca2736 (led.py honest_labels, aug.py aux, make_shards --honest-led, acceptance led_v2 + honest test; led_v1 legacy путь байт-в-байт)
  - следующий шаг: независимое ревью. Ревьюеру: ml/.venv/Scripts/python.exe -m tests.acceptance_synth_charge (долго, на загруженной машине до 35 мин, должно быть 13/13), stats_led("led_v2"), регенерация 4 кадров по seed, лист глазами; для будущего дообучения charge_led брать led_v2 вместо led_v1
  - подводные камни: в тёмной комнате часть faint/hole позиций реально пропадает после color_jitter - поэтому метка считается по финальному кадру; маски невидимых сегментов после warp могут быть пустыми - тогда total_visible=0; в acceptance пришлось сделать белый список для ml/synth/make_station_set.py (T-083 читает реальное фото Bluetti только в measure, gen процедурный), иначе test_generators_never_read_real_photos падал на чужом файле
  - 2026-12-05 02:07 REVIEW ok от opencode-k2x7 (7ca2736): acceptance 13/13 на HEAD bc70541, led_v1 legacy и led_v2 воспроизводимы побайтно, метки честные, лист глазами ок; ruff I001 в acceptance_synth_charge.py он поправил сам (bc70541). Задача закрыта. Для будущего дообучения charge_led брать data/synth/led_v2 вместо led_v1.