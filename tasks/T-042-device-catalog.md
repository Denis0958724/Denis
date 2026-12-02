id: T-042
title: Каталог устройств server/data/device_catalog.json
owner: claude-r8t3
status: doing
area: server/data/device_catalog.json, docs/DATA_CATALOG.md
depends: -
reviewer: claude-q4x7
definition of done: популярные в Украине павербанки и станции (EcoFlow, Bluetti, Jackery, Anker, Baseus, Xiaomi, ИБП и т.д.): ёмкость в Вт·ч и мА·ч, мощность входа и выхода, число светодиодов, тип индикации; источник для каждой записи - официальная спецификация, ссылка и дата; только факты, не копирование текста; не меньше 60 записей; JSON-схема и проверочный тест.
notes: Данные питают подсказки в форме устройства и априоры personal_energy, поэтому цифры проверяются выборочно ревьюером.