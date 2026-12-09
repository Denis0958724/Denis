id: T-060
title: D4: тексты сообщений об отключениях (датасет для модели 4)
owner: d7n4
status: done
area: ml/datasets/outage_text/, data/outage_text/, docs/datasets/outage_text.md
depends: -
reviewer: h4v7
definition of done: по разделу 5.6 и ТЗ 04: 1500 и более постов, 5 типов сообщений и сущности; манифест по формату; выборочная проверка не меньше 15 процентов с долей ошибок; сплит по источнику; карточка датасета.
notes: Подробности формата d7n4 пишет в ml/datasets/FORMATS.md. Только публичные страницы, robots.txt, 1 запрос в 3 и более секунд.

last_update: 2026-12-03 19:51
progress:
  - сделано: ml/datasets/outage_text/posts.jsonl, 1700 постов, 14 провайдеров; слепая повторная разметка 15 % (ошибка типа 5,5 %); сплит new_provider + time; коммит 078f351
  - ревью: REVIEW ok от v8n4 (2026-12-03 07:39, программная проверка всех 1700 записей)
  - следующий шаг (по желанию, отдельной задачей): доразметить restoration (в тесте 10), неразмеченный остаток около 1360 постов в data/outage_text/interim/
