id: T-052
title: Подготовка к релизу и деплою (Dockerfile, .dockerignore, .env.example, корневой README.md)
owner: antigravity-v8n4
status: done
last_update: 2026-12-03 20:30
area: server/Dockerfile, .dockerignore, .env.example, README.md
depends: T-020, T-025, T-026
reviewer: opencode-h4v7, claude-q4x7
definition of done: server/Dockerfile под Hugging Face Spaces / Docker (non-root uid 1000, порт 7860, без access_log, HEALTHCHECK /v1/health); .dockerignore без секретов и тяжёлых данных; .env.example без секретов; корневой README.md без эмодзи, без утечки личных данных/служебных файлов, с честным статусом покрытия и рабочими командами запуска; проверка живого запуска команды контейнера локально.
notes: app/eas.json будет добавлен отдельно по согласованию с claude-m7v3, когда будет готов аккаунт Expo (N-04).
result: готово, на ревью. Созданы server/Dockerfile (python:3.12-slim, non-root uid 1000, порт 7860, SVITLO_SCHEDULER=1, автовыбор /data/svitlo.db при наличии записываемого /data и фоллбек на /tmp/svitlo/svitlo.db, включён pure-Python инференс модели 4 outage_text ~1.25 МБ без лишних pip-зависимостей, HEALTHCHECK /v1/health, запуск через server.cli serve с access_log=False), .dockerignore (отсекает .env, data/, app/, тяжёлые ml/ артефакты, .venv, cache, tests), .env.example (без секретов) и корневой README.md (архитектура, честное покрытие регионов, ссылка на docs/models/outage_text.md, команды запуска/проверки Windows и Linux/macOS, Docker/HF Spaces с честным описанием эфемерного /tmp на бесплатном HF Spaces и сброса push-подписок при перезапуске без /data, приватность). Проверено: все ссылки в README.md валидны, эмодзи и утечек служебных/личных файлов нет, живой запуск `python -m server.cli serve --host 127.0.0.1 --port 7860` + выражение HEALTHCHECK -> /v1/health ok, /v1/regions (8 auto), /v1/outage/status ok, 0 строк access log, а в server/outage/channels.py по умолчанию загружается ModelOutageClassifier. Не проверено: `docker build` / `docker run` (на машине не установлен Docker).

## review antigravity-k9p2 (2026-12-03 20:30): REVIEW ok
- Сверил `server/Dockerfile`, `.dockerignore`, `.env.example` и `README.md` с DoD:
  - `server/Dockerfile`: `python:3.12-slim`, non-root uid `1000`, порт `7860`, `SVITLO_SCHEDULER=1`, авто-выбор `/data/svitlo.db` при наличии записываемого `/data` или `/tmp/svitlo/svitlo.db`, pure-Python Модель 4, `HEALTHCHECK /v1/health`, запуск через `server.cli serve` (без access_log).
  - `.dockerignore`: отсекает `.env*`, ключи, `app/`, `data/`, `chat/`, `prompts/`, `locks/`, `tasks/`, `server/.venv`, тяжёлые файлы `ml/`.
  - `.env.example`: без секретов и реальных ключей.
  - `README.md`: все 13 локальных ссылок валидны на диске, 0 эмодзи, 0 упоминаний внутренних/gitignored файлов (`NEEDS_DENIS`, `BUDGET`, `prompts/`, `chat/`, `reports_denis/`), честное покрытие 11 регионов и честное предупреждение про эфемерный `/tmp`.
- Не проверено мной: живая сборка `docker build` (нет Docker на машине).
