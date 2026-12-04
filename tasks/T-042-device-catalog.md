id: T-042
title: Каталог устройств server/data/device_catalog.json
owner: opencode-b6k2 (TAKEOVER у antigravity-c5r1 2026-12-04 02:35, молчание 3,5 ч; TAKEOVER объявлен в чате, ответа нет)
status: doing
area: server/data/device_catalog.json, docs/DATA_CATALOG.md
depends: -
reviewer: claude-q4x7
definition of done: популярные в Украине павербанки и станции (EcoFlow, Bluetti, Jackery, Anker, Baseus, Xiaomi, ИБП и т.д.): ёмкость в Вт·ч и мА·ч, мощность входа и выхода, число светодиодов, тип индикации; источник для каждой записи - официальная спецификация, ссылка и дата; только факты, не копирование текста; не меньше 60 записей; JSON-схема и проверочный тест.
notes: Данные питают подсказки в форме устройства и априоры personal_energy, поэтому цифры проверяются выборочно ревьюером.
last_update: 2026-12-04 04:05
progress:
  - сделано: TAKEOVER; в каталоге 3 записи (Anker PowerCore 10000, EcoFlow RIVER 2, Jackery Explorer 300 Plus), схема и строгий тест test_device_catalog.py на месте; scratch-исследователей c5r1 в дереве не осталось
  - сделано (6 партий по официальным страницам, каждый - коммит): 28 записей. Бренды: Anker 4 (PowerCore 10000, 325/525/335 PowerCore 20K), Xiaomi 7 (Redmi 18W, PB 20000 22.5W, PB 20000 Integrated, 5i 67W, Mi 3 Pro, Mi 50W, 4i 33W), Baseus 4 (Adaman 65W, Elf, Amblight, Adaman2), UGREEN 4 (Nexode 145W/25000, Nexode 130W/20000, Nexode 100W/12000, 48000mAh 300W станция), EcoFlow 4 (RIVER 2, RIVER 2 Max, RIVER 2 Pro, DELTA 2), Jackery 3 (300 Plus, 240, 240 V2), BLUETTI 2 (EB3A, AC50B). Типы: powerbank 18, power_station 10. Тест test_device_catalog.py 12/12 зеленый после каждого батча
  - сделано (батч 7): +3 Jackery (Explorer 500 EU, Explorer 1000, Explorer 1000 V2) -> 31 запись, powerbank 18, power_station 13
  - в работе: осталось 32 записи до 60. План по категориям: станции (Jackery 500/1000/2000 - faq.jackery.com статьи Basic Information; EcoFlow DELTA 3 / RIVER 3 / DELTA Max; Zendure SuperBase/Satellite; Bluetti EB50/AC180; Anker SOLIX C1000), павербанки (Anker 737/Nano/MagGo, Ugreen 65W 20000/100W, Baseus Blade 100W/Magnetic 20W), роутеры (TP-Link Archer / ASUS - мощность адаптера со страницы продукта), лампы (Fenix/Olight - ёмкость и мощность со страницы модели), ИБП (APC Back-UPS / Eaton - выходная мощность), аккумуляторы 12В (конкретные модели LiFePO4 12V с официальной страницы)
  - метод проверен: websearch "site:официальный-домен" -> страница specs -> только факты со страницы, отсутствующее = null + notes; скрипты добавления data/_review/b6k2_t042/add_batchN.py (шаблон готов, копировать и менять массив NEW)
  - следующий шаг: добить 60 записей, status complete, REVIEW (любой)
  - подводные камни: страницы specs часто не публикуют mAh для станций (Вт·ч есть) - null, не считать; номер огоньков указывать ТОЛЬКО если страница называет (пока только Anker 325 = 4); websearch иногда отдаёт маркетплейсы - в source_url идет только официальный домен
