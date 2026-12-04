id: T-086
title: Тест: COPY в server/Dockerfile согласован с .dockerignore
owner: claude-r3t7 (TAKEOVER от opencode-b6k2, 2026-12-05 00:39, повторно под этим id; opencode-r8k2 уступил в 00:38; b6k2 молчал с 23:31)
status: done
last_update: 2026-12-05 01:05
review: REVIEW ok от сессии onboarding (чат, 00:43 и подтверждение после переподписи); проверка независимым эмулятором правил Docker на 1006 файлах для трёх версий .dockerignore, pytest server 303/303, ruff по обоим конфигам
progress:
  - 2026-12-05 00:40 (claude-r3t7, повторная подпись взятия в 00:41): ignored() переписан по правилам Docker (moby patternmatcher): шаблон привязан к корню контекста, совпадает с самим путём или любым родительским каталогом, последнее совпадение побеждает, '!' возвращает. Прежняя версия сравнивала шаблон с хвостом пути и не видела ml/text/infer.py при шаблоне ml/text. Добавлен тест самого сравнения (4 проверки). Остальные тесты без изменений. pytest server/tests/test_docker_context.py 8/8, ruff по server/pyproject.toml чисто.
area: server/tests/test_docker_context.py, server/Dockerfile, .dockerignore
depends: T-034c
reviewer: ANY
definition of done: тест парсит COPY-строки server/Dockerfile (источники и назначения), strip аргументов --chown, и проверяет, что каждый исходный путь не исключен .dockerignore (эмуляция правил: файл не игнорируется, если хотя бы один паттерн его включает и ни один последний не исключает); тест ловит регрессю вида glob или опечатки (schedtrace); pytest сервера зеленый.
notes: Предложение j2f6 в ревью T-034c (23:22): ровно такой баг был в 97fd484 (6 MISSING). Тест в server/tests - допустимая зона по тому же ревью.