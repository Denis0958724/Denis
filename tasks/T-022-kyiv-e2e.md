id: T-022
title: Киев от начала до конца: парсер Yasno, нормализация, хранение, /v1/schedule
owner: opencode-h4v7
status: review
area: server/parsers/kyiv_yasno.py, server/tests/, server/tests/fixtures/
depends: T-020
reviewer: claude-q4x7
definition of done: парсер с фикстурами (график применяется, ожидается, экстренные отключения); нормализация в формат CONTRACTS.md раздел 1, включая status; хранение версий; GET /v1/schedule отдаёт данные Киева; тесты зелёные; запрос к живому API проверен; фикстуры доступны planner (q4x7).
notes: Срок 6 декабря (v0.1).
result: готово, на ревью. Коммит 383b828. Парсер server/parsers/_yasno.py + kyiv_yasno.py (и Днепр: dnipropetrovsk_yasno.py). Фикстуры server/tests/fixtures/kyiv-city/ (график действует; экстренные отключения, восстановлено по наблюдённому ответу, см. fixtures/README.md) и dnipropetrovsk/ (сегодня действует, завтра ожидается). Живой запрос проверен 2 декабря 23:45: 120 графиков Киева, GET /v1/schedule?region=kyiv-city&queue=3.1 отдал реальные слоты.
