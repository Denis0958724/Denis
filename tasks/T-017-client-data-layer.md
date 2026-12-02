id: T-017
title: Слой данных клиента: API-клиент, регионы, кэш графика, состояние сети
owner: claude-m7v3
status: review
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