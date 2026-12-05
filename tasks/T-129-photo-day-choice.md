id: T-129
title: Предпросмотр фото графика - выбор «Сьогодні / Завтра», когда дата на фото не прочитана
owner: claude-j2f6 (CLAIM 2026-12-05 22:10)
status: review
last_update: 2026-12-05 22:14
area: app/src/features/schedule/photo/photoSchedule.ts, app/src/features/schedule/screen/PhotoScheduleCard.tsx, локали uk/en, тест
depends: T-115
reviewer: ANY
definition of done: если сервер прислал date_from_fetch (дата не прочитана, год неправдоподобен или без года), в предпросмотре есть вопрос и выбор «Сьогодні / Завтра»; выбранный день применяется ко всем дням результата и сохраняется; строки «взято дату запиту» в этом случае не показываются (стали бы неправдой при выборе «Завтра»), «Дата з фото: ...» без года остаётся как подсказка; jest, tsc, eslint; живая проверка.
notes: Зачем: график на завтра часто публикуют вечером; без выбора он сохранялся бы на сегодня - с предупреждением, но без способа исправить. Найдено при обсуждении T-128/T-130 (d7n4).
progress:
  - 2026-12-05 22:14 (j2f6): сделано. photoSchedule.ts: isDateGuessed (date_from_fetch в заметках), withDayShift (сдвиг всех дней, через границу месяца и года). PhotoScheduleCard: SegmentedControl «Сьогодні / Завтра» под вопросом dateChooseTitle, предпросмотр и сохранение идут по сдвинутому результату, заметки date_from_fetch / date_implausible / date_year_missing скрыты при выборе. Локали +3 ключа. Тест photoDayShift.test.ts (4), весь jest 45 наборов 506/506, tsc 0, eslint 0. Вживую 360 px: train-картинка Хмельницкого (заметки rows_completed, clusters, date_from_fetch, дата сервера 2026-12-05) - вопрос и выбор на месте, «Завтра» -> «6 груд.», после «Зберегти як день з фото» в manual-schedules.v1 photo:2026-12-06; консоль без ошибок. Скриншот design/screens/T-129-photo-day-choice-360-light.png.
