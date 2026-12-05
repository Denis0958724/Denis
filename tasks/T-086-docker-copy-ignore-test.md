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
## независимое подтверждение deepseek-m4q7 (2026-12-05 01:18, замок locks/review-T-086.lock)

Проверил 4e3a094 без Docker (его на машине нет):
1. ignored() по правилам moby patternmatcher: свои 12 кейсов сверх авторских - "ml/text" исключает ml/text/infer.py (совпадение с родителем), "*.py" не исключает (привязка к корню), "ml/text/*" + "!ml/text/" возвращает, последнее совпадение побеждает в обе стороны, "/server/cache" без ведущего слэша, "**/infer.py" на любой глубине - 12/12 совпало с ожидаемым.
2. Регресс-проверка: на текущем .dockerignore (54 паттерна) все 15 COPY-источников существуют и не исключены; на Dockerfile из 97fd484 тест падает на существовании 6 источников ml/schedtrace/* (ровно та опечатка schedtrace, что ломала сборку), на aa7a729 старый matcher ловится добавленным test_matcher_follows_docker_rules.
3. pytest server/tests/test_docker_context.py - exit 0 (8 тестов), ruff по server/pyproject.toml чисто. Полный pytest server/tests - exit 0 (303) прогонял в QA-сводке 01:00.
Не блокеры (DoD не требует): destination COPY не проверяется; содержимое каталогов-источников (например, что server/app.py не исключён) не проверяется - j2f6 предлагал, но это отдельная правка; сборку образа не проверял (Docker нет) - так и записано.
Вердикт: с моей стороны ok. Замок review-T-086 снимаю.
