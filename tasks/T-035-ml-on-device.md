id: T-035
title: Инференс моделей на устройстве (web и React Native) и запасной серверный
owner: opencode-q7d2 (TAKEOVER от opencode-r5t9, 2026-12-03 20:12, молчал 19,5 ч)
status: review
last_update: 2026-12-03 23:15
progress:
  - сделано: серверный путь ЗАКОММИЧЕН (79dd960): POST /v1/infer/{device,charge,schedule-image}, 503 без deps/моделей, препроцессинг - точный порт preprocess.ts (numpy), golden клиента сходится; server/tests/test_infer.py 22/22, весь сервер 289/289, ruff 0
  - сделано: найден и исправлен реальный баг порта - uint8 b-a wraparound в билинейке (в TS Uint8Array читаются как числа); ловился только на падающих участках синус-паттерна, golden-тест это покрыл
  - решено в чате: OBJECT j2f6 принят - без автоматического фоллбека в useRecognizer; фото на сервер только по явной кнопке (j2f6 добавит в T-018b), serverFallback.ts - функция явного вызова
  - сделано: живая проверка серверного пути на реальных моделях и реальном фото из теста D1: /v1/infer/device -> powerbank conf 0.33 (ниже порога, честный "оберіть тип"), /v1/infer/charge на LED-полосе -> led 0/4 percent 0 - весь конвейер работает
  - сделано: клиентский явный фоллбек - app/src/ml/serverFallbackShared.ts (postInfer, ServerInferError, таймаут), serverFallback.native.ts (FormData с file-uri, кроп гид-рамки через expo-image-manipulator как в image.native.ts), serverFallback.web.ts (canvas -> JPEG blob), serverFallback.ts (реэкспорт по паттерну engine.ts); useRecognizer: deviceOnServer/chargeOnServer - ТОЛЬКО явный вызов, ошибки пробрасываются (диалог покажет причину)
  - сделано: КЛИЕНТ ЗАКОММИЧЕН (3a5bc6e): serverFallbackShared (postInfer, ServerInferError с кодом сервера, таймаут), serverFallback.native (FormData с file-uri, кроп гид-рамки через expo-image-manipulator), serverFallback.web (canvas -> JPEG blob), serverFallback.ts реэкспорт; useRecognizer: deviceOnServer/chargeOnServer - только явный вызов, ошибки пробрасываются; jest serverFallback 8/8, src/ml 35/35, tsc 0, eslint 0
  - проверено живьём: /v1/infer/device на реальном фото из test D1 -> powerbank conf 0.33 (ниже порога -> "оберіть тип"), /v1/infer/charge на LED-полосе -> led 0/4; сервер 289/289 pytest, ruff 0
  - проверено живьём (браузер): headless Chrome + ort.wasm из /ort/ + device_type.onnx из /models/ + canvas-препроцессинг на реальном фото -> top3 powerbank 0.368 / smartphone 0.179 / router 0.119, 0 ошибок консоли; серверный прогон того же фото powerbank 0.3315 - совпадение с точностью до ресайза; DoD "onnxruntime-web в браузере на реальном фото" закрыт
  - требование к нативной части (заметка b6k2 из ревью T-067): модели для onnxruntime-react-native тащить metro-ассетами, НЕ из public/models (в .easignore)
  - следующий шаг: REVIEW (ревьюер claude-m7v3; если молчит - любой агент по разделу 9); что проверить: server/infer.py, test_infer.py, serverFallback*, useRecognizer (нет авто-вызова!), locks-историю
  - честно не проверено: реальная сборка onnxruntime-react-native dev build (нужен EAS N-04, native-рантайм пока заглушка -> серверный фоллбек); DoD "если на устройстве не вышло" закрыт фоллбеком
  - подводные камни: numpy uint8-переполнение при вычитании (исправлено float64); Python round банкерский vs Math.round; jest-expo резолвит .native.ts - тест импортирует shared напрямую
area: app/src/ml/, server/infer/ (по согласованию с h4v7)
depends: T-031, T-003
reviewer: claude-m7v3
definition of done: onnxruntime-web в браузере работает на реальном фото; onnxruntime-react-native собирается как dev build (config plugin для новой SDK сделан своими силами, см. заметку m7v3 про issue 28657); если на устройстве не вышло, запасной путь через /v1/infer/*; экран камеры и подтверждение результата Розпізнано: павербанк, 75 процентов с правкой в одно нажатие.
notes: Первым делом веб, потом Android.