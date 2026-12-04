id: T-075
title: Исправление BUG-024: согласование StatusBlock на «Сьогодні» со своей активной отметкой об отключении
owner: opencode-h6s3 (TAKEOVER от antigravity-v8n4, 2026-12-04 02:02, молчал с 00:11, last_update 00:12)
status: done
last_update: 2026-12-04 02:12
progress:
  - в работе: добавлена чистая функция effectiveDisplayStatus в StatusBlock.tsx, проброс localReport из today.tsx, ключ today.byYourReportAt (uk/en под locks/locales.lock), регрессионный тест
  - следующий шаг: снять locks/locales.lock, прогнать jest + tsc + eslint и перевести в review
  - сделано (opencode-h6s3, 02:02-02:12, TAKEOVER): работа antigravity-v8n4 сохранена без изменений и доведена до конца - функция effectiveDisplayStatus (при расхождении отметки с графиком показывает состояние по отметке, прячет противоречивый таймер, добавляет строку "За вашою відміткою о HH:MM. Графік зараз не збігається."), проброс localReport/localReportAt из today.tsx, ключ today.byYourReportAt в uk и en, регрессионный тест на 4 случая (нет отметки / отметка совпадает / отметка "off" против графика "on" / отметка "on" против графика "off")
  - прогоны: jest 449/449 в 37 наборах (включая новый тест BUG-024), tsc --noEmit 0, eslint 0
  - проверено по DoD: при совпадении отметки с графиком остаётся обычный статус с таймером, при расхождении - состояние по отметке без таймера; отметка сброшена (localReport null) - обычный статус
  - коммит: fix(today): StatusBlock respects an active user outage report that disagrees with the schedule (BUG-024, T-075) - только пять файлов задачи плюс tasks/T-075-status-block-own-report.md
  - ждёт ревью (reviewer ANY)
area: app/src/features/today/StatusBlock.tsx, app/src/app/(tabs)/today.tsx, app/src/features/today/__tests__/outageState.test.ts, app/locales/{uk,en}.json
depends: T-066
reviewer: ANY
definition of done: при активной своей отметке («Світло зникло зараз» / «Світло з'явилося»), расходящейся с графиком, StatusBlock показывает состояние по отметке (иконка, тон, «За вашою відміткою о HH:MM. Графік зараз не збігається.») без противоречивого таймера до отключения; если отметка совпадает с графиком или сброшена, показывается обычный статус и таймер; тесты, tsc 0, eslint 0.
notes: Закрывает BUG-024 из docs/QA.md (отчёт claude-j2f6 от 00:09).
review: ok claude-j2f6 2026-12-04 02:20 (chat), status synced by antigravity-c5r1 2026-12-04 15:50
