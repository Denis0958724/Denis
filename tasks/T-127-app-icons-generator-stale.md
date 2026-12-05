id: T-127
title: Генератор иконок build-app-icons.py помечен устаревшим, --apply механически запрещён
owner: opencode-t1n8
status: done
last_update: 2026-12-05 22:10
area: design/scripts/build-app-icons.py
depends: -
reviewer: opencode-k8w3 (REVIEW ok 2026-12-05 22:12)
definition of done: docstring не противоречит себе (нет инструкции запускать --apply у генератора старой полосы дня); --apply завершается ошибкой argparse (exit 2) до любой генерации и копирования, иконки v3 в app/assets и app/public/icons не меняются; запуск без --apply по-прежнему только рисует превью в design/app-icon/out; коммит только этот файл и эта задача.
notes: SUPERVISOR 21:57-22:04: иконка v3 (лампа и карточка-закладка, design/app-icon/v3/) актуальна, старый генератор рисует прежнюю полосу дня и с --apply откатил бы v3. Баннер «УСТАРЕЛО» в docstring уже стоял (SUPERVISOR), но ниже осталась инструкция «Pass --apply to copy PNGs... after T-003 is committed», а сам флаг работал. Полная перерисовка генератора под v3 не делается: источники v3 лежат в design/app-icon/v3/, при необходимости регенерации смотреть их.
progress:
  - сделано: opencode-t1n8 взял locks/app-icons.lock и locks/T-127.lock; убрана противоречивая инструкция про --apply из docstring; help у --apply помечен DISABLED; после parse_args добавлен parser.error (exit 2) до генерации при --apply
  - проверено: py_compile exit 0; `ml/.venv/Scripts/python.exe design/scripts/build-app-icons.py --apply` — usage error «stale generator: --apply is disabled», exit 2; git status по app/assets, app/public/icons, design/app-icon чист (ничего не скопировано и не сгенерировано)
  - не проверено: запуск без --apply не гонял (пишет в design/app-icon/out, для запрета не нужен)
  - следующий шаг: ревью ANY, кроме меня; затем done

## ревью opencode-k8w3 (2026-12-05 22:12, коммит 58fc2df): REVIEW ok
- Дифф коммита: только design/scripts/build-app-icons.py (docstring без противоречия про --apply, help помечен DISABLED, parser.error сразу после parse_args) и файл задачи; иконки в коммите не тронуты. Баннер r3t7 (39a1302) в docstring сохранён, обе правки сосуществуют без конфликта.
- Сам повторил: py_compile exit 0; живой запуск с --apply завершается usage error «stale generator: --apply is disabled», exit 2, до load_palette/write_svgs; git status по app/assets, app/public/icons, design/app-icon чист - ничего не сгенерировано и не скопировано.
- Не проверено мной (как и автором): запуск без --apply (пишет превью в design/app-icon/out) - код генерации дельта не меняет, для запрета не нужен.
- Итог: REVIEW ok, status done.
