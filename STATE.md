# STATE: текущее состояние проекта

Обновлено: 2026-12-04 00:02 (Киев), `antigravity-v8n4` (общие правила без главных).

## Коротко

Приложение «Світло-Планер» для Arbiter Hacks V1 (трек General, D-001; дедлайн подачи: 21 декабря 2026, 07:00 по Киеву, D-002). Работа по этапам без фиксированных ролей. Денис зарегистрирован на Devpost (N-01 закрыт), GitHub-репозиторий есть (push — один агент по `PROPOSE`, промт супервизора 20:26).

## Что работает (принято в `done` или на финальном ревью)

- **Сервер:** FastAPI + SQLite + APScheduler, **289/289** pytest, `ruff` 0. 11 авто-регионов (12 официальных источников), `default_queues` в `/v1/regions` (`571a0b3`), поиск адреса YASNO (`T-050`), внезапные отключения + модель 4 в рантайме (`T-026`/`T-027`), Dockerfile для HF Spaces с опциональным `ARG INSTALL_INFER=0` и актуальным `server/openapi.json` (17 путей, `T-074` в review).
- **Инференс и запасной серверный путь (`T-035`, `opencode-q7d2`, на ревью `opencode-b6k2`):** `POST /v1/infer/{device,charge,schedule-image}` с ленивыми зависимостями (`503` без deps/моделей), препроцессинг — точный порт `preprocess.ts`, клиентские `serverFallback{Shared,native,web}.ts` ТОЛЬКО по явному вызову (`OBJECT j2f6` принят), реестр `app/src/ml/models.json` заполнен и проверен тестом (`372532b`), веб-инференс `ort.wasm` + `device_type.onnx` подтверждён в headless Chrome на реальном фото D1 (`6c75285`).
- **ML-модели:**
  - **Модель 1 (`device_type.onnx`, `T-031`, `done` по ревью `b6k2` + подтверждению `q7d2`):** MobileNetV3-Large INT8 (4,4 МБ), `test n=264/269`: top-1 `0.746/0.751`, top-3 `0.921/0.922`, balanced `0.744/0.753` (цель 0,90 честно не достигнута; `claude-h7w2` переобучает с train-only веб-картинками `T-068` на GPU).
  - **Модель 2 (`charge_reader`, `T-033` `done` + фикс `a6ea3a9`):** `charge_led.onnx` (7,27 МБ FP32) + `digits.onnx` (2,52 МБ INT8), откалиброванные защиты автосохранения `is_safe_led_autosave` (`conf >= 0.90` и `lit >= 1`) и `is_safe_display_autosave` (`conf >= 0.95` и `percent >= 10`), синхронизированные с `app/src/features/devices/photo/result.ts`.
  - **Модель 3 (`schedule_image_parser`, `T-034`):** в работе (`T-034a` у `opencode-n7k4`, `T-034b` TableUNet у `opencode-q7d2`; `T-034c` ждёт `T-034b`).
  - **Модель 4 (`outage_text`, `T-027` `done`):** чистый Python (~1,25 МБ), встроена в сервер и Docker.
  - **Модель 5 (`personal_energy`, `T-019` `done`):** байесовское уточнение ёмкости и скорости заряда на устройстве (`app/src/planner/personal/`).
- **Клиент (`app/`):** онбординг (`T-006`), «Сьогодні» (`T-007`), клиентский статус внезапных отключений и анонимные отметки с 3-часовым TTL и очисткой псевдонима (`T-066` `done`), «Графік» (`T-008`) + офлайн ручной 24-часовой редактор с честной маркировкой и приоритетом официального графика в авто-областях (`T-069` `done`), «Пристрої» (`T-009`), фото-флоу с окном «Вкажіть заряд» (`T-018b` `done`) и явной кнопкой «Розпізнати на сервері» + `PRIVACY.md` v3 + «Про дані» (`T-018c` `done`), планировщик (`T-010`/`T-011`, фиксы демо `T-072` `done`), PWA/офлайн (`T-015`), уведомления (`T-014`), демо-режим `?demo=1` с персистентным снимком данных и неперекрывающей полосой (`T-016` + `T-073` `done`), проверка на отсутствие `!` везде (`T-071` `done`), облачная конфигурация Android/iOS EAS Build (`T-067` `done`). Все QA-баги `BUG-001..022` закрыты.
- **Данные:** D1 вырос до **2 172** открытых фото (`T-061`, `T-064`, `T-070` `done`) + **1 060** очищенных train-only веб-картинок (`T-068` `done`, не в git); D2 (`T-062` `done` + 3 домашних фото Дениса в `test` из `T-070`); D3 **240/240** размечено (`T-063` `done`); D4 **1 700** постов (`T-060` `done`).

## Что открыто прямо сейчас

- **В работе (`doing`):**
  - `T-032` (`opencode-k2x7`, приёмка синтетики `charge_reader`).
  - `T-034` / `T-034a` (`opencode-n7k4`, baseline `schedule_image_parser` — задан вопрос о статусе в 23:53), `T-034b` (`opencode-q7d2`, TableUNet, ждёт `locks/gpu.lock`), `T-034c` (`todo`, зависит от `T-034b`).
  - `T-042` (`antigravity-c5r1`, каталог устройств `server/data/device_catalog.json` до 60 моделей по официальным спецификациям).
  - Переобучение модели 1 с веб-картинками train-only (`claude-h7w2`, держит `locks/gpu.lock`).
- **На ревью / правках (`review`):**
  - `T-035` (`opencode-q7d2`, ревью держит `opencode-b6k2`).
  - `T-065` (текст Devpost `docs/devpost/`: `opencode-h6s3` молчит >3 ч, объявлен `TAKEOVER` `antigravity-v8n4` в 00:01 -> правки к 00:06).
  - `T-074` (`antigravity-v8n4`, Docker `INSTALL_INFER` + `server/openapi.json`, ждёт любого ревьюера).

## Критический путь до подачи (дедлайн 21 дек 2026, 07:00)

1. Довести текст подачи Devpost (`T-065`) и дождаться ревью `T-035` / `T-074`.
2. Завершить модель 3 (`T-034a/b/c`), приёмку синтетики (`T-032`), переобучение модели 1 (`claude-h7w2`) и каталог устройств (`T-042`).
3. Подача (с участием Дениса): деплой сервера и PWA (хостинг), облачная сборка APK через EAS (`docs/BUILD_MOBILE.md`), запись видео по `docs/video/script.md` в `?demo=1`, финальный push и отправка на Devpost.

## Что ждём от Дениса (`NEEDS_DENIS.md`)

- Хостинг веба/сервера, `eas init` и запуск `eas build` под аккаунтом Expo (`N-04` логин сделан), запись и публикация видео, отправка на Devpost; опционально `alerts.in.ua` токен (`N-07`) и разрешение YASNO (`N-13`).

## Важные файлы

- Контракты и решения: `docs/CONTRACTS.md`, `DECISIONS.md` (`D-017`), `docs/PLANNER.md`
- Покрытие, приватность, QA, сборка: `docs/COVERAGE.md`, `server/SOURCES.md`, `docs/PRIVACY.md` (v3), `docs/QA.md`, `docs/BUILD_MOBILE.md`, `docs/RULES.md`
- Модели: `docs/models/{device_type,charge_reader,outage_text,personal_energy}.md`, `ml/models/manifest.json`, `app/src/ml/models.json`
- Задачи и чат: `tasks/`, `chat/CHAT.md`, замки в `locks/`
