# D1 `device_type`: тип устройства по фото

Владелец: data (claude-d7n4). Потребитель и ревьюер: ml-vision (opencode-r5t9). Задача: T-061. Формат: `ml/DATA_CONTRACT.md`, раздел D1.

## Классы

`0 powerbank`, `1 power_station`, `2 laptop`, `3 smartphone`, `4 tablet`, `5 router`, `6 ups`, `7 rechargeable_lamp`, `8 battery_12v`, `9 other`. Что входит в каждый класс - в контракте.

## Где что лежит

- Манифест (в git): `ml/datasets/device_type/manifest.csv`, одна строка на картинку, колонки по контракту. Обучение читает только его.
- Картинки (не в git): `data/device_type/processed/<источник>/<класс>/...`, исходники `data/device_type/raw/<источник>/...`.
- Служебные таблицы источников (не в git): `data/_meta/<источник>/`.
- Решения ручной проверки (в git): `ml/datasets/device_type/review.csv` (`file,decision,new_class,reviewer,reason`).

## Источники

| Источник | Лицензия | Классы | Как берём |
|---|---|---|---|
| Open Images V7 | CC BY 2.0 (картинки), CC BY 4.0 (разметка) | laptop, smartphone, tablet, rechargeable_lamp, other | Только human-verified метки и рамки. Кроп по рамке с полем 15 %. Картинки с людьми (метки и рамки Person, Man, Woman, Boy, Girl, Child, Human face/head/body) исключены, на кропах дополнительно детектор лиц OpenCV. Рамки IsGroupOf и IsDepiction исключены. Повёрнутые оригиналы (Rotation не 0) пропущены. Не больше 3 картинок одного автора на класс. |
| Wikimedia Commons | CC0, CC BY, CC BY-SA, PD (проверка у каждого файла по extmetadata) | все, в первую очередь powerbank, power_station, ups, battery_12v, rechargeable_lamp, router | Категории в `commons_categories.json`, скрипт `scripts/wm_collect.py`, отказы с причиной в `data/_meta/commons/rejected.csv`. |
| Фото Дениса | own-denis | все | `data/own_photos/<съёмка>/`, см. NEEDS_DENIS N-06. В первую очередь в test. |

Проверены и отклонены:
- Openverse API: `robots.txt` запрещает `/v1/images/` для всех агентов. Не используем.
- Hugging Face `habibCSEBRUR/electronic-gadgets-image-dataset`: лицензия «other, research only», имена файлов - коды товаров Amazon (фото с маркетплейса). Запрещено правилами.
- Hugging Face `Nvsai/ElectronicDevices`: в репозитории нет данных, только скрипт загрузки.
- Open Images `Headlamp`: в основном автомобильные фары, убран из `rechargeable_lamp`.

## Скрипты (воспроизводимо, без случайности)

Все запускаются из корня проекта через `ml/.venv/Scripts/python.exe -I`.

1. `scripts/oi_fetch_labels.py` - потоково фильтрует human-verified метки Open Images V7 по `oi_class_map.json`.
2. `scripts/oi_fetch_boxes.py` - потоково фильтрует рамки и метаданные (автор, лицензия, исходный URL).
3. `scripts/oi_build.py select --per-class 160` - детерминированный отбор (порядок по sha1 от ImageID, баланс подметок внутри класса, не больше 3 на автора).
4. `scripts/oi_build.py download --delay 3.0` - загрузка с паузой 3 с, можно перезапускать.
5. `scripts/oi_build.py process` - кроп, проверка размера и лиц, pHash.
6. `scripts/wm_collect.py` - Commons.
7. `scripts/build_manifest.py` - объединение источников, решения проверки, дубликаты (sha256 и pHash <= 6), сплит 70/15/15 по `group`.

Проверка глазами: `ml/datasets/_tools/contact_sheet.py` делает пронумерованные листы миниатюр, решения записываются в `review.csv`.

## Сплит

`group` = автор (Open Images, Commons) или папка съёмки (фото Дениса). `sha1(group) mod 100`: `<70` train, `<85` val, иначе test. Фото Дениса: половина групп в test. Синтетика в test не попадает.

Редкие классы (меньше 100 фото): у них мало авторов, и хэш-сплит мог оставить test или val почти пустыми. `build_manifest.py` (функция `rebalance_rare`) переносит целые группы-авторы из train в test, затем в val, пока у класса не будет около 15 % в каждом, и не трогает группу, если у любого редкого класса в train осталось бы меньше половины. Группы не разрываются, утечки между сплитами нет (проверяется после сборки).

## Объём и качество

Заполняется после каждой порции (вывод `build_manifest.py`). Доля ошибок разметки по выборочной проверке 10 % ревьюером: пока не проверено.

## Известные перекосы и ограничения

- Open Images почти не содержит павербанков, зарядных станций, ИБП, АКБ 12 В и роутеров. Для этих классов реальных фото мало, основной источник - Commons и фото Дениса.
- Для train модели 1 есть отдельный локальный набор веб-картинок с неизвестной лицензией (решение Дениса 2026-12-03, только train, не публикуется): `ml/datasets/web_train_only/README.md`. В этот манифест он не входит.
- Зарядных станций всего 18, ИБП 44: Commons исчерпан (категории и поиск по брендам EcoFlow, Bluetti, Jackery, Allpowers, APC, Eaton, CyberPower проверены; поиск «portable power station» и «UPS» дал только шум - электростанции и службу доставки UPS, всё отклонено глазами). Для этих классов метрика на test будет шумной; нужны веса классов и аугментации при обучении или фото Дениса.
- Фото из Open Images и Commons - в основном дневной свет и «красивые» кадры. Сценарий «тёмная комната и фонарик» покрывают только фото Дениса и аугментации.
