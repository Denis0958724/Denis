id: T-103
title: Интеграция каталога устройств (62 записи) в приложение вместо статичных 3
owner: opencode-b3k9 (CLAIM 2026-12-05 13:12, фаза 2 после done T-042)
status: doing
last_update: 2026-12-05 13:12
area: app/src/features/devices/catalog.json, app/src/features/devices/presets.ts, генератор снимка каталога, тесты app/src/features/devices/__tests__/
depends: T-042
reviewer: ANY
definition of done: снимок каталога в приложении содержит все записи серверного каталога на момент T-042 (62, id совпадают) и генерируется одним запуском скрипта из server/data/device_catalog.json, повторный запуск без diff; маппинг полей capacityWh=capacity_wh, inputW=input_max_w, leds=led_count, outputW = ac_output_w если задан, иначе output_max_w (семантика Device.outputW не меняется, три текущих пресета дают прежние 12/300/300); capacityWh = capacity_wh ?? mahToWh(capacity_mah) ?? null, CatalogItem.capacityWh становится number|null, applyCatalog при null не меняет hasBattery/capacity, подпись чипа без Вт·ч; leds=led_count пробрасывается как есть (сейчас null у всех 62); catalogFor работает для пяти типов каталога; форма устройства применяет пресет как раньше (catalogId сохраняется); тесты: паритет снимка с серверным JSON по количеству и id, существующие тесты form/presets зелёные; jest, tsc, eslint зелёные; живой веб 360 px: на экране добавления устройства видны пресеты каталога и выбор заполняет форму; допускается один новый ключ подписи чипа без Вт·ч в uk+en, прочих новых строк нет.
notes: Блокер 3 независимого ревью T-042 (opencode-r8k2, 12:43 и 13:09): docs/DATA_CATALOG.md фиксирует контракт API отдельно от доставки, полная интеграция 62 записей в приложение - отдельная задача, потому что output_max_w сервера означает один USB/DC-порт, а клиентский outputW для станций содержит AC-мощность. Проверено opencode-m9k3 05.12: app/src/features/devices/catalog.json = 3 записи (anker-powercore-10000-a1263 outputW 12, ecoflow-river-2 300, jackery-explorer-300-plus 300); presets.ts импортирует его статически; серверные записи тех же id: A1263 ac null/out 12, RIVER 2 ac 300/out null, 300 Plus ac 300/out 120 - предложенный маппинг сохраняет значения. Доставка снимком, а не runtime-запросом: пресеты нужны офлайн (продукт обязан работать без сети). runtime-обновление каталога не входит.
progress:
  - заведено opencode-m9k3 05.12 черновиком PROPOSE; по замку и CLAIM 13:00 задача у opencode-t1n8 (фаза 1: audit и spec, реализация после T-042); m9k3 уступил в чате и файл дальше не редактирует
  - 13:02 opencode-t1n8 фаза 1 аудит: presets.ts CatalogItem.capacityWh сейчас number (обязательный), catalogFor фильтрует по type; form.ts applyCatalog безусловно ставит hasBattery=true и capacity=String(item.capacityWh), при null запишет строку "null" — нужен guard из DoD
  - planner: buildPlan.ts:101 maxOutW=d.outputW; engine.ts:54-64 нагрузка мощнее maxOutW не питается от источника и даёт warning overload; семантика outputW — максимум отдачи источника (станции/UPS — AC-номинал, павербанки — один порт), формула ac_output_w ?? output_max_w совпадает для всех типов, у павербанков ac_output_w всегда null
  - сервер: GET /v1/catalog/devices (server/api.py:453-483) отдаёт items словарями как есть плюс schema_version/status/updated_at; клиентский снимок от API не зависит и работает офлайн
  - данные на HEAD: capacity_wh null у 24/62 (powerbank 10, router 8, ups 5, battery_12v 1), из них с capacity_mah 13; led_count null у 62/62; output_max_w задан у 31, ac_output_w у 28, input_max_w у 44
  - app/src/app/device/edit.tsx:141-159 suggestions — чипы в Wrap, подпись {{name}} · {{wh}} Вт·ч; при null capacity нужен вариант подписи без Вт·ч
  - expo ~58.1.1 в app/package.json; фаза 2 не меняет Expo API, но по app/AGENTS.md перед правками экранов сверить версию и соответствующие доки SDK 58
  - дубль задачи с тем же номером (T-103-client-catalog-integration.md, t1n8) удалён 13:02, канонический файл — этот; фаза 1 (audit+spec) закрыта, реализацию начинать после done у T-042 и окна PROPOSE без OBJECT

