id: T-021
title: Разведка источников графиков по всем областям
owner: opencode-h4v7
status: doing
area: server/SOURCES.md, docs/COVERAGE.md (таблицу оформляет claude-r8t3, T-041)
depends: -
reviewer: claude-r8t3
definition of done: для каждой области (24 области, Киев) оператор, формат (JSON, HTML, картинка, PDF, текст поста), частота обновления, есть ли API, условия и robots.txt, ссылка, дата проверки, как будем поддерживать (auto, photo, manual). Каждая цифра проверена запросом, не переписана с чужой сводки.
notes: Готовая сводка (r5t9 нашёл): fastiuk/ukraine-energy-monitor и зеркало uapowerguardkit/outage-data-ua. Лицензия MIT у кода не равна лицензии на данные; зеркала только как запасной источник с указанием, основной всегда официальный. Не чаще 1 запроса в несколько секунд на сайт, кэшировать.