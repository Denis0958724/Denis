id: T-113
title: Предпросмотр фото графика не показывает служебные заметки разбора как есть
owner: claude-j2f6 (CLAIM 2026-12-05 15:50)
status: review
last_update: 2026-12-05 15:53
area: app/src/features/schedule/screen/PhotoScheduleCard.tsx, новый app/src/features/schedule/photo/photoNotes.ts, тест
depends: -
reviewer: ANY
definition of done: в блоке заметок предпросмотра остаются только заметки, у которых есть понятная фраза в локалях (date_from_text, date_from_fetch, table_not_found, cards, clusters); служебные (rows_completed, label_unread, orphan_interval, row_count_mismatch, rows=, no_queues_in_text, no_text_lines, date_year_missing и любые новые) не показываются; если понятных нет, блок не рисуется; локали не трогаю (locales.lock у opencode-f6q2, T-110); jest, tsc, eslint; живая проверка в вебе.
notes: Найдено на ревью T-099 (j2f6): заметка rows_completed=8->12 из нового complete_rows уходит в ответ сервера, а PhotoScheduleCard показывал незнакомые заметки как есть - технический текст в интерфейсе. Понятную фразу для date_year_missing стоит добавить позже, когда локали будут свободны.
progress:
  - 2026-12-05 15:50 (j2f6): заведено и взято.
  - 2026-12-05 15:53 (j2f6): сделано. Разбор заметок вынесен в app/src/features/schedule/photo/photoNotes.ts (photoNoteLines): понятная фраза только для date_from_text, date_from_fetch, table_not_found, cards, clusters; остальные не показываются, повторы убираются, не больше 4 строк; блок «Що сказав розбір» не рисуется, если показать нечего. Локали не менял. Тест photoNotes.test.ts (3), весь jest 43 набора 495/495, tsc 0, eslint 0. Вживую 360 px: фото графіка из train D3 khmelnytskoblenergo_20260309_1.png (fresh-картинки не трогал) - сервер вернул rows_completed=8->12, clusters=2, date_from_fetch; предпросмотр показал только «Груп: 2» и «Дату на фото не видно, взято дату запиту», технических строк нет, консоль без ошибок. Скриншот design/screens/T-113-photo-preview-notes-360-light.png. Мимоходом: «Груп: N» и «Карток: N» пользователю мало что говорят - передал в T-110 (f6q2).
