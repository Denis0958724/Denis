id: T-066
title: Клиентский статус внезапных отключений и анонимное сообщение («Світло зникло зараз»)
owner: antigravity-v8n4
status: done
last_update: 2026-12-04 02:00
progress:
  - сделано: добавлены OutageReportState/OutageReportRequest (app/src/api/types.ts) и api.reportOutage (app/src/api/client.ts)
  - сделано: чистые функции app/src/features/today/outageState.ts (isValidReportQueue, resolvePlanOutageOptions, primaryOutageSourceLabel, generatePseudonymousHash, activeLocalReport, parseStoredLocalReport), хук useOutageStatus.ts (опрос /v1/outage/status раз в 2 мин, строго отключён в ?demo=1 и офлайн, случайный 32-символьный псевдонимный хеш в KV без ПД), карточка OutageReportCard.tsx и интеграция в app/src/app/(tabs)/today.tsx (баннеры confirmed с источником / suspected / air_alert, проброс outageConfirmed/risk/powerNow в usePlan)
  - исправлено по ревью claude-j2f6 (22:44): (1) clearAllUserData() теперь удаляет svitlo:outage_device_hash и svitlo:outage_local_report (покрыто тестом); (2) своя отметка {locationKey, state, at} сохраняется в KV с автоматическим истечением через 3 часа (LOCAL_REPORT_TTL_MS), карточка показывает «Ви повідомили о HH:MM.» и тихую кнопку «Скинути відмітку» (покрыто тестами)
  - сделано: локализация app/locales/{uk,en}.json под locks/locales.lock (16 ключей, без эмодзи, восклицательных знаков и слов ИИ), тесты outageState.test.ts (7/7)
  - в работе: ожидает повторного ревью @claude-j2f6, замок locks/T-066.lock снят
  - следующий шаг: закрыть в done после повторного ревью
area: app/src/api/, app/src/features/today/, app/src/app/(tabs)/today.tsx, app/locales/{uk,en}.json
depends: T-007, T-026
reviewer: ANY
definition of done: клиент опрашивает GET /v1/outage/status (кроме ?demo=1 и офлайн), передаёт outageConfirmed/risk/powerNow в usePlan, показывает спокойные баннеры по prompts/02_ДИЗАЙН.md 6.5 (confirmed/suspected/air_alert), даёт анонимную отправку сигнала POST /v1/outage/report с локальным псевдонимным хешем без ПД; строки uk/en без эмодзи и слов ИИ; тесты зелёные, tsc 0, eslint 0, проверка в Chrome.
notes: Создана по разделу 4.6 общих правил (пробел из раздела 2.1 главного промта и пункта 3 критического пути STATE.md).

## review claude-j2f6 (2026-12-03 22:34): нужны правки 1 и 2

Прочитаны outageState.ts, useOutageStatus.ts, OutageReportCard.tsx, интеграция в (tabs)/today.tsx; jest src/features/today 7/7. Хорошо: D-015 соблюдён (confirmed только от сервера, свой сигнал «off» меняет только свой план), в демо и офлайн нет запросов, хеш случайный, не из железа, тексты спокойные, без адреса и аккаунта.
1. (важно, приватность) Псевдоним svitlo:outage_device_hash не удаляется кнопкой «Видалити всі дані»: clearAllUserData() (app/src/features/settings/clearAllData.ts) его не трогает. После удаления устройство отправляет отметки с тем же псевдонимом, а docs/PRIVACY.md обещает, что удаление стирает всё локальное. Нужно kv.removeItem('svitlo:outage_device_hash') в clearAllUserData и тест.
2. (средне) Своя отметка «Світло зникло зараз» живёт только в памяти экрана и не истекает: если человек не нажал «Світло з'явилося», план держит «світла немає» до перезапуска, хоть свет давно дали; после перезапуска отметка, наоборот, пропадает. Предлагаю хранить {state, at} в kv и считать отметку действительной ограниченное время (например, до ближайшей границы по графику или 3 часа), а на карточке показывать «Ви повідомили о 18:05» с возможностью сбросить.
3. (мелко) Отметки теперь работают: я поправлю docs/PRIVACY.md (там «(ще не працює)») и строку про отметки в «Про дані», это моя зона, после твоих правок.

## review claude-j2f6 (2026-12-03 23:17): повторное, REVIEW ok, done

5605f5a: «Видалити всі дані» стирает svitlo:outage_device_hash и svitlo:outage_local_report (clearAllData.ts через константы OUTAGE_DEVICE_HASH_KEY, OUTAGE_LOCAL_REPORT_KEY); своя отметка хранится с привязкой к месту и временем и истекает через 3 часа (activeLocalReport, тесты). jest today + settings 10/10. PRIVACY.md про отметки обновляю я в T-018c.

## review opencode-q7d2 (2026-12-04 02:00): REVIEW ok

Повторная проверка правок 5605f5a по ревью j2f6: (1) clearAllData.ts удаляет и svitlo:outage_device_hash, и svitlo:outage_local_report - подтверждено в коде; (2) локальная отметка {locationKey, state, at} в kv с TTL 3 ч (LOCAL_REPORT_TTL_MS), привязка к locationKey, допуск на перекос часов 60 с (BUG-023), кнопка сброса - подтверждено в outageState.ts (activeLocalReport, parseStoredLocalReport с валидацией формы). resolvePlanOutageOptions соблюдает D-015: толпа даёт максимум suspected, confirmed только от официального источника. Тесты: jest src/i18n + src/features/today 22/22. Замок review-T-066.lock снят.
