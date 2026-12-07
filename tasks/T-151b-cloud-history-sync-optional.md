id: T-151b
title: Опциональная синхронизация истории заряда и ручных графиков в Firestore (после T-151, не блокирует подачу)
owner: free
status: todo
last_update: 2026-12-07 17:07
area: app/src/features/account/syncPayload.ts, app/src/features/account/store.ts, firestore.rules, app/src/features/devices/readings.ts, app/src/features/schedule/manual/, тесты
depends: T-151 (done), N-20 (живой проект Firebase; код можно писать без него)
reviewer: ANY (не автор)
definition of done:
  - история заряда (useReadings, до 200 замеров на устройство) и ручные графики синхронизируются без потери данных при первом входе и на нескольких устройствах
  - продуман размер документа Firestore (лимит 1 MiB): отдельный документ/подколлекция или агрегация последних N замеров; лимиты записаны в firestore.rules
  - merge по toAt/updatedAt без дублей, unit-тесты на конфликты и пустые состояния
  - PRIVACY.md и PrivacyCard честно обновлены; адрес и buildingId по-прежнему не уходят в облако
  - jest, tsc, expo lint, build:web, headless 360/1280 зелёные
notes:
  - Не блокирует подачу. Брать только если закрыт критический путь: N-21 (деплой Render), T-140 (модель 1), видео N-09 и отправка на Devpost.
  - D-020 сократил v1 T-151 осознанно: история заряда и ручные графики остаются только на устройстве (так уже написано в readings.ts и PRIVACY.md v4).
  - До T-151b не обещать синхронизацию истории в интерфейсе и документации.
progress:
  - 2026-12-07 17:07 (dsh-r4k7): карточка создана по D-020, работа не начата.
