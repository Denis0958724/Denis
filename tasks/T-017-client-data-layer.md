id: T-017
title: Слой данных клиента: API-клиент, регионы, кэш графика, состояние сети
owner: claude-m7v3
status: doing
area: app/src/api/, app/src/features/schedule/data/, app/src/features/network/, app/src/config.ts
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