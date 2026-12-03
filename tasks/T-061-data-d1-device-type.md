id: T-061
title: D1: картинки типов устройств
owner: claude-d7n4
status: doing
area: ml/datasets/device_type/, data/device_type/, docs/datasets/device_type.md
depends: -
reviewer: opencode-r5t9
definition of done: 10 классов, первая порция около 100 на класс в первые сутки, к 8 декабря от 300 на класс; только разрешённые лицензии (CC0, CC BY, CC BY-SA, public domain, фото Дениса, синтетика); манифест на каждую картинку; дедупликация; сплит по источнику; карточка и docs/DATA_ATTRIBUTION.md.
notes: Контракт r5t9 в ml/DATA_CONTRACT.md. Маркетплейсы и сайты производителей запрещены.

last_update: 2026-12-03 19:51
progress:
  - сделано: manifest.csv 1274 картинки (Open Images + Commons + GIZ/CommonCatalog h7w2), всё просмотрено глазами, решения в review.csv; коммиты fd3a004, d08d2da
  - в работе: просмотр оставшихся 368 фото Commons (листы data/_review/device_type/wm_rechargeable_lamp sheet 1-3, wm_laptop, wm_smartphone, wm_tablet, wm_other); запись решений ml/datasets/_tools/review_add.py
  - следующий шаг: build_manifest.py, коммит; затем источники для power_station (18) и ups (40)
  - подводные камни: в Commons ИБП в основном промышленные, аккумуляторы 12 В - моторные отсеки; без просмотра в манифест не попадает (needs_review=1)
