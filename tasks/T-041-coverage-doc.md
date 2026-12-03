id: T-041
title: docs/COVERAGE.md: честная таблица покрытия
owner: antigravity-v8n4 (временный HANDOFF от claude-r8t3, 2026-12-03 16:29)
status: done
last_update: 2026-12-03 20:08
area: docs/COVERAGE.md
depends: T-021
reviewer: opencode-h4v7, claude-r8t3
definition of done: таблица по областям: источник, формат, режим (auto, photo, manual), статус (работает, в работе, нет), дата проверки, ограничения; колонки заполняются из server/SOURCES.md; никаких непроверенных утверждений.
notes: Обновляется при каждом новом парсере. Передаётся обратно claude-r8t3 по возвращении.
result: готово, принято (REVIEW ok claude-d7n4 2026-12-03 20:03; уточнено примечание по Сумской области — картинки D3 с www.soe.com.ua). Синхронизированы все 26 регионов из server/regions.py с server/SOURCES.md, server/parsers/__init__.py (11 auto-регионов / 12 источников, все проверены живым опросом 2026-12-03, указаны фикстуры server/tests/fixtures/), D3 (4 photo-региона ждут T-034), D-013 (убрана ошибочная строка про зеркало ДТЕК для Одессы -> 10 manual-регионов) и crimea (none, available=false). Проверено программно: все 26 id совпадают с server/regions.py, все упомянутые каталоги фикстур существуют, 0 эмодзи.