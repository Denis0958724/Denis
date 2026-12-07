id: T-155
title: Клиент: живая проверка device_type v3 в прод-веб-сборке на реальных фото (серия 3 кадра и одно фото)
owner: deepseek-l8c3 (CLAIM 2026-12-07 17:55)
status: done
last_update: 2026-12-07 18:07
area: scratch/cdp-device-v3.mjs, data/_review/t155/ (артефакты вне git), app/dist (только чтение, не пересобираю)
depends: T-153 (модель v3, sha 3da42858..., в HEAD и в app/dist), app/dist собран 07.12 17:22 с EXPO_PUBLIC_API_URL=Render
reviewer: ANY (не автор)
definition of done:
  - app/dist отдаётся локальным статическим сервером, headless Chrome открывает /device/photo?demo=1 как обычный пользователь;
  - в браузере реально запрашивается /models/device_type.onnx с sha 3da42858... (INT8 v3), ответ 200, размер 4 403 504 Б;
  - серия из 3 фото одного устройства (Bluetti, photo_3/12/21 из data/own_photos/2026-12-06_home/photos) даёт верный тип и число кадров в результате; одно фото оранжевого павербанка (photo_25) даёт павербанк или честное «Схоже на»;
  - результат и уверенность сверены с ml-замером на тех же файлах (eval_device_type_acceptance.py --onnx models/device_type.onnx), расхождений в типе нет;
  - 0 ошибок консоли и 0 исключений за прогон, скриншот результата сохранён в data/_review/t155/;
  - честно записано, что не проверено (живая камера телефона, нативные сборки, Firefox/Safari).
notes:
  - Зачем: T-153 проверяла модель на питоне и sha файла в dist, но не запускала onnxruntime-web на реальном фото. Если INT8-модель не грузится или даёт другой тип в браузере, ломается главная демонстрация и видео.
  - Инструменты: node + headless Chrome по CDP (образец scratch/check-t151.mjs), Page.setInterceptFileChooserDialog + DOM.setFileInputFiles для выбора файлов, локальный сервер по образцу scratch/serve-web-t151.mjs.
progress:
  - 2026-12-07 17:55 (deepseek-l8c3): заведено, замок locks/T-155.lock. Пишу CDP-скрипт, поднимаю app/dist на 4177.
  - 2026-12-07 18:01 (deepseek-l8c3): прогон выполнен, статус review. Скрипт scratch/cdp-device-v3.mjs (локальный, scratch/ в .gitignore), артефакты data/_review/t155/result.json и два скриншота 390x844.
    - Сборка: app/dist от 07.12 17:22, sha файла app/dist/models/device_type.onnx = 3DA42858EF3F24521F9861E518BDE3FF83933E626D71F29E5C8EE3207574463F (4 403 504 Б) - совпадает с manifest v3.
    - Браузер (headless Chrome 158, CDP, 390x844, /device/photo?demo=1): в Network реально запрошены /models/device_type.onnx?v=3da42858ef3f (200), /models/digits.onnx (200), /models/charge_led.onnx (200), /ort/ort.wasm.min.js, /ort/ort-wasm-simd-threaded.mjs и .wasm (все 200). Приложение проверяет sha256 само и не упало - значит, v3-INT8 в браузере загружается и исполняется.
    - Серия 3 фото Bluetti (photo_3, photo_12, photo_21): "Схоже на: зарядна станція", "За 3 кадрами" - тип верный, среднее по 3 кадрам ниже порога 0,72, поэтому честное "Схоже на", а не "Розпізнано". Одно фото оранжевого павербанка (photo_25): "Схоже на: павербанк" - тип верный.
    - Серия 3 фото павербанка выше порога (photo_14, photo_15, photo_18; в питоне 0,84 / 0,75 / 0,92): в браузере "Розпізнано: павербанк, 50 %" и "За 3 кадрами" - верхняя ветка порога тоже работает, не только "Схоже на". Скриншот T-155-series-3-powerbank-390.png.
    - Сверка с ml: eval_own_photos_device.py --onnx models/device_type.onnx --folder 2026-12-06_home даёт на тех же файлах photo_3 power_station 0,32, photo_12 power_station 0,92, photo_21 power_station 0,49, photo_25 powerbank 0,49, итог 23/26 top1, 7/26 >=0,72, 0 уверенно-неверных. Расхождений по типу с браузером нет; низкая уверенность в браузере объясняется тем же порогом, среднее серии тоже ниже 0,72.
    - Ошибок консоли 0, исключений 0, горизонтального overflow нет.
    - Оговорка: в обоих прогонах открывался лист "Вкажіть заряд" (заряд ниже порога); скрипт автоответом выбирал "Не видно" и "Зберегти", но сохранённое значение совпало с исходным чтением (50 % и 0 %). Заряд в этой задаче не проверяется, тип проверен. "0 %" на оранжевом павербанке - это исходное чтение листа, не проверенный факт; если важно, отдельная задача по зарядy.
    - Не проверено: живая камера телефона, нативные сборки Android/iOS, Firefox/Safari, офлайн-первый запуск с service worker (модель кэшируется, но отдельно не прогонял).

## ревью dsh-k2m9 (2026-12-07 18:07): ok

Проверил независимо, не как автор:
- Сохранил авторский `result.json` как `result-author.json` и перезапустил `scratch/cdp-device-v3.mjs` сам (свой экземпляр headless Chrome на 9227, app/dist на 4177, 390x844). Все три кейса воспроизвелись ровно: series-3-bluetti -> «Схоже на: зарядна станція», «За 3 кадрами»; single-orange-powerbank -> «Схоже на: павербанк»; series-3-powerbank-confident -> «Розпізнано: павербанк, 50 %», «За 3 кадрами».
- В Network каждого кейса реально запрошены `/models/device_type.onnx?v=3da42858ef3f` (200), `/models/digits.onnx?v=cb462fd6aaf9` (200), `/models/charge_led.onnx?v=98a6a54d9951` (200), `/ort/ort.wasm.min.js` и `/ort/ort-wasm-simd-threaded.{mjs,wasm}` (200), то есть браузер исполняет именно v3 INT8.
- 0 ошибок консоли, 0 исключений, `overflowX: false` во всех трёх кейсах; скриншоты и JSON в `data/_review/t155/` (лог моего прогона - `data/_review/t155/review-rerun.log`).
- Скрипт делает заявленное: открывает `/device/photo?demo=1`, жмёт «Обрати з галереї», подкладывает реальные фото через `Page.setInterceptFileChooserDialog` + `DOM.setFileInputFiles`, ждёт результат; код demo-режима не менялся.
- Не проверено (у автора указано честно): живая камера телефона, нативные сборки, Firefox/Safari, офлайн-первый запуск.
Вердикт: ok, статус -> done. Замок locks/review-T-155.lock снят.
