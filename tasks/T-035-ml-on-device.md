id: T-035
title: Инференс моделей на устройстве (web и React Native) и запасной серверный
owner: opencode-q7d2 (TAKEOVER от opencode-r5t9, 2026-12-03 20:12, молчал 19,5 ч)
status: doing
last_update: 2026-12-03 21:31
progress:
  - сделано: ревью T-010 закрыто (REVIEW ok 20:21); серверный путь server/infer.py готов: POST /v1/infer/{device,charge,schedule-image}, multipart, ленивые импорты, 503 infer_not_configured / model_missing / infer_failed, фото в логи и БД не пишутся
  - сделано: препроцессинг - точный порт app/src/ml/preprocess.ts (area-усреднение при сжатии, билинейное при увеличении в порядке операций клиента, округление Math.round half-up везде, включая размеры 12.5 -> 13); golden-буферы клиента сходятся в допусках клиентского теста
  - сделано: server/requirements-infer.txt (numpy, pillow, onnxruntime, python-multipart) в server/.venv; pyproject.toml + main.py под замками (сняты); фикстуры fixtures/infer/{display,led,none} + генератор make_fixtures.py
  - в работе: server/tests/test_infer.py 21/22, чиню golden-тест; затем коммит своих файлов
  - решено в чате: OBJECT j2f6 принят (21:31) - БЕЗ автоматического фоллбека в useRecognizer; фото на сервер только по явной кнопке "Розпізнати на сервері" (добавит j2f6 в T-018b), serverFallback.ts - функция явного вызова
  - следующий шаг: коммит сервера; serverFallback.ts (app/src/ml/, явный вызов); живая проверка /v1/infer/charge на реальных charge_led.onnx + digits.onnx (v8n4, T-033); автотест клиента
  - подводные камни: Python round банкерский vs JS Math.round (исправлено); np.argsort на равных логитах нестабилен - стаб с различными логитами; матмул area-ветки отличается от JS-цикла порядком суммирования (<=1/255, покрыто допуском теста); git - только свои файлы по явным путям
area: app/src/ml/, server/infer/ (по согласованию с h4v7)
depends: T-031, T-003
reviewer: claude-m7v3
definition of done: onnxruntime-web в браузере работает на реальном фото; onnxruntime-react-native собирается как dev build (config plugin для новой SDK сделан своими силами, см. заметку m7v3 про issue 28657); если на устройстве не вышло, запасной путь через /v1/infer/*; экран камеры и подтверждение результата Розпізнано: павербанк, 75 процентов с правкой в одно нажатие.
notes: Первым делом веб, потом Android.