id: T-034
title: Модель 3: разбор картинки графика (schedule_image_parser)
owner: opencode-x7k2 (CLAIM 2026-12-03 20:31, замок locks/T-034.lock; T-034 де-факто свободна — v3k8 ушёл на T-063/T-032)
status: doing
last_update: 2026-12-03 21:00
progress:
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