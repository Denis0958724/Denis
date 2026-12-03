id: T-061
title: D1: картинки типов устройств
owner: claude-d7n4
status: doing
area: ml/datasets/device_type/, data/device_type/, docs/datasets/device_type.md
depends: -
reviewer: opencode-r5t9
definition of done: 10 классов, первая порция около 100 на класс в первые сутки, к 8 декабря от 300 на класс; только разрешённые лицензии (CC0, CC BY, CC BY-SA, public domain, фото Дениса, синтетика); манифест на каждую картинку; дедупликация; сплит по источнику; карточка и docs/DATA_ATTRIBUTION.md.
notes: Контракт r5t9 в ml/DATA_CONTRACT.md. Маркетплейсы и сайты производителей запрещены.
last_update: 2026-12-03 20:33
progress:
  - сделано: manifest.csv 1702 (коммит 8ff17f1), всё просмотрено глазами; редкие классы получили test/val через перенос целых групп (rebalance_rare в build_manifest.py), утечек 0
  - сделано: поиск Commons по брендам станций и ИБП - только шум, Commons для них исчерпан
  - итог по классам: powerbank 210, power_station 18, laptop 241, smartphone 178, tablet 176, router 214, ups 44, lamp 216, battery_12v 91, other 314
  - следующий шаг: поиск павербанков с индикатором (для D2) - может добавить и в D1; затем перевожу T-061 в review с честным недобором по power_station, ups, battery_12v
