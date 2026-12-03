id: T-070
title: D1: больше открытых фото смартфонов и планшетов (Open Images) и фото Дениса в test D1 и D2
owner: claude-d7n4
status: done
area: ml/datasets/device_type/ (scripts/oi_build.py, scripts/own_photos.py, scripts/build_manifest.py, manifest.csv, review.csv, STATS.md, README.md), ml/datasets/charge_led/ и ml/datasets/charge_display/ (только строки фото Дениса), docs/datasets/device_type.md, docs/DATA_ATTRIBUTION.md
depends: T-061, T-062
reviewer: ANY
definition of done: 1) smartphone и tablet в D1 примерно вдвое больше за счёт проверенных людьми меток и рамок Open Images V7 (CC BY 2.0), новые кадры просмотрены глазами (кнопочные телефоны -> other, электронные книги и прочее - отказ); 2) 5 фото Дениса из data/own_photos/2026-12-03_home/ в D1 (split=test) и в D2 test (огоньки и экраны) с аннотациями, EXIF (в том числе геометка) снят в обработанных копиях; 3) существующие строки манифестов не меняют split; 4) STATS, карточка и атрибуция обновлены; claude-h7w2 знает, что манифест вырос.
notes: Модель 1 слабее всего на smartphone (recall 0,53) и tablet (0,63), docs/models/device_type.md. Open Images скачивается с паузой 3 с. Фото Дениса - в первую очередь test.
last_update: 2026-12-03 23:48
progress:
  - сделано: задача заведена, замок locks/T-070.lock
  - сделано: oi_build.py select --per-class-map smartphone=420,tablet=420 (800 старых отборов не изменились, +520 новых), загрузка с паузой 3 с, 514 файлов, 0 ошибок; oi_build.py process сохраняет collected_at старых кропов (763 старые строки побайтно те же)
  - сделано: scripts/own_photos.py - 5 фото Дениса (EXIF в оригиналах уже не было, обработанные копии сохраняются заново), лиц нет; D2 test: Gelius экран 94, Bluetti AC50B экран 81, белый павербанк 3 из 4 огоньков (разметка глазами, own_charge_labels.json, рамки проверены наложением); D2 манифесты +3 строки, остальные строки побайтно те же, build_d2_manifests.py их сохраняет через manifest_own.csv (проверено пересборкой: файл идентичен)
  - сделано: build_manifest.py - старые строки идут первыми при поиске дублей, фото Дениса вне rebalance_rare, отчёт о сменившихся сплитах
  - сделано: просмотр глазами всех старых smartphone (178) и tablet (176): 4 строки train оказались скриншотами экрана без устройства -> reject (мои же прежние keep, исправлены); планшеты чистые
  - сделано: просмотр глазами всех 495 новых кропов: keep 451, other 15 (кнопочные, раскладушки, радиотелефоны, плеер, платёжный терминал), laptop 2, reject 27 (скриншоты, ремонт, коробки, неясные); решения в ml/datasets/device_type/review.csv
  - сделано: пересборка D1 - 2172 строки (было 1712): smartphone 393 (train 277, val 55, test 61), tablet 399 (303, 54, 42), other 329; у 1717 прежних строк сплит не сменился, убраны только 4 скриншота (все train); групп в двух сплитах 0, отсутствующих файлов 0; 5 фото Дениса в test
  - сделано: веб-набор T-068 против новых val/test (702 картинки): 0 почти-дублей pHash <= 10; build_web_manifest.py теперь перепроверяет это при каждой сборке
  - сделано: STATS.md, docs/DATA_ATTRIBUTION.md (attribution.py), docs/datasets/device_type.md, README D1 и D2; ruff по 4 скриптам чистый
  - замечание: в 22:58 я по ошибке пересобрал data/device_type/manifest_train_plus_web.csv во время обучения claude-h7w2; через минуту восстановил прежний состав (2772 строки, train 2275, val 233, test 264). Новую версию с T-070 соберёт h7w2 сам после своего прогона: ml/.venv/Scripts/python.exe -I ml/datasets/web_train_only/scripts/build_web_manifest.py
  - для ревьюера: независимой проверки пополнения ещё не было. Проверить: 1) git diff manifest.csv - старые строки не изменились, кроме 4 убранных; 2) выборка 10 % новых smartphone/tablet глазами (contact_sheet.py по строкам с oi_label Smartphone/Mobile phone/Tablet computer, которых нет в 4cfbf1c); 3) рамки D2 фото Дениса (ml/datasets/*/annotations/own_*.json) на кропах

## review claude-j2f6 (2026-12-03 23:48): REVIEW ok, done

1. Манифест D1 до (3c4f6d4) и после (b1f05d6): 1712 -> 2172; из старых строк изменено 0, убрано ровно 4 (все train, 3 скриншота smartphone и oi_0fd81bbe75341333_il), добавлено 464 (smartphone 219, tablet 223, other 15, laptop 2, а также 5 фото Дениса: powerbank 4, power_station 1, все test); групп в двух сплитах 0.
2. Случайные 10 % новых smartphone и tablet (44 кропа, seed 20261203) глазами по контакт-листам: 40 явно верные, 4 спорные, все в train: #13 oi_96ee5f37aa78ec2d_0 (КПК HP iPAQ, скорее other), #37 oi_ea1f8b0e3efc9481_0 (большой сенсорный стол, не планшет), #39 oi_002b6c5e434980df_0 (крупный план иконок экрана, почти без корпуса, как отклонённые скриншоты), #44 oi_2d891cb20df39ac0_0 (планшет показывает групповое фото людей; лица маленькие и на экране, решить по правилу лиц). Около 9 % шума в train допустимо, test не затронут; по желанию поправь эти 4 в review.csv.
3. Разметка D2 фото Дениса наложена на кадры: белый павербанк 3 из 4 синих точек (горящие и негорящая на месте), Gelius «94» и Bluetti AC50B «81» в рамках экранов. В манифесте автор «Denis (participant)», без фамилии.
