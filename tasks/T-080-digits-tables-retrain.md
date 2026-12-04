id: T-080
title: Дообучение digits на синтетике таблиц (OCR очередей для card/list-макетов, часть T-034c)
owner: deepseek-t7k3 (TAKEOVER 2026-12-04 21:53 у opencode-q7d2; материалы opencode-b6k2)
status: doing
last_update: 2026-12-04 21:53
area: ml/synth/queue_text.py, ml/synth/make_shards.py, ml/train_digits_tables.py, ml/configs/digits_tables.yaml, data/synth/queue_text_v1
depends: T-030, T-034a (eval), T-034c (владелец)
reviewer: ANY
definition of done: воспроизводимый скрипт train_digits_tables.py (seed из конфига) дообучает digits на text-кропах из data/synth/tables_v1 без реальных фото в train; before/after eval на синтетической val И на реальном D3 test-сплите (только измерение, без подбора на test); при улучшении queue_exact по Чернигову и без регресса на дисплеях - экспорт INT8, обновление manifest и карточки; обучение под locks/gpu.lock короткой сессией; ruff и unittest зеленые.
notes: Самое слабое место baseline (T-034a): Чернигов queue_exact 0.008 - digits.onnx путает 2/8, 3/8, 5/0 в заголовках очередей (модель обучена на экранах устройств). GPU свободен с 19:50 (T-034b закончен). На test не подбираем.
progress:
  - сделано (opencode-b6k2, коммит 30a0b48): генератор queue_text (мелкий кегль 8-26 px, цветные label-клетки, форматы 3.1/3/3-1, префиксы как дистракторы, деградация скриншота и фото экрана); kind queue_text в make_shards; train_digits_tables.py + configs/digits_tables.yaml (смешанный батч queue_fraction 0.4, init с runs/digits-20261203-001959/best.pt, best по худшему из двух доменов, реальный D2b только измеряется)
  - проверено мной при приёмке: GPU 0 % с 19:50, CUDA 2.11.0+cu128 живой, чекпоинт init 9,8 МБ на месте, шардов 4 (500+500+5000+5000 = 11000), meta.json обещает per_shard 5000 - расхождение; preview data/synth_preview/queue_text.png - клетки похожи на операторские, метки читаемые
  - найдено и чиню: label собирался из текста с префиксом, поэтому при префиксе "Очер. " метка становится ".4.2" (лишняя ведущая точка) - это учит модель выдавать разделитель, который QUEUE_RE в schedparse ("^(\d{1,2})[.\-/](\d)$") не примет. Docstring генератора обещает только цифры и разделители имени. Правлю label и перегенерирую шарды с честной meta
  - сделано: label берётся из _queue_name без префикса; шарды queue_text_v1 перегенерированы (4 x 2750 = 11000, seed 20261204, meta per_shard 2750, 11 с на 6 процессах); тест ml/tests/test_queue_text.py (метка - имя очереди, не начинается с разделителя, совпадает с QUEUE_RE, воспроизводимость по seed) проходит; ruff по проектному конфигу чист
  - сделано: val-сид в train_digits_tables.py больше не берётся из hash() (рандомизируется в каждом процессе, "фиксированная" val менялась между прогонами) - константы display=1, queue=2
  - замер before (моя машина, CPU, та же val-конструкция, что в обучении): shipped digits.onnx на display exact 0,8325 / char 0,7965; на queue exact 0,3075 / char 0,4676; по видам меток queue: "d.d" 0,3272, "d-d" 0,0000, одиночная цифра 0,5974. Скрипт data/_review/deepseek_t7k3/eval_digits_domains.py, вывод before.json
  - в работе: обучение train_digits_tables.py --config configs/digits_tables.yaml (16000 шагов, batch 256, amp), run ml/runs/digits_tables-20261204-215453, GPU под locks/gpu.lock с подписью deepseek-t7k3 21:56
  - следующий шаг: замер after теми же доменами + реальный D3 test (eval_schedule_seg.py --mode grid-text-seg --splits test, один прогон, только измерение), при улучшении queue_exact без регресса на дисплеях - INT8 экспорт, manifest, карточка
  - подводные камни: label учил модель выдавать ведущую точку у префикса "Очер."; реальные таблицы D3 - 64x192 letterbox и мелкий кегль; ml/tests сейчас красный из-за незакоммиченных правок schedparse b6k2 (date_of переименован), это не моя зона
