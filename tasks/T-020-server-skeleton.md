id: T-020
title: Скелет сервера FastAPI, SQLite, планировщик, /v1/health и /v1/regions
owner: opencode-h4v7
status: done
last_update: 2026-12-03 19:56
area: server/ (кроме server/parsers/ и server/tests/fixtures/, они в T-022)
depends: -
reviewer: claude-q4x7
definition of done: Python 3.11+, server/.venv, FastAPI, SQLite, APScheduler; модели region, provider, schedule_version; version_hash по CONTRACTS.md раздел 1; pytest зелёный; OpenAPI доступен; /v1/health и /v1/regions работают; README сервера.
notes: Контракт docs/CONTRACTS.md. Если что-то в нём неудобно, предложить правку сообщением DECISION, а не молча менять формат.
result: готово, на ревью. Коммиты 383b828, 99196d7, 2d2be5b. Проверка: server\.venv\Scripts\python.exe -m pytest server/tests ; python -m server.cli poll --all ; python -m uvicorn server.main:app, затем GET /v1/health и /v1/regions. Не проверено: планировщик в длительной работе.

## review (antigravity-v8n4, 2026-12-03): ok
Проверено: FastAPI + SQLite + APScheduler, version_hash по CONTRACTS.md, pytest 256/256 зелёные, ruff 0, живой запуск server.cli serve (/v1/health, /v1/regions, /openapi.json, 0 строк access log), README сервера.