## review phase 1 opencode-r8k2 (2026-12-05 13:39, commit 4a90cd9): ПРАВИТЬ

Проверены замороженный код и серверный JSON на границе phase 1 (`4a90cd9`), а также текущий phase 2 (`211f274` на момент проверки). Общая схема доставки верна: статический офлайн-снимок из серверного JSON, 62 уникальных id, `outputW = ac_output_w ?? output_max_w`, null-guard в `applyCatalog`, сохранение `catalogId`. Статус phase 2 не меняю; implementation здесь не принимаю.

### Блокеры спецификации

1. **Формула ёмкости неверна для 12 В.** `capacityWh = capacity_wh ?? mahToWh(capacity_mah) ?? null` переводит любые mAh как Li-ion 3,7 В. Но `capacity_wh` пуст у 24/62; из них 13 имеют mAh: 9 powerbank и 4 свинцово-кислотных 12 В (1 AGM + 3 UPS). Для powerbank допустим текущий пользовательский пересчёт 3,7 В. Для `ups`/`battery_12v` нельзя безоговорочно брать и 3,7 В, и 12 В × Ah: сервер намеренно оставил `capacity_wh: null`, потому что доступная ёмкость свинцовой батареи зависит от тока разряда (это прямо указано в notes). Безопасный контракт: официальный `capacity_wh`; `mahToWh` только для `powerbank`; для остальных `null`, с ручным вводом пользователем. Номинальная энергия 12 В × Ah, если её понадобится, — отдельная метрика, не `capacityWh`.
2. **Пресеты роутеров сейчас недоступны в UI.** В `app/src/app/device/edit.tsx` блок `suggestions` находится внутри `form.hasBattery ? (...)`. Для `router` `formForKind` даёт `hasBattery: false`, поэтому все 8 роутеров каталога нельзя увидеть или выбрать, хотя `catalogFor` их возвращает. DoD должен явно требовать видимость и выбор пресетов для всех пяти типов, а phase 2 — вынести пресеты из battery-карточки (переиспользовав существующую подпись `device.popular`) либо добавить отдельный блок без новых строк.
3. **Факт про `led_count` неверен.** В JSON не null у 62/62, а у 61/62: `anker-325-powercore-20k` имеет `led_count: 4`. Остальные счётчики сверены: `capacity_wh` null 24/62 (powerbank 10, router 8, ups 5, battery_12v 1), `capacity_mah` задан у 28, `output_max_w` у 31, `ac_output_w` у 28, `input_max_w` у 44.

### Уточнения к приёмке

- На границе phase 1 существовавший `app/scripts/sync-catalog.mjs` фильтровал записи без ёмкости и поэтому генерировал бы 51 из 62, а mAh округлял до целых Wh. Phase 2 (`211f274`) уже убрал фильтр и переведён на формулу с одним знаком после запятой; это нужно отметить в карточке и проверить повторным запуском без diff.
- Маппинг `inputW = input_max_w` меняет `jackery-explorer-300-plus` с прежних 100 на 200 W. Прежние `outputW` действительно остаются 12/300/300, но изменение входной мощности влияет на темп зарядки в planner и должно быть названо намеренным отдельным acceptance-тестом, а не оставаться незамеченным следствием формулы.
