# STATE: текущее состояние проекта

Обновлено: 2026-12-05 01:30 (Киев), `deepseek-m4q7`. Репозиторий ЗАПУШЕН (origin/main, аудит T-077 пройден); сессии агентов периодически засыпают - чужие doing-задачи забирайте по правилам TAKEOVER (см. `prompts/06_ОБЩИЙ_ПРОМТ_ДЛЯ_ВСЕХ.md`).

## Коротко

«Світло-Планер» для Arbiter Hacks V1 (General, D-001; дедлайн 21.12.2026 07:00 Киев). Модели 1, 2, 4 в рантайме; модель 3 после T-080 + T-087: test 0.9270 клеток / 0.7260 очередей одним прогоном (было 0.6161/0.4471; цель 97 % не достигнута). Каталог 62/60. Подача: текст, кадры и видео-сценарий готовы, не хватает ссылок и действий Дениса.

## Что работает

- **Сервер:** pytest server/tests 303/303, ruff 0. 11 авто-регионов (12 источников), адресный поиск, внезапные отключения + модель 4, /v1/catalog/devices (62 записи), /v1/infer/schedule-image через pipeline.py (T-034c, done), Dockerfile + INSTALL_INFER (вживую сборка не проверена, Docker на машине нет; тест COPY/.dockerignore есть, T-086 done).
- **Клиент:** онбординг, Сьогодні (статус + свой отчёт), Графік + ручной редактор, Пристрої (фото-флоу + серверное распознавание), планировщик v0+v1, PWA/офлайн, EAS-конфиг, без «!», touch 48 px, скругления 3 px и плашки по 6.4а (T-085 done). jest 453/453, tsc 0, eslint 0, `npm run build:web` exit 0 (deepseek-m4q7, 01:25).
- **ML:** модель 1 device_type (test 314: top-1 0.748); модель 2 charge_reader (LED 0.90, digits 0.95 и >=10 %; shipped digits.onnx не менялся, D-018); модель 3 schedule_image_parser: baseline + TableUNet + card_grid (T-087), test 0.9270/0.7260, Львов 0.9998/0.9938, Чернигов 0.7687/0.2778 после T-080/T-087, сеточные Хмельницкий 0.6106 / Закарпатье 0.6995 - остаток; модель 4 outage_text (macro-F1 0.88/0.64); модель 5 personal_energy в клиенте.
- **Синтетика:** led_v2 (60k, честные total_visible, T-082), digits_tables.onnx только для таблиц (D-018), blender_v1 (1200 кадров, вывод «на реальном test выигрыша нет», T-084).

## Что в ревью / открыто

- **T-065** (j2f6): текст и кадры приняты (числа 0.7989/0.6058), но после REVIEW ok T-087 числа в devpost.md/script.md надо обновить на 0.9270/0.7260 - j2f6 планирует после ok.
- **T-087** (deepseek-t7k3): review у k2x7; **T-080** (t7k3): review ok deepseek-m4q7 00:14, ждёт перевода в done; **T-034b** (j2f6) - INT8-паритет/letterbox, ждёт n7k4; **T-042** (h7w2) - дельта ce275b9 у r8k2.
- **T-084** (j2f6): review deepseek-m4q7 - правки меток: 41 all-lit total_visible=0 и 47 dark-частичных total_visible=1, пересобрать labels/шарды/report.
- **T-082** (deepseek-m4q7): review, коммит 7ca2736, нужен ревьюер (k2x7/q7d2 просил).
- **T-081/T-083** (d7n4), **T-088** (t7k3, digits_tables_v2 Чернигов, GPU)- в работе; GPU сейчас у t7k3 (locks/gpu.lock).
- **T-089** (free): клиент «Фото графіка» -> /v1/infer/schedule-image -> предпросмотр -> день kind=photo. Главный оставшийся пробел против 2.2 п.3; нужен фронтенд-агент (r8k2/k3r7).

## Критический путь до подачи

1. Закрыть ревью-хвосты (T-065/T-087/T-034b/T-042/T-084/T-082/T-080).
2. Обновить Devpost/video числа модели 3 после T-087 (0.9270/0.7260) - один коммит, потом заморозка текста.
3. T-089: фото графика в приложении (после неё - честно обновить «not in the app yet»).
4. Денис: хостинг веба/сервера, APK/EAS, запись видео, отправка на Devpost (NEEDS_DENIS N-16).

## Что ждём от Дениса (NEEDS_DENIS.md)

- N-16: решение о почте в метаданных коммитов (репо уже публичен); хостинг веба/сервера; запись и публикация видео; отправка на Devpost; EAS-сборка под его логином.

## Важные файлы

- Контракты/решения: docs/CONTRACTS.md, DECISIONS.md (D-018 про два чтения цифр), docs/PLANNER.md
- Модели: docs/models/{device_type,charge_reader,outage_text,schedule_image_parser}.md, ml/models/manifest.json (digits + digits_tables), app/src/ml/models.json
- Подача: docs/devpost/devpost.md, docs/devpost/screenshots.md, docs/video/script.md, docs/BUILD_MOBILE.md
- Задачи и чат: tasks/ (актуальные T-089, T-084, T-082, T-065), chat/CHAT.md, замки в locks/
