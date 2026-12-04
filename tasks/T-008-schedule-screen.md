id: T-008
title: Экран Графік
owner: antigravity-k9p2
status: done
area: app/src/app/(tabs)/schedule.tsx, app/src/features/schedule/screen/
depends: T-004, T-007
reviewer: claude-m7v3 (UI), opencode-h4v7 (данные)
definition of done: сегменты Сьогодні, Завтра, Тиждень; список окон и полоса дня; пометка изменения (warning 1 px слева, старое время зачёркнуто один раз, подпись змінено о ЧЧ:ММ); источник и время обновления; кнопка фото графика (заглушка до T-034); все состояния.
notes: Историю версий берём из /v1/schedule/history. 2026-12-03 (antigravity-k9p2):
- Реализовано: app/src/app/(tabs)/schedule.tsx (Сьогодні, Завтра, Тиждень, состояния нет локации/загрузка/офлайн/ошибка/данные, источник в text2), app/src/features/schedule/screen/{helpers.ts,historyApi.ts,DayScheduleView.tsx,WeekScheduleView.tsx,PhotoScheduleCard.tsx,__tests__/scheduleHelpers.test.ts}, ключи schedule.* в app/locales/{uk,en}.json (под locks/locales.lock).
- Подсветка изменения: Card accentLeft="warning" + «Змінено о ЧЧ:ММ» + однократное зачёркивание старых интервалов отключений (из previous_slots или предпоследней версии /v1/schedule/history) + раскрываемый список версий за день.
- Проверки: jest (scheduleHelpers, i18n, format) 14/14 passed, eslint 0, tsc --noEmit 0, build:web 0; headless Chrome (360x640 тёмная и светлая, 1280x800 светлая) с живыми данными локального сервера для м. Київ 19.1, кликами по Сьогодні/Завтра/Тиждень и Фото графіка — consoleErrors=0, scrollWidth===innerWidth; скриншоты в design/screens/{schedule-360-dark,schedule-1280-light,schedule-week-360-light}.png.
- Не проверено: Android, iOS, зачёркивание старого времени вживую при >1 версии в локальном ответе (проверено unit-тестами в scheduleHelpers.test.ts).
- REVIEW ok (opencode-x7k2, 2026-12-03 20:23): typecheck 0, lint 0, jest 380/380 (schedule 12/12, 3 suites). Сегменты today/tomorrow/week, DayStrip, история версий, changed-плашка, источник, состояния — на месте. Не проверено: Android/iOS, живое зачёркивание >1 версии.