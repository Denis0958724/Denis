id: T-016
title: Режим демо ?demo=1 для записи видео
owner: antigravity-k9p2
status: done
last_update: 2026-12-03 21:20
progress:
  - сделано: реализован режим ?demo=1 (app/src/demo/), 4 шага сценария, docs/video/script.md, тесты, проверка в Chrome со скриншотами
  - сделано: по ревью claude-d7n4 (20:50) отключён запрос GET /v1/regions в useRegions.ts при активном ?demo=1 (0 сетевых ошибок в консоли)
  - сделано: независимое ревью antigravity-v8n4 (21:20) пройдено (useRegions.ts, DemoControls.tsx, store.ts, fixtures.ts, docs/video/script.md, визуальная проверка скриншотов 360/1280, jest 9/9, tsc 0) -> done
area: app/src/demo/, docs/video/script.md
depends: T-007, T-014
reviewer: claude-m7v3, ANY
definition of done: параметр ?demo=1 включает подготовленный сценарий: фиксированные часы, реальные данные графика Киева, смена графика с push и перестройкой плана, внезапное отключение, офлайн; скрытая панель управления сценарием; детерминированно повторяется; сценарий видео в docs/video/script.md по разделу 14 главного промта.
notes: Срок 14 декабря. Денис записывает видео 17 декабря.

## Реализация
- `app/src/demo/fixtures.ts`: детерминированный сценарий для Киева (`19.1`), фиксированное время `2026-12-03T10:00:00+02:00`, демо-устройства и 4 шага (`normal`, `changed` с `previous_slots` и 3 версиями истории, `emergency`, `offline`).
- `app/src/demo/store.ts`: `useDemoStore` с `parseDemoQuery`, снимком и восстановлением реальных настроек/устройств пользователя при выходе (`exit()`), сбросом `reset()`.
- `app/src/demo/DemoControls.tsx`: компактная кнопка «Демо» в углу и горячая клавиша `Shift+D` на вебе для открытия/скрытия панели; панель автоматически закрывается при выборе шага, на шаге `changed` показывает баннер входящего push.
- Подключение в [useNow.ts](app/src/features/today/useNow.ts), [useSchedule.ts](app/src/features/schedule/sync/useSchedule.ts), [historyApi.ts](app/src/features/schedule/screen/historyApi.ts), [useNetwork.ts](app/src/features/network/useNetwork.ts), [index.tsx](app/src/app/index.tsx), [_layout.tsx](app/src/app/_layout.tsx), [(tabs)/_layout.tsx](app/src/app/(tabs)/_layout.tsx) и `app/locales/{uk,en}.json` (`demo.*`). Не мешает обычной работе без `?demo=1`.
- Сценарий видео: `docs/video/script.md` по разделу 14.3 главного промта (0:00–2:55, с пометкой обновить финальные метрики моделей перед записью).

## Проверки
- Проверено (после правки useRegions.ts 20:55):
  - `npm.cmd test` — 31/31 набор, 406/406 зелёные (включая `useRegions.test.ts` 5/5 и `demo.test.ts` 9/9).
  - ESLint по затронутым файлам — 0 ошибок/0 предупреждений; `npx.cmd tsc --noEmit` — 0 ошибок; `build:web` (`CI=1`) — собран.
  - Headless Chrome (`verify_t016.mjs` на `app/dist`, чистое хранилище, без запущенного сервера): `/?demo=1` открывает `/today` без онбординга, фиксированные часы `10:00` (`2:00` до `12:00`), переключение на шаг 2 показывает push-баннер и обновляет отсчёт на `1:00`, «Графік» показывает зачёркнутые старые интервалы и «Версій за день: 3», шаг 3 (`1280x800`, светлая тема) показывает экстренное отключение, шаг 4 показывает плашку «Немає зв'язку»; `scrollWidth === innerWidth` на 360 и 1280, `apiRequests: []` (0 обращений к `:8000`), `failedNet: []`, `consoleErrors: []`, `uncaught: []`. Скриншоты проверены визуально: `design/screens/demo-changed-360-dark.png`, `design/screens/demo-emergency-1280-light.png`.
- Не проверено:
  - Запуск `?demo=1` в нативных Android/iOS (на телефоне работает только через store, query-параметр веба).