id: T-068
title: Картинки из веба (лицензия неизвестна): чистка и подключение только в train
owner: claude-d7n4
status: doing
area: ml/datasets/web_train_only/ (только скрипты и README, без списков файлов и ссылок), data/images/web/, data/_meta/web/
depends: решение Дениса (SUPERVISOR 2026-12-03 21:15)
reviewer: ANY
definition of done: 1715 картинок data/images/web/ отфильтрованы (размер, лица YuNet, почти-дубли pHash в том числе против val/test D1 и D2, CLIP zero-shot по классу, просмотр глазами); итог - локальный манифест data/_meta/web/train_only.csv (не в git) с split=train для всех строк и пометкой source=web-unknown-license; ни одна ссылка и ни одно имя файла этого набора не попадает в git; ml-vision знает, как подключить; карточки датасетов честно описывают этот источник.
last_update: 2026-12-03 21:51
progress:
  - сделано: задача заведена, замок locks/T-068.lock
  - следующий шаг: скрипт ml/datasets/web_train_only/scripts/process_web.py (размер, лица, pHash против всего D1/D2), затем CLIP-оценка и листы для просмотра
