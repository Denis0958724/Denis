id: T-027
title: Модель 4: классификатор сообщений об отключениях
owner: antigravity-v8n4
status: done
last_update: 2026-12-03 20:04
area: ml/text/, ml/configs/outage_text.yaml, ml/models/outage_text.*, docs/models/outage_text.md, server/outage/channels.py
depends: T-060
reviewer: opencode-r5t9, opencode-h4v7
definition of done: по разделу 5.4 главного промта; train_outage_text.py с seed и YAML; честный тест по источнику; цели F1 0,9 по типу и 0,85 по очередям и времени (реальные цифры в карточку, даже если ниже); ONNX или sklearn-пакет для сервера; модельная карточка.
notes: Взято по HANDOFF 2026-12-03 07:39 (opencode-h4v7 оффлайн >7 часов, ml/text/ была пустой, T-060 D4 готов).
result: готово, на ревью.
- Обучение и экспорт: ml/text/{features,entities,infer,train_outage_text,test_outage_text}.py, конфиг ml/configs/outage_text.yaml (seed=20261203).
- Экспортированы артефакты в ml/models/: outage_text.onnx (320.8 КБ, FP32, opset 17, onnx.checker + onnxruntime CPU проверены), outage_text_vocab.json (482.1 КБ), outage_text_weights.json (765.9 КБ), запись добавлена в ml/models/manifest.json.
- Согласованность: pure-Python vs sklearn features max_abs_diff = 1e-7; onnxruntime vs sparse_python logits max_abs_diff = 3e-6; скорость 4.55 мс/пост (onnxruntime) и 4.44 мс/пост (sparse_python без тяжёлых зависимостей).
- Честные метрики (запуск ml/runs/outage_text-20261203-075042):
  - Тип сообщения: val Macro-F1=0.9163 / Weighted-F1=0.9406; test (time, n=136) Macro-F1=0.8760 / Weighted-F1=0.9481; test (new_provider, n=262) Macro-F1=0.6356 / Weighted-F1=0.8150; test всего (n=398) Macro-F1=0.7612 / Weighted-F1=0.8684 (ниже цели 0.90 на new_provider и редком restoration n=10; честно разобрано в карточке).
  - Сущности на test (end-to-end с предсказанной меткой): QUEUE F1=0.9926, START F1=0.9959, END F1=0.9969, REGION F1=0.9179, DATE_REF F1=0.8687, PLACE F1=0.4865 (цель 0.85 по очередям и времени превышена).
- Подключение к серверу: ModelOutageClassifier и load_default_classifier() в server/outage/channels.py (с откатом на RuleBasedOutageClassifier, если файлов модели нет).
- Карточка модели: docs/models/outage_text.md.
- Проверка: server/.venv pytest server/tests/test_outage.py + ml/text/test_outage_text.py зелёные; ml/.venv onnxruntime parity зелёная; ruff чистый.
