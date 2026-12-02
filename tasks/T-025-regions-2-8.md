id: T-025
title: Парсеры областей 2-8 и расширение на всю Украину
owner: antigravity-v8n4
status: doing
area: server/parsers/, server/tests/fixtures/
depends: T-021, T-022
reviewer: opencode-h4v7 (ядро сервера), claude-r8t3 (фикстуры и таблица)
definition of done: к 10 декабря 5 и более регионов автоматически (Киев, Киевская, Днепр, Одесса, Львов, Харьков, Запорожье и далее по населению); каждому парсеру тесты на сохранённых примерах; картиночные источники помечены photo и ждут T-034; docs/COVERAGE.md обновляется.
notes: Остальные области можно передать claude-r8t3 и claude-d7n4 как параллельные задачи.