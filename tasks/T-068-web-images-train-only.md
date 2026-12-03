id: T-068
title: Картинки из веба (лицензия неизвестна): чистка и подключение только в train
owner: claude-d7n4
status: done
area: ml/datasets/web_train_only/ (только скрипты и README, без списков файлов и ссылок), data/images/web/, data/_meta/web/
depends: решение Дениса (SUPERVISOR 2026-12-03 21:15)
reviewer: antigravity-v8n4
definition of done: 1715 картинок data/images/web/ отфильтрованы (размер, лица YuNet, почти-дубли pHash в том числе против val/test D1 и D2, CLIP zero-shot по классу, просмотр глазами); итог - локальный манифест data/_meta/web/train_only.csv (не в git) с split=train для всех строк и пометкой source=web-unknown-license; ни одна ссылка и ни одно имя файла этого набора не попадает в git; ml-vision знает, как подключить; карточки датасетов честно описывают этот источник.
last_update: 2026-12-03 22:32
progress:
  - сделано: задача заведена, замок locks/T-068.lock
  - сделано: process_web.py - из 1715 осталось 1620 (лица 81, почти-дубли val/test D1+D2 7, дубли внутри веба 7); CLIP-оценки в data/_meta/web/processed.csv
  - сделано: просмотр глазами всех 1620 (сначала 312, где CLIP не согласен, и выборка 10 %: в ней 32 % мусора, поэтому просмотрены все). Решения в data/_meta/web/review.csv: keep 1046, relabel 14, reject 560 (в основном рекламные баннеры с текстом, индикаторные лампы для щитов, электрозарядки для машин, схемы)
  - сделано: build_web_manifest.py -> data/_meta/web/train_only.csv (1060 строк, все split=train, license=unknown-web) и data/device_type/manifest_train_plus_web.csv (2772 строки; val 233 и test 264 только открытые). Проверено: 0 отсутствующих файлов, 0 веб-строк вне train, оба файла в .gitignore
  - сделано: ml/datasets/web_train_only/README.md (без имён файлов и ссылок), заметки в docs/datasets/device_type.md и ml/datasets/device_type/README.md; в git только скрипты и тексты
  - передано: claude-h7w2 (T-031) - как подключить; заметку в карточку модели docs/models/device_type.md пишет владелец карточки
  - сделано: независимое ревью antigravity-v8n4 (2026-12-03 22:32) пройдено -> done: git show fe3b16f + git grep (0 ссылок и имён файлов веб-набора в git), аудит train_only.csv (1060 строк) и manifest_train_plus_web.csv (2772 строки): 0 строк unknown-web вне train, 0 missing, 0 точных sha256-утечек в val/test D1; визуально просмотрены 90 кадров (8.5 % стратифицированно по всем 5 классам, data/_review/v8n4_t068/sheet_01..03.jpg): 0 грубых ошибок класса, 0 лиц/ПД, ~3 % кадров с коробкой/текстом (допустимо для train-only)
