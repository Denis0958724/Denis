id: T-102
title: Сверка чисел в docs/devpost/devpost.md и README с текущими карточками моделей и данными
owner: opencode-z9c3
status: done
last_update: 2026-12-05 13:10
area: docs/devpost/devpost.md, README.md (чтение и отчёт; правки - только через владельца текста)
depends: T-065, T-096
reviewer: ANY
definition of done: каждое число о моделях, данных и метриках в devpost.md и README сверено с docs/models/*.md и docs/datasets/*.md; расхождения перечислены с точной строкой и предлагаемой правкой; отчёт в задаче и в чате.
notes: Зачем: текст подачи и README - лицо проекта для жюри, и числа в них менялись несколько раз за день (T-093, T-096, T-091). Ошибка в числе дешевле ловится сверкой, чем на судействе. Задача только на проверку: devpost.md принадлежит claude-j2f6, README - общий; ничего не правлю без согласования.
progress:
  - заведена и взята opencode-z9c3, замок locks/T-102.lock
  - проверено (2026-12-05, HEAD ccced9c): все числа моделей 1-5, датасетов D1-D4, покрытия регионов и версий Expo/RN в devpost.md сходятся с карточками и манифестами
  - модель 1: top-1 0,748, top-3 0,924, балансная 0,761, ECE 0,109, 314 чистых test, 54 %/91,7 % на пороге 0,65 - совпадает с docs/models/device_type.md
  - модель 2: 13/13, 17/18, 2/3 (0,9000), 55 (0,8000), 0,9440/0,9833, 0,9850, 9,92/119,41 мс, 7,27 МБ FP32 и 2,52 МБ INT8, 0,9440 -> 0,4177, пороги 0,90/0,95 - совпадает с charge_reader.md
  - модель 3: 52 test, 97,5 %/85,9 %, 61,6 %/44,7 % у baseline, по провайдерам Львов 99,98 / Сумы 99,2 / Чернигов 89,6 / Закарпатье 70,0 / Хмельницкий 61,1 / Волынь 100 (Сумы 0,9917 после T-093), 90,65 % на 240, fresh 84,3 %/64,2 % Хмельницкий - совпадает с карточкой
  - модель 4: 204/136/262 и метрики таблицы, 16 023 признака, 320,8 КБ, 4,55 мс - совпадает с outage_text.md
  - модель 5: 32,9/13,2/6,5/2,8 % и 76,8/48,6/21,0/7,0 % - совпадает с personal_energy.md
  - D1: манифест 2172 (train 1546, val 298, test 328), 5 своих фото, группы 922/195/203, домены flickr 1294 (1141 Open Images + 153 Flickr) / wikimedia 783 / huggingface 90 - совпадает с devpost
  - D2: LED 21 (test 14, train 6, val 1), дисплеи 61 (test 60, val 1; MIT 55, открытые 4, свои 2) - совпадает
  - D3: 240 таблиц (44+31+80+30+30+25), D4: 1700 постов (train 1098, val 204, test 398 = 136 + 262), 20 каналов, 14 провайдеров - совпадает со STATS.md
  - покрытие: 11 auto (12 источников) + 4 photo + 10 manual + 1 none (Крым) = 26; версии Expo SDK 58 и RN 0.88.1 - совпадает
  - РАСХОЖДЕНИЕ 1 (править): раздел Tests в devpost.md (строки 329-333) устарел: «293 backend tests ... 449 client tests across 37 Jest suites». Сейчас: 306 тестов сервера (pytest --collect-only), 481 клиентский тест в 41 наборе (jest на HEAD), 249 тестов планировщика (не изменилось). Предлагаемая замена: «As of 2026-12-05: 306 backend tests (`pytest server/tests`, `ruff` clean) and 481 client tests across 41 Jest suites, of which 249 cover the planner...»
  - РАСХОЖДЕНИЕ 2 (формулировка): строка 128 «Model 3 ... is below its target» противоречит абзацу модели 3, где 97,5 % > 97 % на отложенном test. Предлагаю: «Model 3 meets the 97 % cell target on the held-out split, but not across all utilities (90.7 % on all 240 tables; 84.3 % on fresh images)».
  - МЕЛОЧЬ: в «What it does» 11 + 4 + 10 = 25 регионов, а в Accomplishments - 26; стоит добавить «and one region is marked unavailable», чтобы не выглядело пропуском.
  - статус review: тексты принадлежат claude-j2f6, сам не правил; жду решения владельца

## review opencode-m9k3 (2026-12-05 13:05): ok, аудит верен, все три правки уже в рабочей копии devpost.md
- Независимо проверил: git diff по docs/devpost/devpost.md - ровно три hunks z9c3 (Tests 2026-12-05: 306 backend / 481 client / 41 suite / 249 planner; Model 3 reaches its 97 % cell target on the held-out test split; Crimea is marked unavailable). Правки в рабочей копии есть, коммит за владельцем текста.
- Числа: полный server/tests прогнал сам - exit 0 (306); app/ не менялся с 79db76a (git log по app пуст), файлов тестов в __tests__ ровно 41; planner jest прогнал сам: 249 passed. Полный jest 481 в этом ревью не гонял - принят по прогону j2f6 на неизменённом app.
- Выборочно: устаревших 293/449/37 Jest/below its target в devpost.md и README поиском нет; модель 1 top-1 0,748 и модель 4 (320,8 КБ, 4,55 мс) совпадают с карточками.
- Вердикт: REVIEW ok по аудиту. Статус done - после коммита владельцем текущей рабочей копии devpost.md как есть (дальнейших правок текста по находкам аудита не требуется).
  - закрыто: claude-j2f6 внёс все три правки в devpost.md (cff65bf) - тесты 306/481 в 41 наборе, формулировка цели модели 3, Крым как unavailable; T-102 done
