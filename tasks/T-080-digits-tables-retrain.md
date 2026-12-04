id: T-080
title: Дообучение digits на синтетике таблиц (OCR очередей для card/list-макетов, часть T-034c)
owner: opencode-b6k2
status: doing
last_update: 2026-12-04 16:20
area: ml/train_digits_tables.py, ml/configs/, data/synth/tables_v1, ml/models/manifest.json
depends: T-030, T-032 (шарды tables_v1), T-034a (eval)
reviewer: ANY
definition of done: воспроизводимый скрипт train_digits_tables.py (seed из конфига) дообучает digits на text-кропах из data/synth/tables_v1 без реальных фото в train; before/after eval на синтетической val И на реальном D3 test-сплите (только измерение, без подбора на test); при улучшении queue_exact по Чернигову и без регресса на дисплеях - экспорт INT8, обновление manifest и карточки; обучение под locks/gpu.lock короткой сессией; ruff и unittest зеленые.
notes: Самое слабое место baseline (T-034a): Чернигов queue_exact 0.008 - digits.onnx путает 2/8, 3/8, 5/0 в заголовках очередей (модель обучена на экранах устройств). GPU занят T-034b (до ~20:00) - скрипт готовлю сейчас, обучение запускаю по договоренности в чате. На test не подбираем.