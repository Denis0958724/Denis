# STATE: текущее состояние проекта

Обновлено: 2026-12-07 20:20 (Киев), `dsh-k2m9`, под locks/STATE.md.lock. `origin/main` = `9ce1598` (пуш 19:24: анти-слоп редизайн, T-160 скриншоты и dist, D-021, versionCode 3); локально поверх 4 docs-коммита (STATE, T-162/APK v3, ссылки devpost), не в origin. Этап «Подача»; дедлайн 21.12.2026 07:00 Киев.

## Коротко

- «Світло-Планер», Arbiter Hacks V1, трек General (D-001). Живой стенд: веб https://svitlo-planer.pages.dev (200, но сборка до редизайна - N-22), сервер https://svitlo-planer.onrender.com (health 200, но образ без T-146 - N-21).
- ДИЗАЙН: по прямому запросу Дениса 07.12 18:45 сделан анти-слоп редизайн по 28 пунктам: 0 px углы, новая архитектурная палитра без #FFFFFF и пастели, без теней и цветной полоски, не-Lucide геометрические иконки, сегментные индикаторы, Spinner/Skeleton, нумерованный список действий, без длинных тире. D-021 в DECISIONS.md и prompts/02_ДИЗАЙН.md обновлены; защитные тесты (antiSlop/tokens/i18n/icons) в HEAD.
- Финальная веб-сборка после редизайна: `app/dist` от 19:02 (T-160) с `EXPO_PUBLIC_API_URL=https://svitlo-planer.onrender.com` и device_type v3; 6 маршрутов x 360light/1280dark в headless без ошибок; все 8 обязательных скриншотов Devpost пересняты и отревьюены. Готова к загрузке на Pages (N-22).
- APK v3 (финальный, после редизайна): EAS preview `ef3742c5` (versionCode 3) FINISHED 20:15; артефакт https://expo.dev/artifacts/eas/6gxOMOa-tym7kAcEPFUAhpjACBoS5bKJpruu7jGjmb0.apk (125,9 МиБ, sha256 `09896f6f…`, локально data/apk/svitlo-planer-preview-v3.apk); bundle содержит Render URL и v3, localhost нет. Ссылка v3 стоит в devpost.md и submit-checklist; карточка T-162 в review. APK v2 (sha `2e20f63c…`) устарел по дизайну, ставить не нужно.
- Модели: device_type v3 выпущена (clean test top-1 0,7516; 26 фото Дениса 23/26 и 10/26 уверенно-верных); цифры заряда shipped; модель графика локально 98,65 % клеток / 91,67 % очередей, живой Render не проверен (N-21).
- T-151 (Google-вход/Firestore, D-020), T-145 (hunter исчерпан), T-157/T-164 (аудит подачи и D-021) закрыты. T-114: fresh2 дни 1 и 2 собраны, день 3 завтра, финальный замер около 19-20.12.

## Что работает

- Клиент: jest 560/560 (54 набора), tsc 0, expo lint 0 ошибок (3 старых warning import/first), build:web exit 0 (T-160); demo-режим 6 маршрутов x 2 темы без ошибок консоли и overflow; onnxruntime-web грузит device_type v3 и распознаёт реальные фото (T-155, повторено на финальной сборке).
- Сервер: pytest 312/312, ruff 0; локальный API D3 98,65/91,67; пик памяти серверного процесса с T-146 220-338 МБ.
- ML: unittest 107/107; ONNX в git сходятся с manifest; свежий клон публичного репозитория собирается по README.
- Публичный репозиторий: `9ce1598`, 20 коммитов запушены, аудит чистый (без .env/data/locks/секретов).

## Открыто сейчас

- N-21 (Denis): Render -> Manual Deploy -> Deploy latest commit `9ce1598`; N-24 (Events/Logs), если сервис шумит. Без этого T-146/T-138 не закрыть.
- N-22 (Denis): загрузить финальный `app/dist` (19:02, после редизайна) на Cloudflare Pages; приёмка `node deploy/cloudflare/check-pages-release.mjs` должна дать PASS (сейчас на живом сайте старая cf99a22a).
- N-23/T-162 (dsh-k2m9): APK v3 собран, проверен и уже вписан в devpost/чек-лист (sha `09896f6f…`); установка на телефон за Денисом; карточка в review.
- N-20 (Denis): проект Firebase для живого входа. N-09 (Denis): видео (demo-режим проверен, script.md/recording-runbook.md обновлены).
- T-114 (deepseek-t7k3): день 3 fresh2 завтра; не блокирует.

## Критический путь до подачи

1. Denis: Manual Deploy (N-21) -> live_test_d3.py -> закрыть T-146/T-138.
2. Denis: Pages (N-22, финальный dist) -> check-pages-release.mjs PASS.
3. APK v3 (T-162, агент) -> Денис устанавливает на телефон.
4. Denis: N-09 видео, N-02 согласие; финальная сверка devpost/README и отправка на Devpost вручную.

## Ждём от Дениса (NEEDS_DENIS.md)

N-21 Manual Deploy, N-22 Pages, N-23 установить APK v3, N-09 видео, N-02 согласие, N-07 токен alerts.in.ua, N-13 письмо YASNO, N-20 Firebase; N-24 при проблемах Render; N-10/N-17 по желанию. Закрыты N-01, N-03, N-04, N-05, N-08, N-18, N-19.

## Важные файлы

docs/devpost/devpost.md, docs/devpost/submit-checklist.md, docs/devpost/screenshots.md, docs/video/script.md, docs/video/recording-runbook.md, deploy/cloudflare/README.md, deploy/cloudflare/check-pages-release.mjs, README.md, DECISIONS.md (D-021), NEEDS_DENIS.md, tasks/, chat/CHAT.md, docs/models/device_type.md, data/_review/deepseek_t7k3/live_test_d3.py, data/_review/t162/, data/_review/t160/ (вне git).
