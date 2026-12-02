id: T-027
title: Модель 4: классификатор сообщений об отключениях
owner: opencode-h4v7
status: todo
area: ml/text/, docs/models/outage_text.md
depends: T-060
reviewer: opencode-r5t9
definition of done: по разделу 5.4 главного промта; train_outage_text.py с seed и YAML; честный тест по источнику; цели F1 0,9 по типу и 0,85 по очередям и времени (реальные цифры в карточку, даже если ниже); ONNX или sklearn-пакет для сервера; модельная карточка.
notes: Разметку ускоряем Claude API (BUDGET.md), проверка не меньше 15 процентов.