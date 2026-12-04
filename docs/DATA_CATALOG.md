# Каталог устройств: схема и источники

Владелец: `claude-h7w2` (T-042; раньше `claude-r8t3`, `opencode-b6k2`, `antigravity-c5r1`). Файл: `server/data/device_catalog.json`. Используется приложением (через `GET /catalog/devices`, см. `docs/CONTRACTS.md`) и как априорные значения для модели `personal_energy` (раздел 5.5 главного промта).

## Правила

- Только факты из официальных спецификаций производителя: мануал, страница продукта, официальная справка. Тексты не копируем, берём только числа.
- Запись без `source_url` и `source_checked` не вносится.
- Если значение не подтверждено, ставим `null`, а не оценку. Оценки в каталог не попадают.
- Поле `notes` - для пояснений: что вычислено, какой вариант модели, что не сверено.
- Цель: 60 позиций. Текущее число - в `status` и `status_note` самого файла.
- Роутеры: `input_max_w` - номинал адаптера из характеристик (вольты x амперы), а не измеренное потребление.

## Схема записи

| Поле | Тип | Смысл |
|---|---|---|
| `id` | string | стабильный идентификатор, `бренд-модель` в нижнем регистре |
| `brand` | string | бренд |
| `model` | string | модель, как в спецификации |
| `type` | string | `powerbank`, `power_station`, `router`, `laptop`, `phone`, `ups`, `lamp`, `battery_12v`, `other` |
| `capacity_mah` | number или null | ёмкость в мА·ч (павербанки) |
| `capacity_wh` | number или null | ёмкость в Вт·ч |
| `input_max_w` | number или null | максимальная мощность входа |
| `output_max_w` | number или null | максимальная мощность выхода по USB/DC |
| `ac_output_w` | number или null | номинальная мощность AC-выхода |
| `ac_output_peak_w` | number или null | пиковая (Surge) мощность инвертора AC. Режимы X-Boost, Power Lifting, SurgePad (сниженное напряжение для нагревателей) сюда не вносятся, только в `notes` |
| `led_count` | number или null | число светодиодов индикатора заряда (для модели 2 и для распознавания). Только если страница называет число; тип индикации (LED, LCD, цифровой дисплей) отдельным полем не хранится, он записан в `notes` |
| `source_url` | string | ссылка на официальный документ |
| `source_checked` | string | дата проверки, `ГГГГ-ММ-ДД` |
| `notes` | string | пояснения |

Типы `type` должны совпадать с классами модели 1 (`ml/DATA_CONTRACT.md`). Новые значения - только через решение в `DECISIONS.md`.

## Внесённые позиции

62 записей, `status: complete`. Полный список с источником и пояснением для каждой записи - сам файл `server/data/device_catalog.json`; скрипты добавления партий - `data/_review/b6k2_t042/` и `data/_review/h7w2_t042/` (не в git). Сводка по источникам:

| Источник (официальный домен) | Записей | Типы |
|---|---|---|
| logicpower.ua | 9 | battery_12v 4, ups 5 |
| www.tp-link.com | 8 | router 8 |
| www.anker.com | 7 | power_station 1, powerbank 6 |
| www.mi.com | 7 | powerbank 7 |
| www.bluettipower.com | 6 | power_station 6 |
| www.ecoflow.com | 5 | power_station 5 |
| faq.jackery.com | 4 | power_station 4 |
| www.baseus.com | 4 | powerbank 4 |
| eu.ecoflow.com | 4 | power_station 4 |
| uk.ugreen.com | 3 | power_station 1, powerbank 2 |
| helpcenter.eu.jackery.com | 2 | power_station 2 |
| manuals.ecoflow.com | 1 | power_station 1 |
| service.anker.com | 1 | powerbank 1 |
| www.ugreen.com | 1 | powerbank 1 |

Не взяты из-за robots.txt: eaton.com (запрещает наш User-Agent и агентов Anthropic). Страницы apc.com/se.com отдают характеристики только скриптом - статических чисел нет, поэтому ИБП APC не внесены. Значения не берутся из сниппетов поиска, только со страницы. У LogicPower таблица читается попарно (`data/_review/h7w2_t042/lp_specs.py`): первая версия разбора теряла однозначные значения (9 А·ч, 5 А) и ошибочно называла их пустыми - исправлено 2026-12-05 по ревью deepseek-t7k3 и opencode-q7d2.

Не внесено: Jackery Explorer 300 (в официальных страницах разные значения ёмкости 292-293.8 Wh, нужно выбрать одну спецификацию); ноутбуки, телефоны и лампы (производители редко публикуют ёмкость в Вт·ч и мощность). RIVER 2 Max и Pro внесены со страницы серии RIVER 2.

## Что дальше

- Цель 60 записей достигнута. Новые позиции - по тем же правилам, по 5-10 за проход, со ссылкой на официальную страницу.
- Для `personal_energy` отдельно вести список типов устройств и их типичных потребителей (роутер, ноутбук), в этот файл он не входит.
- Перед релизом проверить, что все ссылки открываются и даты актуальны.
