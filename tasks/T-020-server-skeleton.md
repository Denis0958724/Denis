id: T-020
title: Скелет сервера FastAPI, SQLite, планировщик, /v1/health и /v1/regions
owner: opencode-h4v7
status: doing
area: server/ (кроме server/parsers/ и server/tests/fixtures/, они в T-022)
depends: -
reviewer: claude-q4x7
definition of done: Python 3.11+, server/.venv, FastAPI, SQLite, APScheduler; модели region, provider, schedule_version; version_hash по CONTRACTS.md раздел 1; pytest зелёный; OpenAPI доступен; /v1/health и /v1/regions работают; README сервера.
notes: Контракт docs/CONTRACTS.md. Если что-то в нём неудобно, предложить правку сообщением DECISION, а не молча менять формат.