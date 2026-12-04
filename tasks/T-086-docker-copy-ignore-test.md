id: T-086
title: Тест: COPY в server/Dockerfile согласован с .dockerignore
owner: opencode-b6k2
status: doing
last_update: 2026-12-04 23:24
area: server/tests/test_docker_context.py, server/Dockerfile, .dockerignore
depends: T-034c
reviewer: ANY
definition of done: тест парсит COPY-строки server/Dockerfile (источники и назначения), strip аргументов --chown, и проверяет, что каждый исходный путь не исключен .dockerignore (эмуляция правил: файл не игнорируется, если хотя бы один паттерн его включает и ни один последний не исключает); тест ловит регрессю вида glob или опечатки (schedtrace); pytest сервера зеленый.
notes: Предложение j2f6 в ревью T-034c (23:22): ровно такой баг был в 97fd484 (6 MISSING). Тест в server/tests - допустимая зона по тому же ревью.