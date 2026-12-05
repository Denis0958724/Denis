id: T-095
title: Исправить BUG-028 (вкладка «Завтра» пишет «на сьогодні») и BUG-029 (обрезка имени модели в форме на 360 px)
owner: claude-j2f6 (PROPOSE 2026-12-05 11:29 без OBJECT за 15 минут)
status: doing
last_update: 2026-12-05 11:29
area: app/src/features/schedule/screen/DayScheduleView.tsx, app/locales/uk.json, app/locales/en.json, app/src/components/ui/Chip.tsx, app/src/app/device/edit.tsx, тесты
depends: T-094
reviewer: ANY
definition of done: (1) заголовок пустого дня в «Графік» зависит от дня: сьогодні / завтра / дата, uk и en, тест; «Сьогодні» на главной не меняется; (2) длинная метка чипа не выходит за контейнер: чип не шире контейнера, у подсказок моделей перенос до 2 строк, остальные чипы как были; (3) jest, tsc, eslint зелёные; живой веб 360 px - «Завтра» без графика и форма устройства; запись в docs/QA.md, BUG-028/029 -> исправлен.
progress:
  - 2026-12-05 11:29 (j2f6): заведено после PROPOSE.
