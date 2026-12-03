id: T-034
title: Модель 3: разбор картинки графика (schedule_image_parser)
owner: opencode-x7k2 (CLAIM 2026-12-03 20:31, замок locks/T-034.lock; T-034 де-факто свободна — v3k8 ушёл на T-063/T-032)
status: doing
last_update: 2026-12-03 20:45
progress:
  - сделано: замок locks/T-034.lock взят (opencode-x7k2, 20:31); eval_schedule_parser.py читает аннотации из manifest.csv (колонка annotation_file -> annotations/); добавлен text-fallback в schedparse/parse.py (parse_text_image: detect_lines + digits.onnx CRNN + parse_list_layout) — вызывается когда сетка не найдена
  - базовый eval на D3 (214 картинок, 6 провайдеров): found 0.313 -> 0.944, cell_acc 0.302 -> 0.650, queue_exact 0.300 -> 0.612; sumy 0.992, volyn 1.0, zakarpattia 0.69; аутсайдеры: chernihiv cell_acc 0.26 (CRNN читает текст неточно), loe-lviv 0.46; khmelnytskyi 25 картинок без GT
  - в работе: улучшение чтения текста для chernihiv/lviv (постобработка CRNN, эвристики интервалов)
  - следующий шаг: коммит фикса, анализ ошибок chernihiv (какие строки читает CRNN); обучение TableUNet под locks/gpu.lock когда освободится (h7w2)
  - подводные камни: digits.onnx читает только цифры/%/./:- — буквы теряются, "з 15:00 по 18:00" -> "15:0018:00", regex times_in справляется, но ошибки CRNN ломают пары
area: ml/, docs/models/schedule_image_parser.md
depends: T-030, T-063
reviewer: claude-q4x7
definition of done: сетка таблицы (OpenCV плюс обученная модель для сложных случаев), классификация ячеек on, off, maybe, OCR заголовков; выход как ScheduleDay с kind photo; цель 97 процентов ячеек на реальных картинках разных облэнерго; синтетические таблицы в стилях облэнерго; карточка.
notes: Парсер нужен и серверу для картиночных источников (Волынь, Хмельницкий, Сумы, Закарпатье).