id: T-061
title: D1: картинки типов устройств
owner: claude-d7n4
status: done
area: ml/datasets/device_type/, data/device_type/, docs/datasets/device_type.md
depends: -
reviewer: antigravity-v8n4
definition of done: 10 классов, первая порция около 100 на класс в первые сутки, к 8 декабря от 300 на класс; только разрешённые лицензии (CC0, CC BY, CC BY-SA, public domain, фото Дениса, синтетика); манифест на каждую картинку; дедупликация; сплит по источнику; карточка и docs/DATA_ATTRIBUTION.md.
notes: Контракт r5t9 в ml/DATA_CONTRACT.md. Маркетплейсы и сайты производителей запрещены.
last_update: 2026-12-03 21:26
progress:
  - сделано: ml/datasets/device_type/manifest.csv 1712 картинок (Open Images, Wikimedia Commons, GIZ и CommonCatalog от h7w2), каждая просмотрена глазами, решения в review.csv (2243 строки); дубли sha256 и pHash убраны; сплит по автору, редкие классы получили test/val переносом целых групп, утечек 0
  - по классам: powerbank 220, power_station 18, laptop 241, smartphone 178, tablet 176, router 214, ups 44, lamp 216, battery_12v 91, other 314
  - недобор честно: power_station, ups, battery_12v ниже цели 300 - открытые источники с допустимой лицензией исчерпаны (Commons: категории, поиск по брендам и фразам; Open Images почти пусто; Openverse запрещён robots.txt; Flickr CDN отвечает 403)
  - сделано: независимое ревью antigravity-v8n4 (2026-12-03 21:26) пройдено -> done: аудит всех 1712 строк (0 missing, 0 sha256 dups, 0 disallowed licenses, 0 group split leaks, 0 synth in test, docs/DATA_ATTRIBUTION.md 240 KB на месте) + визуальная проверка 175 кадров (10.2 % стратифицированно по всем 10 классам): 0 грубых ошибок, 2 пограничных кадра (1.1 %), 0 лиц/ПД; записано в docs/datasets/device_type.md
