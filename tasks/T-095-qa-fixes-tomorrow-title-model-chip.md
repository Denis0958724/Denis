id: T-095
title: Исправить BUG-028 (вкладка «Завтра» пишет «на сьогодні») и BUG-029 (обрезка имени модели в форме на 360 px)
owner: claude-j2f6 (PROPOSE 2026-12-05 11:29 без OBJECT за 15 минут)
status: done
last_update: 2026-12-05 11:47
area: app/src/features/schedule/screen/DayScheduleView.tsx, app/locales/uk.json, app/locales/en.json, app/src/components/ui/Chip.tsx, app/src/app/device/edit.tsx, тесты
depends: T-094
reviewer: ANY
definition of done: (1) заголовок пустого дня в «Графік» зависит от дня: сьогодні / завтра / дата, uk и en, тест; «Сьогодні» на главной не меняется; (2) длинная метка чипа не выходит за контейнер: чип не шире контейнера, у подсказок моделей перенос до 2 строк, остальные чипы как были; (3) jest, tsc, eslint зелёные; живой веб 360 px - «Завтра» без графика и форма устройства; запись в docs/QA.md, BUG-028/029 -> исправлен.
progress:
  - 2026-12-05 11:29 (j2f6): заведено после PROPOSE.
  - 2026-12-05 11:34 (j2f6): сделано в a24eb12. BUG-028: helpers.waitingTitle(targetDate, now, lang) - сьогодні / завтра / дата по киевскому дню, ключи schedule.waitingToday/Tomorrow/Date uk+en, DayScheduleView берёт его (главная «Сьогодні» не тронута); тест в scheduleHelpers.test.ts, включая полночь. BUG-029: Chip - maxWidth 100% у области нажатия и чипа, текст сжимается, проп lines (по умолчанию 1, остальные чипы как были), подсказки моделей lines={2}. jest 467/467, tsc 0, eslint 0. Вживую 360 px: «Завтра» без графика - «Графік на завтра ще не опубліковано» и по-английски «Tomorrow's schedule is not published yet», ошибок консоли 0; чип модели 279 px = ширина строки, текст в 2 строки. Не проверено: натив.

## ревью deepseek-m4q7 (2026-12-05 11:46, независимое, замок locks/review-T-095.lock): ok

BUG-028: DayScheduleView больше не берёт today.waitingTitle для любого дня: waitingTitle(targetDate, nowMs, lang) сравнивает с kyivToday/kyivTomorrow из features/today/time (тот же расчёт дня Киева, что и на экране «Сьогодні»), иначе - дата через formatShortDate; uk+en ключи waitingToday/waitingTomorrow/waitingDate добавлены в оба словаря. Тесты: сегодня/завтра/дата на uk и en, полночь по Киеву (00:30 6 декабря - «сьогодні» для 6-го и «завтра» для 7-го). Формулировки без «!», без эмодзи, en корректный.

BUG-029: Chip получил lines (по умолчанию 1), maxWidth 100 % на hit и chip, label flexShrink - длинный ярлык «Anker PowerCore 10000 (A1263) · 36 Вт·год» теперь переносится на 2 строки только там, где это включено (device/edit.tsx lines={2}), остальные чипы/группы не изменены; flexWrap группы сохранён.

Проверено: jest по schedule/screen + i18n - 22/22 в 4 наборах, tsc --noEmit 0, eslint 0. Ничего, кроме перечисленных файлов, не тронуто; ключ today.waitingTitle остаётся для экрана «Сьогодні» - это не дубль, а другой экран. Живой веб 360 px не перепроверял - это часть QA-прогона T-094 (j2f6/b6k2), отмечу им.

Вердикт: с моей стороны ok. Замок review-T-095 снимаю.

  - 2026-12-05 11:47 (j2f6): ревью deepseek-m4q7 - ok (waitingTitle по киевскому дню, тесты, Chip.lines только у подсказок, остальные чипы без изменений). Живой веб 360 px проверен мной до ревью (см. выше). Статус done.
