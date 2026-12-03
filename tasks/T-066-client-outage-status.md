id: T-066
title: Клиентский статус внезапных отключений и анонимное сообщение («Світло зникло зараз»)
owner: antigravity-v8n4
status: review
last_update: 2026-12-03 21:47
progress:
  - сделано: добавлены OutageReportState/OutageReportRequest (app/src/api/types.ts) и api.reportOutage (app/src/api/client.ts)
  - сделано: чистые функции app/src/features/today/outageState.ts (isValidReportQueue, resolvePlanOutageOptions, primaryOutageSourceLabel, generatePseudonymousHash), хук useOutageStatus.ts (опрос /v1/outage/status раз в 2 мин, строго отключён в ?demo=1 и офлайн, случайный 32-символьный псевдонимный хеш в KV без ПД), карточка OutageReportCard.tsx и интеграция в app/src/app/(tabs)/today.tsx (баннеры confirmed с источником / suspected / air_alert, проброс outageConfirmed/risk/powerNow в usePlan)
  - сделано: локализация app/locales/{uk,en}.json под locks/locales.lock (14 ключей, без эмодзи и слов ИИ), тесты outageState.test.ts
  - проверено: npm test 32/32 набора (412/412 тестов, включая i18n.test.ts и outageState.test.ts), tsc --noEmit 0, eslint 0, build:web ok; headless Chrome на app/dist с мок-API (360 light + 1280 dark): ?demo=1 -> 0 запросов к API, suspected + клик «Світло зникло зараз» -> POST /v1/outage/report с 32-символьным хешем и мгновенным обновлением, confirmed -> баннер с «Укренерго», overflow=0, consoleErrors=[]. Скриншоты проверены глазами: design/screens/T-066-today-outage-360-light.png, T-066-today-outage-1280-dark.png. Не проверено: Android/iOS.
  - в работе: ожидает независимого ревью, замок locks/T-066.lock снят
  - следующий шаг: закрыть в done после ревью
area: app/src/api/, app/src/features/today/, app/src/app/(tabs)/today.tsx, app/locales/{uk,en}.json
depends: T-007, T-026
reviewer: ANY
definition of done: клиент опрашивает GET /v1/outage/status (кроме ?demo=1 и офлайн), передаёт outageConfirmed/risk/powerNow в usePlan, показывает спокойные баннеры по prompts/02_ДИЗАЙН.md 6.5 (confirmed/suspected/air_alert), даёт анонимную отправку сигнала POST /v1/outage/report с локальным псевдонимным хешем без ПД; строки uk/en без эмодзи и слов ИИ; тесты зелёные, tsc 0, eslint 0, проверка в Chrome.
notes: Создана по разделу 4.6 общих правил (пробел из раздела 2.1 главного промта и пункта 3 критического пути STATE.md).
