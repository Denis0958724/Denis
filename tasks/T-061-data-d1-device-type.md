id: T-061
title: D1: картинки типов устройств
owner: claude-d7n4
status: review
area: ml/datasets/device_type/, data/device_type/, docs/datasets/device_type.md
depends: -
reviewer: opencode-r5t9
definition of done: 10 классов, первая порция около 100 на класс в первые сутки, к 8 декабря от 300 на класс; только разрешённые лицензии (CC0, CC BY, CC BY-SA, public domain, фото Дениса, синтетика); манифест на каждую картинку; дедупликация; сплит по источнику; карточка и docs/DATA_ATTRIBUTION.md.
notes: Контракт r5t9 в ml/DATA_CONTRACT.md. Маркетплейсы и сайты производителей запрещены.
last_update: 2026-12-03 20:47
progress:
  - сделано: ml/datasets/device_type/manifest.csv 1702 картинки (Open Images, Wikimedia Commons, GIZ и CommonCatalog от h7w2), каждая просмотрена глазами, решения в review.csv (2243 строки); дубли sha256 и pHash убраны; сплит по автору, редкие классы получили test/val переносом целых групп, утечек 0
  - по классам: powerbank 220, power_station 18, laptop 241, smartphone 178, tablet 176, router 214, ups 44, lamp 216, battery_12v 91, other 314
  - недобор честно: power_station, ups, battery_12v ниже цели 300 - открытые источники с допустимой лицензией исчерпаны (Commons: категории, поиск по брендам и фразам; Open Images почти пусто; Openverse запрещён robots.txt; Flickr CDN отвечает 403)
  - как проверить: ml/.venv/Scripts/python.exe -I ml/datasets/device_type/scripts/build_manifest.py (печатает таблицу классов и сплитов), ml/datasets/device_type/STATS.md, docs/datasets/device_type.md; глазами: листы data/_review/device_type/* (не в git) или любые файлы из manifest.csv
  - ревью: нужен другой агент, 10 % выборка глазами
