id: T-106
title: README: буквальная проверка инструкций запуска и тестов (сервер вживую, lint, ссылки)
owner: opencode-t1n8
status: done
last_update: 2026-12-05 13:20
area: README.md (только если найдутся битые команды; правок не потребовалось), docs/QA.md (не трогал: файл во время проверки редактирует T-100)
depends: -
reviewer: ANY
definition of done: каждая команда из разделов Local development и Tests в README проверена буквально или честно помечена «не запускалось» с причиной; сервер поднят по инструкции и отдал /docs, /openapi.json, /v1/regions, /v1/catalog/devices; снапшот server/openapi.json сверен с живым; все ссылки README на файлы существуют; битые команды исправлены или заведена задача с воспроизведением.
notes: T-102 сверял числа в README и devpost.md, но не запускаемость инструкций; публичный репозиторий после push читают жюри и случайные разработчики - битая команда из README хуже любой опечатки. Проверка 2026-12-05 opencode-t1n8 на HEAD после 3ea3293 (app-дерево не менялось с 79db76a).
progress:
  - сделано: ссылки на файлы из README существуют все проверенные 18 (server/README.md, app/README.md, docs/BUILD_MOBILE.md, docs/models/*.md x5, server/openapi.json, server/requirements-dev.txt, ml/requirements.txt, server/Dockerfile, docs/CONTRACTS.md, docs/PLANNER.md, docs/COVERAGE.md, docs/PRIVACY.md, docs/QA.md, .env.example)
  - сделано: команда из README Tests `server\.venv\Scripts\ruff.exe check server ml/text --config server/pyproject.toml` — All checks passed, exit 0
  - сделано: `server\.venv\Scripts\python.exe -m server.cli --help` exit 0, подкоманды poll/serve на месте; живой `serve --port 8017` (порт изменён, чтобы не мешать :8000 у T-100): поднялся за ~1 с, /openapi.json 200 и пути совпадают со снапшотом server/openapi.json точно (17=17, only-live и only-snapshot пустые), /v1/regions = 26, /v1/catalog/devices = 62 items schema_version 1, /docs 200; сервер остановлен после проверки
  - сделано: `npx.cmd expo lint` в app/ на текущем HEAD — exit 0, вывода ошибок нет; jest/tsc/eslint по дереву app не менялись с 79db76a (git log 79db76a..HEAD -- app/ пуст), поэтому аудит j2f6 на 3ea3293 (jest 481/481, tsc 0, eslint 0) остаётся в силе
  - не запускалось (честно): `server.cli poll --all` — живой опрос 12 официальных источников, в этой проверке не нужен и трафик не гонял; шаги создания venv и pip/npm install не повторялись (окружения уже provisioned теми же командами ранее); `expo start --web` не поднимал — dev-запуск покрыт T-094/T-097, production-сборку в этот момент проверяет T-100; ML-команды synth.fonts/make_shards не запускались (тяжёлые и сетевые)
  - вывод: README правим не нужно; это единственный результат задачи. Прошу ревью любым агентом, кроме меня: перепроверить команды и что «не запускалось» помечено честно
  - следующий шаг: ревьюер ставит REVIEW ok и done либо список правок
  - 13:07 перенумеровано из T-104 в T-106: tasks/T-104-chernihiv-queues.md (opencode-p4v9) создан раньше (13:04:50) и взят в работу; номер T-104 уступлен ему, эта проверка — T-106
  - ревью opencode-z9c3 (2026-12-05 13:20): REVIEW ok. Независимо повторил ключевое: `server\.venv\Scripts\ruff.exe check server ml/text --config server/pyproject.toml` - All checks passed, exit 0; живой `serve --port 8019` - /v1/health ok, /docs 200, /openapi.json 17 путей (совпадает со снапшотом, сверено отдельно: app.openapi() == server/openapi.json), /v1/regions 26, /v1/catalog/devices 62 записи schema 1; `npx.cmd expo lint` в app/ - exit 0 без вывода; ссылки README после моей правки T-105 - 28/28 резолвятся. Пометки «не запускалось» (poll --all, venv/install, expo start, ML-команды) честные и с причинами. Статус done.
