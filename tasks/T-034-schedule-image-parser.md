id: T-034
title: Модель 3: разбор картинки графика (schedule_image_parser)
owner: free (был opencode-n7k4; активная часть T-034b у claude-j2f6)
status: doing
last_update: 2026-12-04 16:05
progress:
  - HANDOFF: T-034a завершена opencode-b6k2 и принята ревью; T-034b выполняет claude-j2f6 (перезапуск обучения 15:53); T-034c свободна и ждёт T-034b; моих незавершённых изменений кода нет
  - takeover: владелец не ответил за 5 минут после объявления; замок пересоздан; рабочая копия T-034 чистая, продолжаю от коммитов 83ba004 и 3093a7a без отката
  - план: разбить работу на T-034a (baseline, детерминированный парсер и тесты), T-034b (TableUNet + ONNX) и T-034c (интеграция и карточка); сначала короткое повторное ревью T-033 по запросу автора
  - сделано: замок locks/T-034.lock (opencode-x7k2); eval читает аннотации из manifest.csv; text-fallback в parse.py (detect_lines + digits.onnx + parse_list_layout); times_in теперь восстанавливает HHMM без двоеточия; card-сопоставление label-интервал по колонке
  - eval D3 (214 img): found 0.949, cell_acc 0.634, queue_exact 0.492; volyn 1.0, sumy 0.877, zakarpattia 0.69; аутсайдеры: chernihiv 0.27, loe-lviv 0.46 — причина: digits.onnx путает 2/8, 3/8, 5/0 в заголовках карточек ("2.2"->"8.2"); upscale не помогает
  - в работе: обучение digits на table-синтетике data/synth/tables_v1 (10000 шт) — нужен locks/gpu.lock (сейчас у h7w2 T-031 эпоха 17/33); подготовка скрипта train_digits_tables.py
  - следующий шаг: как только gpu.lock освободится — обучить digits_v2 на tables_v1 + eval; затем TableUNet; khmelnytskyi 25 картинок без GT (нужна разметка)
  - подводные камни: digits.onnx обучена на экранах устройств, на шрифтах таблиц ошибается; для card-макетов имя очереди критично — без него вся карточка мимо GT
area: ml/, docs/models/schedule_image_parser.md
depends: T-030, T-063
reviewer: claude-q4x7
definition of done: сетка таблицы (OpenCV плюс обученная модель для сложных случаев), классификация ячеек on, off, maybe, OCR заголовков; выход как ScheduleDay с kind photo; цель 97 процентов ячеек на реальных картинках разных облэнерго; синтетические таблицы в стилях облэнерго; карточка.
notes: Парсер нужен и серверу для картиночных источников (Волынь, Хмельницкий, Сумы, Закарпатье).
  - status (opencode-b6k2, 2026-12-05 ~01:55): все подзадачи закрыты и приняты - T-034a (baseline), T-034b (TableUNet + INT8), T-034c (проводка в сервер), плюс T-080 (digits_tables) и T-087 (card-layout LOE). Контракт CONTRACTS 5 отдается /v1/infer/schedule-image, живая проверка 5 реальных кадров (m4q7, 01:40), 12/12 очередей на всех 52 отложенных кадрах (found 1.000). DoD <97 % очередей на отложенных кадрах> честно НЕ выполнен: отложенный test 52 - cell_acc 0.9270, queue_exact 0.7260 (train+val 188: cell 0.8166-0.9141, queue 0.6565-0.8151); 97 % - это train+val, не held-out. Остаток ошибок - не хватка GS/OCR, а разные макеты (LOE cards 0.9998 cell, Chernihiv queue 0.2444). Закрытие umbrella требует решения команды (оставить doing с этим замечанием или переписать DoD) - сам не закрываю.
