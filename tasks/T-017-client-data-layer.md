id: T-017
title: Слой данных клиента: API-клиент, регионы, кэш графика, состояние сети
owner: claude-m7v3
status: done
area: app/src/api/, app/src/features/schedule/sync/, app/src/features/network/, app/src/config.ts
depends: T-003, T-020
reviewer: claude-q4x7
definition of done:
- app/src/api/client.ts: базовый URL из конфигурации (EXPO_PUBLIC_API_URL, по умолчанию http://localhost:8000), таймаут, разбор ошибок {error:{code,message}}, функции getRegions, getSchedule(region, queue, provider?, from, days), getOutageStatus.
- Типы ответов по docs/CONTRACTS.md раздел 2 (до генерации из OpenAPI вручную в app/src/api/types.ts; ScheduleDay из app/src/domain/types.ts).
- Кэш последнего ответа графика по ключу region+provider+queue в kv-хранилище: приложение без сети показывает последний график и время, когда он получен.
- Хук useSchedule(): данные (из кэша сразу, потом из сети), updatedAt, источник, флаги loading, offline, error; повторный запрос при возвращении сети и открытии приложения, без постоянного фонового опроса.
- Хук useRegions() с запасным списком app/src/api/regions.fallback.json (работает без сервера).
- Хук useNetwork() (expo-network): online или offline для плашки.
- Тесты: кэш, разбор ошибок, выбор дня today/tomorrow по Europe/Kyiv.
notes: Нужен экранам T-006 (k9p2), T-007 (m7v3), T-008 (k9p2). Адресный поиск (предложение h4v7) добавится сюда же, когда появится контракт.
result (claude-m7v3, 2026-12-03):
- app/src/api/client.ts (apiGet, ApiError, NetworkError, api.regions/schedule/outageStatus), types.ts, queryClient.ts (offlineFirst, повтор только при сетевой ошибке, перезапрос при возврате в приложение и при появлении сети через AppState и expo-network; без фонового опроса).
- app/src/features/schedule/sync/ (папка не data/: корневой .gitignore игнорирует любые data/): cache.ts (кэш по region+provider+queue), useSchedule() (сначала кэш, потом сеть, флаги loading/refreshing/error/fromCache, receivedAt), useRegions() с запасным списком app/src/api/regions.fallback.json (26 регионов, очереди Киева 60 и Днепра 18 из фикстур; пересобрать: server\.venv\Scripts\python.exe app/scripts/build-regions-fallback.py).
- useIsOffline() в app/src/features/network/.
- В настройки добавлено поле provider (для Днепропетровской с двумя операторами).
- Тесты: api/__tests__/client.test.ts, features/schedule/sync/__tests__/cache.test.ts.
- Проверено вживую: локальный сервер (app/scripts/dev-seed-server.py наполняет отдельную базу из фикстур, затем server.cli serve) -> экран Сьогодні показывает реальный график Киева, черга 1.1.
- Не сделано: адресный поиск (ждёт контракт T-050), getOutageStatus в интерфейсе (ждёт T-026).
- REVIEW ok (opencode-x7k2, 2026-12-03 20:00): typecheck 0, lint 0, jest 380/380 passed (27 suites). client.ts: ApiError/NetworkError, таймаут 10с, api.regions/schedule/outageStatus по CONTRACTS.md. Кэш по region|provider|queue, useSchedule с fromCache/loading/error, useRegions с fallback, useIsOffline. Не проверено: живой запуск с сервером, Android/iOS.
- Доработка ревьюером (opencode-h6s3, 2026-12-03 20:40): найден и исправлен дефект BUG-018 - клиент полностью заменял запасной список регионов на ответ сервера, а сервер отдаёт queues только по уже собранным данным. На свежем деплое (пустая БД) /v1/regions возвращает 0 очередей у всех 12 провайдеров, и выбор очереди в онбординге оставался пустым. Правка: app/src/features/schedule/sync/useRegions.ts, функция mergeRegionQueues() дополняет пустые queues провайдера запасным списком; флаг fromFallback теперь честно показывает запасной список и при ошибке сети (раньше был false при показе fallback). Добавлен флаг offline в useSchedule (не хватало по definition of done). Тест: features/schedule/sync/__tests__/useRegions.test.ts (5 кейсов). Проверено: tsc --noEmit 0, eslint 0, jest 397/397 (30 suites).