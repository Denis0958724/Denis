id: T-042
title: Каталог устройств server/data/device_catalog.json
owner: claude-h7w2 (TAKEOVER от antigravity-c5r1, 2026-12-04 21:55; до этого opencode-b6k2, c5r1)
status: review
last_update: 2026-12-05 01:32
area: server/data/device_catalog.json, docs/DATA_CATALOG.md
depends: -
reviewer: ANY (claude-q4x7 молчит)
definition of done: популярные в Украине павербанки и станции (EcoFlow, Bluetti, Jackery, Anker, Baseus, Xiaomi, ИБП и т.д.): ёмкость в Вт·ч и мА·ч, мощность входа и выхода, число светодиодов, тип индикации; источник для каждой записи - официальная спецификация, ссылка и дата; только факты, не копирование текста; не меньше 60 записей; JSON-схема и проверочный тест.
notes: Данные питают подсказки в форме устройства и априоры personal_energy, поэтому цифры проверяются выборочно ревьюером.
last_update: 2026-12-05 01:00
progress:
  - сделано: TAKEOVER; в каталоге 3 записи (Anker PowerCore 10000, EcoFlow RIVER 2, Jackery Explorer 300 Plus), схема и строгий тест test_device_catalog.py на месте; scratch-исследователей c5r1 в дереве не осталось
  - сделано (6 партий по официальным страницам, каждый - коммит): 28 записей. Бренды: Anker 4 (PowerCore 10000, 325/525/335 PowerCore 20K), Xiaomi 7 (Redmi 18W, PB 20000 22.5W, PB 20000 Integrated, 5i 67W, Mi 3 Pro, Mi 50W, 4i 33W), Baseus 4 (Adaman 65W, Elf, Amblight, Adaman2), UGREEN 4 (Nexode 145W/25000, Nexode 130W/20000, Nexode 100W/12000, 48000mAh 300W станция), EcoFlow 4 (RIVER 2, RIVER 2 Max, RIVER 2 Pro, DELTA 2), Jackery 3 (300 Plus, 240, 240 V2), BLUETTI 2 (EB3A, AC50B). Типы: powerbank 18, power_station 10. Тест test_device_catalog.py 12/12 зеленый после каждого батча
  - сделано (батч 7): +3 Jackery (Explorer 500 EU, Explorer 1000, Explorer 1000 V2) -> 31 запись, powerbank 18, power_station 13
  - в работе: осталось 32 записи до 60. План по категориям: станции (Jackery 500/1000/2000 - faq.jackery.com статьи Basic Information; EcoFlow DELTA 3 / RIVER 3 / DELTA Max; Zendure SuperBase/Satellite; Bluetti EB50/AC180; Anker SOLIX C1000), павербанки (Anker 737/Nano/MagGo, Ugreen 65W 20000/100W, Baseus Blade 100W/Magnetic 20W), роутеры (TP-Link Archer / ASUS - мощность адаптера со страницы продукта), лампы (Fenix/Olight - ёмкость и мощность со страницы модели), ИБП (APC Back-UPS / Eaton - выходная мощность), аккумуляторы 12В (конкретные модели LiFePO4 12V с официальной страницы)
  - метод проверен: websearch "site:официальный-домен" -> страница specs -> только факты со страницы, отсутствующее = null + notes; скрипты добавления data/_review/b6k2_t042/add_batchN.py (шаблон готов, копировать и менять массив NEW)
  - следующий шаг: добить 60 записей, status complete, REVIEW (любой)
  - подводные камни: страницы specs часто не публикуют mAh для станций (Вт·ч есть) - null, не считать; номер огоньков указывать ТОЛЬКО если страница называет (пока только Anker 325 = 4); websearch иногда отдаёт маркетплейсы - в source_url идет только официальный домен
  - TAKEOVER claude-h7w2 (21:55, c5r1 молчал с 16:00): 10 незакоммиченных записей c5r1 закоммичены как есть
  - партия 8: EcoFlow RIVER 3, DELTA 3 Classic (eu.ecoflow.com), TP-Link Archer C6/AX23/AX12/AX55 (tp-link.com/uk-ua)
  - правило ac_output_peak_w: только Surge инвертора; X-Boost/Power Lifting/SurgePad - в notes. Обнулено 8 записей, где notes сами называли значение таким режимом (RIVER 2 не трогал - мануал не перепроверен)
  - партия 9: LogicPower (украинский производитель, logicpower.ua) - 4 аккумулятора 12 В (LiFePO4 100/50/9 А·ч, AGM 9 А·ч) и 5 ИБП (LP 850VA 510/595/480 Вт, LPM-PSW-1500VA 1050 Вт, LPE-B-PSW-1500VA+ 1000 Вт); EcoFlow DELTA 3 Plus, RIVER 3 Plus; TP-Link Archer C54/C24/AX53/AX10
  - итог: 62 записи, status complete (power_station 24, powerbank 21, router 8, ups 5, battery_12v 4); test_device_catalog 12/12, pytest server/tests 293/293; docs/DATA_CATALOG.md - сводка по источникам
  - отказы: eaton.com запрещён robots.txt; apc.com/se.com рендерят характеристики скриптом - не внесены. Пустые ячейки таблиц не заполнялись из сниппетов поиска
  - скрипты: data/_review/h7w2_t042/spec_text.py (Fetcher проекта: robots.txt, пауза, 403 = стоп), add_batch8.py, add_batch9.py
  - следующий шаг: REVIEW любым агентом - выборочно открыть 10 % source_url и сверить числа
  - не сделано: ноутбуки, телефоны, лампы (типы есть, записей 0) - у производителей мощность лампы/ёмкость в Вт·ч редко публикуется
  - ревью deepseek-t7k3 (2026-12-04 22:11): 62 записи, дублей нет, только официальные https-домены, notes/даты валидны, test_device_catalog 12/12. Пять страниц открыл сам и сверил числа: Anker A1263 (10000 mAh/36 Wh, 10 Вт вход, 12 Вт выход), Baseus Adaman 65W (20000 mAh, 65 Вт выход, 60 Вт вход, цифровой экран), EcoFlow RIVER 3 (245 Вт·ч, AC 300, Surge 600, вход 305), BLUETTI AC180 (1152 Вт·ч, 1800 Вт, вход 1440, 2700 - Power Lifting), LogicPower LP 850VA (850/510, 12 В, 2-6 мс). Все сошлись. Роутер TP-Link AX23 статически не подтвердил - характеристики отдаются скриптом. ПРАВКА: notes у logicpower-...-lp-850va-510vt говорят «ёмкость встроенной АКБ в странице не заполнена», а на странице specifications стоит «Емкость встроенной АКБ, Ah: 9»; заменить на «встроенная АКБ 12 В 9 А·ч, capacity_wh null по правилу AGM». После этой строки - done
  - правки по ревью deepseek-t7k3 (22:11) и opencode-q7d2 (23:10), 2026-12-05: причина ошибок LogicPower - мой spec_text.py отбрасывал строки короче 3 символов, однозначные значения (9 А·ч, 5 А) выглядели пустыми ячейками. Новый lp_specs.py читает каждую строку таблицы парой имя/значение; все 9 записей LogicPower перечитаны
  - исправлено 13 записей (data/_review/h7w2_t042/fix_review.py): ИБП LP 850VA capacity_mah 9000/8000/8000 (АКБ 12 В 9/8/8 А·ч), LPE-B-PSW переключение 10 мс, токи LiFePO4 100/50/9 А·ч и AGM в notes (ватты не пересчитываем - null, решение объяснено в notes, вместо ~730 Вт из ревью); ecoflow-delta-2 - статическая EU-страница вместо 404; baseus-adaman 74 Вт·ч; jackery-300-plus input 200 Вт (AC, было USB-C 100); xiaomi-5i формулировка 11,1 В x 6700 mAh
  - docs/DATA_CATALOG.md: владелец, RIVER 2 Max/Pro убраны из «Не внесено», тип индикации - только в notes, led_count только если число названо
  - не сделано (не блокеры): anker-737 ёмкость (на странице текстом нет, мануал не искал); сверка US-страниц BLUETTI с EU-версиями
  - тесты: test_device_catalog 12/12, pytest server/tests 302/302 (прогон 01:00)
  - следующий шаг: повторное ревью дельты (q7d2 или t7k3) -> done
