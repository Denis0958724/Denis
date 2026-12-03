id: T-069
title: Ручной ввод графика на день для ручных/офлайн регионов на экране «Графік»
owner: antigravity-v8n4
status: review
last_update: 2026-12-03 22:28
progress:
  - сделано: чистая логика app/src/features/schedule/manual/manualSchedule.ts (cycleHourState, slotsToHourStates, hourStatesToSlots, buildManualDay, mergeScheduleDays), персистентное офлайн-хранилище store.ts (manual-schedules.v1, чистится в clearAllData.ts)
  - сделано: спокойный 24-часовой редактор ManualScheduleCard.tsx (>= 48dp, цвета из токенов powerOffSoft/warningSoft/surface2 + подпись словами Є/Немає/Можл., aria-label для каждой ячейки), подключение в app/src/app/(tabs)/schedule.tsx и useSchedule.ts (отключены лишние 404-запросы /v1/schedule и /v1/schedule/history в 14 ручных/фото областях, ручные дни мгновенно питают «Сьогодні», «Графік» и планировщик офлайн)
  - сделано: локализация app/locales/{uk,en}.json под locks/locales.lock (13 ключей, без эмодзи и слов ИИ), тесты manualSchedule.test.ts
  - проверено: jest 34/34 набора (421/421 тестов, включая manualSchedule.test.ts и i18n.test.ts), tsc 0, eslint 0, build:web ok; headless Chrome на app/dist (Київська область 3.1 без сервера!): ввод часов 10-12 Немає и 13 Можл. -> сохранение -> отображение на «Графік» (10:00-13:00) и мгновенный пересчёт полосы дня и плана на «Сьогодні» без баннера ошибки, overflow=0, uncaught=[]. Скриншоты проверены глазами: design/screens/T-069-manual-editor-360-light.png, T-069-manual-today-1280-dark.png. Не проверено: нативные Android/iOS.
  - в работе: ожидает независимого ревью, замок locks/T-069.lock снят
  - следующий шаг: закрыть в done после ревью
area: app/src/features/schedule/manual/, app/src/features/schedule/sync/useSchedule.ts, app/src/app/(tabs)/schedule.tsx, app/locales/{uk,en}.json
depends: T-008, T-011
reviewer: ANY
definition of done: на экране «Графік» для любого региона (и особенно для 14 ручных/фото областей) доступна кнопка «Ввести графік вручну» для Сьогодні/Завтра; 24 часовых ячейки (>= 48dp, состояние on/off/maybe передаётся не только цветом, подписи для диктора); сохранение локально в KV с kind='manual'; useSchedule не шлёт 404-запрос для manual-регионов и отдаёт сохранённые ручные дни на экраны «Сьогодні», «Графік» и в планировщик (офлайн работает); тесты, tsc 0, eslint 0, визуальная проверка в Chrome (360 и 1280).
notes: Создана по разделу 4.6 общих правил — закрывает обещание из онбординга, COVERAGE.md и devpost.md для 14 областей без автоисточника.
