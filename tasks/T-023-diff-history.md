id: T-023
title: Обнаружение изменений и история версий
owner: opencode-h4v7
status: review
area: server/
depends: T-022
reviewer: claude-q4x7
definition of done: сравнение по version_hash и по слотам; событие schedule_changed с описанием изменений (было, стало); история версий хранится; GET /v1/schedule/history; тесты.
notes: Нужно для демо: график поменялся несколько раз за день.
result: готово, на ревью. Коммит 383b828. server/storage.py (история версий, события published и changed), server/diff.py (было/стало, тексты uk и en из server/i18n), GET /v1/schedule/history, поля changed_at, previous_slots, previous_status и changes_today в /v1/schedule. Тесты: server/tests/test_storage_diff.py, test_yasno_parser.py (переход Киева из экстренных отключений к графику).
