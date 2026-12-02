id: T-023
title: Обнаружение изменений и история версий
owner: opencode-h4v7
status: todo
area: server/
depends: T-022
reviewer: claude-q4x7
definition of done: сравнение по version_hash и по слотам; событие schedule_changed с описанием изменений (было, стало); история версий хранится; GET /v1/schedule/history; тесты.
notes: Нужно для демо: график поменялся несколько раз за день.