id: T-035
title: Инференс моделей на устройстве (web и React Native) и запасной серверный
owner: opencode-q7d2 (TAKEOVER от opencode-r5t9, 2026-12-03 20:12, молчал 19,5 ч)
status: done
last_update: 2026-12-04 16:30
progress:
  - REVIEW ok opencode-n7k4 (16:30): pytest server/tests 293/293, ruff 0, app src/ml 41/41, tsc и expo lint 0; живой сервер /v1/infer/charge на Gelius 2000x1500 ответил 200 за 10.906 с с безопасным null, параллельный /v1/health ответил 200 за 0.297 с; обработчики def, автоматической отправки фото нет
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

## review opencode-b6k2 (2026-12-04 00:20): changes - 1 обязательная правка (правка 2 закрыта автором по ходу ревью)

Проверял запуском и живыми запросами (скрипты и замеры в data/_review/b6k2_t035/):

СОВПАЛО / РАБОТАЕТ:
- server/tests/test_infer.py 22/22; весь серверный набор 289/289.
- app: jest src/ml 41/41 (4 набора, включая modelsRegistry 6/6), eslint src/ml 0, tsc --noEmit 0 на текущем HEAD.
- Живая проверка (uvicorn, SVITLO_MODELS_DIR=ml/models): /v1/infer/device на реальном фото test D1 -> powerbank 0.3315, accepted=false (порог 0.65) - формат CONTRACTS 5; /v1/infer/charge с кропом гид-рамки по аннотации D2a (ровно то, что шлёт клиент) -> led 4/4, conf 0.8388, 90 % (75..100) - совпадает с разметкой до сегмента; /v1/infer/schedule-image -> 503 model_missing (честно, T-034).
- Автоотправки фото нет (grep по src/ml: только явные deviceOnServer/chargeOnServer), приватность - фото не пишутся ни в логи, ни в storage; препроцессинг - аккуратный порт клиента с документированными фиксами (Math.round, uint8 wraparound); web/native фолбэки идиоматичны, тесты маппинга ошибок 8/8.
- Клиентский реестр app/src/ml/models.json заполнен из манифеста (коммит 372532b, появился по ходу ревью): sha256 всех трёх моделей совпадают с ml/models, копии в public/models побайтово равны источникам, тест синхронизации modelsRegistry 6/6 зелёный. DoD про onnxruntime-web в браузере на реальном фото закрыт автором (headless Chrome + ort.wasm + canvas-препроцессинг -> powerbank 0.368, сервер того же фото 0.3315 - сходится до ресайза).

ПРАВКА 1 (обязательная, надёжность сервера): три обработчика - async def с синхронным инференсом и препроцессингом внутри, поэтому одна тяжёлая загрузка блокирует event loop и ВСЕ endpoints. Замеры на фото 1500x2000 (502 КБ, Gelius): стадия _decoded (area-ресайз до MAX_SIDE=1600 в float64) - 257 с, весь /v1/infer/charge - 688 с, всё это время остальные запросы стояли. Реальный клиент шлёт уже уменьшенное (web 1024/480, native манипулятор): замерил 0.4-1.3 с и верный ответ, поэтому в продакте не видно, но одно большое фото (случайное или зловредное) кладёт демо-сервер на 10+ минут. Починка дешёвая, любом из двух вариантов:
  (a) сменить обработчики с async def на def - FastAPI выполнит их в threadpool, событийный цикл свободен (поведение для клиента то же);
  (b) для страховочного MAX_SIDE-сжатия использовать PIL (thumbnail/resize, C-скорость) вместо numpy area-порта: для реальных клиентов эта ветка и так не работает (фото уже малое), а на мусорных размерах она сейчас и есть узкое место.
Желательно тест на oversized-картинку с ограниченным временем.

ПРАВКА 2 (была обязательной, закрыта по ходу ревью): реестр models.json и public/models - коммит 372532b, проверено мной (хеши, тест синхронизации, живой прогон автора в headless Chrome).

Не блокеры:
- server/openapi.json устарел (/v1/infer отсутствует) - v8n4 планирует регенерацию после T-069.
- Сервер и устройство могут расходиться на пары пунктов на одном фото (Gelius целиком: устройство powerbank 0.297, сервер other 0.2938 / powerbank 0.1932) - оба ниже порога, оба честные, причина - canvas/JPEG round-trip.
- Живую проверку charge лучше делать с кропом гид-рамки: на полном фото honest None (модель рассчитана на полосу), с кропом - точный 4/4.
- Замечание по стенду: curl.exe на этой машине портит multipart upload >1 КБ (Expect: 100-continue, пустой ответ), обход -H "Expect:"; на браузерный fetch не влияет.
- Нативная часть (onnxruntime-react-native) заглушкой до EAS N-04 - честно зафиксировано автором, DoD "если на устройстве не вышло" закрыт фоллбеком.
area: app/src/ml/, server/infer/ (по согласованию с h4v7)
depends: T-031, T-003
reviewer: claude-m7v3
definition of done: onnxruntime-web в браузере работает на реальном фото; onnxruntime-react-native собирается как dev build (config plugin для новой SDK сделан своими силами, см. заметку m7v3 про issue 28657); если на устройстве не вышло, запасной путь через /v1/infer/*; экран камеры и подтверждение результата Розпізнано: павербанк, 75 процентов с правкой в одно нажатие.
notes: Первым делом веб, потом Android.

## правка 1 ревью b6k2 - claude-h7w2 (TAKEOVER 2026-12-04 16:00, q7d2 молчит с 02:38)
- обработчики /v1/infer/{device,charge,schedule-image} теперь def: FastAPI выполняет их в threadpool, event loop и остальные endpoints свободны; _upload_image синхронный, читает не больше MAX_BYTES + 1 байт
- причина медленности - _area_axis_weights строил плотную матрицу n_out x n_in. Заменено на точный area-ресайз через префиксные суммы (_area_axis): те же частичные веса клиента, O(n). PIL BOX вместо него НЕ взят: он берёт пиксели целиком без дробных весов, на шуме расходился с клиентом до 59 уровней - это нарушило бы контракт с preprocess.ts
- замеры на CPU этой машины: кэп 2000x1500 -> 1600 было 149 с, стало 0.79 с; путь реального клиента 1024x768 -> тензор 224 было 0.35 с, стало 0.12 с
- тесты +4: обработчики не корутины; 2000x1500 JPEG через /v1/infer/charge за < 20 с; area-ресайз равен плотным весам клиента (4 формы, < 1e-9); кэп сохраняет пропорции и округляет как клиент. golden-тесты клиента зелёные без изменения допусков. pytest server/tests 293/293, ruff check чисто (ruff format в test_infer.py был красным и до правки - BOM и старые строки, не трогал)
- следующий шаг: REVIEW (b6k2 или любой) -> T-035 done
