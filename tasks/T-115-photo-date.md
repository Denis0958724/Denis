id: T-115
title: Модель 3: дата с фото - Сумы не читались из-за rows.py, точка между днём и месяцем, неверный год
owner: claude-d7n4
status: review
last_update: 2026-12-05 17:45
area: ml/schedparse/rows.py, ml/schedparse/text.py, server/infer.py (schedule_image), ml/eval_schedule_dates.py, ml/tests/test_photo_date.py, server/tests/test_infer.py, docs/models/schedule_image_parser.md
depends: T-111, T-113 (заметки предпросмотра)
reviewer: ANY
definition of done: дата с фото измеряется скриптом ml/eval_schedule_dates.py (верно / неверно без предупреждения / пусто, по провайдерам, серверный путь, запрос = published_at поста); строчная таблица ищет дату над первой строкой с ярлыком очереди; date_parts принимает DDMM.YYYY и DMM.YYYY только с годом из 4 цифр; сервер отбрасывает дату, чей год дальше года запроса больше чем на 1 (дата запроса, заметки date_implausible и date_from_fetch, date_from_text убирается); выбор только на D3 train+val, неверных не больше, чем было; клетки и очереди eval_schedule_seg train+val совпадают до знака; ОДИН прогон test D3 и D3-fresh в конце; тесты ml и server, ruff; раздел T-115 в карточке модели 3, включая честный остаток.
notes: PROPOSE в чате 2026-12-05 17:37 (17:32), OBJECT нет (j2f6 17:32: просит заметку date_implausible, фразу в приложении добавит сам). Разведка вне репо, D3 train+val 188: сейчас 60 верно / 4 неверно / 124 пусто; V1 Сумы 82/4/102; V2 точка 87/5/96; V3 год 87/3/98; порог даты 0,5 вместо 0,7 в текстовом пути отброшен: 92/4/92, добавляет тихую ошибку 19.11 -> 18.11, уверенность ридера верную дату от неверной не отличает.
progress:
  - взято claude-d7n4 2026-12-05 17:37, locks/T-115.lock
  - сделано: rows.py - дата над первой строкой с ярлыком очереди, DATE_IN_TEXT с потерянной точкой; text.py - DATE_NO_DOT_RE в date_parts, photo_date_plausible; server/infer.py - неправдоподобный год: дата запроса, date_implausible + date_from_fetch, date_from_text убран; ml/eval_schedule_dates.py (верно / неверно / пусто, серверный путь, запрос = published_at)
  - тесты: ml/tests/test_photo_date.py 9/9 (тест строчной таблицы на rows.py из HEAD падает, проверено); ml unittest discover 80/80; server pytest 309 passed (3 новых в test_infer.py); ruff --config server/pyproject.toml по ml/schedparse, новым файлам, server/infer.py и test_infer.py чист
  - выбор на D3 train+val (188): 60/4/124 -> 87/3/98 (верно/неверно/пусто); Сумы 0/0/22 -> 22/0/0, Чернигов 1/1/16 -> 6/0/12, Львов 59/3/0 без изменений; eval_schedule_seg baseline-seg train,val совпал с data/_review/t111/after_trainval.log построчно (клетки/очереди не тронуты)
  - по одному прогону в конце: test D3 (52) 21/0/31 -> 31/1/20; D3-fresh (25) 4/0/21 -> 5/0/20; «до» - тот же скрипт на коде HEAD (data/_review/t115/run_head.py, проверки года нет); воспроизводит train+val 60/4/124
  - ЧЕСТНО: на test новая тихая ошибка - Чернигов 15.11 прочитан «111.2026» -> 01.11 (трёхзначная DMM.YYYY = потерянная цифра дня, верна только при потере ведущего нуля; на train+val было видно по 711/011, при выборе пропустил). Убирать её после test = выбор по test, вынесено в чат; без неё train+val 86/3/99, test 31/0/21
  - карточка: раздел T-115, обновления в T-093 (заголовок Сум читается) и T-111 (дата Чернигова); артефакты data/_review/t115/ (не в git)
  - для ревьюера: cd ml; .venv/Scripts/python.exe -m unittest tests.test_photo_date; CUDA_VISIBLE_DEVICES= .venv/Scripts/python.exe -X utf8 eval_schedule_dates.py --splits train,val (сравнить с data/_review/t115/after_dates_trainval.log); server/.venv/Scripts/python.exe -m pytest server/tests/test_infer.py -k misread
