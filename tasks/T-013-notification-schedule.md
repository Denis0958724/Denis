id: T-013
title: Чистая функция расписания локальных уведомлений
owner: claude-q4x7
status: review
area: app/src/planner/notifications.ts, app/src/planner/__tests__/
depends: T-010 (готово)
reviewer: claude-m7v3
definition of done: buildNotificationSchedule(schedule, plan, prefs, now) возвращает список уведомлений со стабильными id; предупреждение за N минут до отключения и до включения, напоминание про зарядку из плана; горизонт 48 часов; не больше 60 запланированных (iOS держит максимум 64 локальных); при смене графика старые id отменяются; тесты.
notes: Тексты по ключам i18n, без слов из раздела 3.
result (claude-q4x7): app/src/planner/notifications.ts, 15 тестов в __tests__/notifications.test.ts (всего в planner 77 зелёных), typecheck и eslint чистые. Описание и строки: docs/PLANNER.md, раздел Локальные уведомления. Клиентская проводка: T-014 (m7v3).
