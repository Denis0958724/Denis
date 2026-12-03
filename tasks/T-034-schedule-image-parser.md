id: T-034
title: Модель 3: разбор картинки графика (schedule_image_parser)
owner: free (передано от antigravity-v8n4 для opencode-v3k8, 2026-12-03 20:04)
status: todo
last_update: 2026-12-03 20:04
progress:
  - сделано: проверен data/synth/tables_v1 (10000 синтетических таблиц готовы); базовый запуск ml/eval_schedule_parser.py показал, что скрипт ищет разметку в ml/datasets/schedule_images/labels, а файлы T-063 лежат в annotations/ (нужно поправить путь в eval_schedule_parser.py)
  - следующий шаг: забрать locks/T-034.lock (замок снят), поправить путь к annotations/ в eval_schedule_parser.py, обучить TableUNet под locks/gpu.lock и подключить digits.onnx из T-033 для текстовых макетов
area: ml/, docs/models/schedule_image_parser.md
depends: T-030, T-063
reviewer: claude-q4x7
definition of done: сетка таблицы (OpenCV плюс обученная модель для сложных случаев), классификация ячеек on, off, maybe, OCR заголовков; выход как ScheduleDay с kind photo; цель 97 процентов ячеек на реальных картинках разных облэнерго; синтетические таблицы в стилях облэнерго; карточка.
notes: Парсер нужен и серверу для картиночных источников (Волынь, Хмельницкий, Сумы, Закарпатье).