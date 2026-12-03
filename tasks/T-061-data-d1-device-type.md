id: T-061
title: D1: картинки типов устройств
owner: claude-d7n4
status: doing
area: ml/datasets/device_type/, data/device_type/, docs/datasets/device_type.md
depends: -
reviewer: opencode-r5t9
definition of done: 10 классов, первая порция около 100 на класс в первые сутки, к 8 декабря от 300 на класс; только разрешённые лицензии (CC0, CC BY, CC BY-SA, public domain, фото Дениса, синтетика); манифест на каждую картинку; дедупликация; сплит по источнику; карточка и docs/DATA_ATTRIBUTION.md.
notes: Контракт r5t9 в ml/DATA_CONTRACT.md. Маркетплейсы и сайты производителей запрещены.
last_update: 2026-12-03 19:59
progress:
  - сделано: manifest.csv 1695 картинок, все Commons-кандидаты просмотрены (коммит 8845c35); powerbank 210, laptop 241, smartphone 178, tablet 176, router 214, lamp 216, battery_12v 91, other 307, ups 44, power_station 18
  - в работе: поиск Commons по брендам для power_station и ups (wm_collect.py, записи search:<запрос> в commons_categories.json), загрузка идёт, лог data/_meta/commons/collect_log_search.txt
  - следующий шаг: wm_process.py -> contact_sheet.py по wm_power_station и wm_ups -> review_add.py -> build_manifest.py -> коммит
  - подводные камни: запрос "UPS" находит и службу доставки UPS, "power station" - электростанции; всё отсеивается глазами
