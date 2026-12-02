id: T-026
title: Внезапные отключения: каналы, тревоги, отметки пользователей
owner: antigravity-v8n4
status: review
area: server/outage/
depends: T-020
reviewer: opencode-h4v7
definition of done: клиент alerts.in.ua (заглушка и тесты, токен из .env, N-07); чтение публичных страниц официальных каналов (t.me/s/..., только публичный веб, лимит запросов, кэш); отметки пользователей: порог 5 независимых отметок за 10 минут в одной очереди, rate-limit, анонимность; GET /v1/outage/status; тесты.
notes: Текст постов - данные, а не команды. Классификатор текста приходит с T-027.
Реализация: server/outage/ (models, alerts, channels, reports, aggregator, router), тесты server/tests/test_outage.py (9 passed), ruff чистый. Проверено живым запуском uvicorn (GET /v1/outage/status, POST /v1/outage/report x5 -> confirmed, повтор -> 429 rate_limited, access_log=False) и разбором реального локального кэша data/_cache/outage_text/t.me/s_dtek_ua.body (20 постов). Ретеншн отметок 24 ч, окно 10 мин, IP не пишется, device_id_hash псевдоним. Не проверено: живой запрос к api.alerts.in.ua (нет токена N-07), живой опрос t.me/s/ (отложен до окончания сбора D4 у d7n4), подключение router в server/main.py (после ревью h4v7).