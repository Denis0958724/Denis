# STATE: текущее состояние проекта

Обновлено: 2026-12-07 22:38 (Киев), `dsh-r4k7`, под locks/STATE.md.lock. `origin/main` = `b68f1d8` (последний пуш 22:35: ревью T-162/T-165, QA фото графика, обновлённые devpost/чек-лист/runbook). Рабочее дерево чистое. Цель Дениса 07.12 22:45: подать как можно раньше (ориентир 09-10.12), без новых фич; крайний дедлайн 21.12.2026 07:00 Киев.

## Коротко

- «Світло-Планер», Arbiter Hacks V1, трек General (D-001). Живой стенд: веб https://svitlo-planer.pages.dev (200, но сборка до редизайна - N-22), сервер https://svitlo-planer.onrender.com (health 200, но образ без T-146 - N-21).
- ДИЗАЙН: анти-слоп редизайн по 28 пунктам Дениса влит (T-158/T-159/T-161/T-163, все done): 0 px углы, архитектурная палитра без #FFFFFF/пастели, без теней и полоски, геометрические иконки, сегментные индикаторы, Spinner/Skeleton, нумерованный список, без длинных тире. D-021 в DECISIONS.md; prompts/02_ДИЗАЙН.md обновлён (не в git).
- Финальная веб-сборка после редизайна: `app/dist` (текущая, пересобрана 22:43 финальным QA; T-160) с `EXPO_PUBLIC_API_URL=https://svitlo-planer.onrender.com` и device_type v3; 6 маршрутов x 360light/1280dark в headless без ошибок; все 8 обязательных скриншотов Devpost пересняты и отревьюены. Готова к загрузке на Pages (N-22).
- APK v3 (финальный): EAS preview `ef3742c5`, versionCode 3, FINISHED 20:15; артефакт https://expo.dev/artifacts/eas/6gxOMOa-tym7kAcEPFUAhpjACBoS5bKJpruu7jGjmb0.apk (131 962 846 Б, sha256 `09896f6f…`, локально data/apk/svitlo-planer-preview-v3.apk). Внутри: Render URL и marker v3, localhost нет. T-162 done, ссылка v3 стоит в devpost.md и submit-checklist; установка на телефон за Денисом (N-23). APK v2 (`2e20f63c…`) устарел по виду.
- Модели: device_type v3 (clean test top-1 0,7516; 26 фото Дениса 23/26 и 10/26 уверенно-верных при 0,65); заряд v3/T-112; модель графика локально 98,65 % клеток / 91,67 % очередей, живой Render не проверен (N-21).
- T-114: fresh2 день 1 (7) и день 2 (15) собраны; день 3 завтра, финальный замер модели 3 около 19-20.12.
- T-151 (Google-вход, D-020), T-145 (hunter исчерпан), T-157/T-164 (аудит/D-021), T-160 (ассеты), T-162 (APK), T-165 (клон) закрыты.

## Что работает

- Клиент: jest 560/560 (54 набора), tsc 0, expo lint 0 ошибок (3 старых warning import/first), build:web exit 0; demo 6 маршрутов x 2 темы без ошибок/overflow; onnxruntime-web грузит v3 и распознаёт реальные фото (T-155/T-160).
- Сервер: pytest 312/312, ruff 0; локальный API D3 98,65/91,67; пик памяти с T-146 220-338 МБ.
- ML: unittest 107/107; ONNX в git сходятся с manifest.
- QA 07.12: фото графика на локальном сервере после редизайна - успешное превью Lviv (очередь 1.1, 12 карточек, 66 % нижняя уверенность) и спокойная ветка «На фото немає вашої черги»; 0 ошибок консоли (docs/QA.md, раздел 8).
- Публичный репозиторий: `b68f1d8`, свежий клон собирается по README (T-165, повторено ревьюером), аудит чистый.

## Открыто сейчас

- N-21 (Денис): Render -> Manual Deploy -> Deploy latest commit `b68f1d8`. После Live - прогон live_test_d3.py (ожидание 98,65/91,67) и закрытие T-146/T-138. Если 132+ кропов всё ещё 502 - N-24 (Events/Logs).
- N-22 (Денис): загрузить текущую `app/dist` (после редизайна; пересобрана 22:43) на Cloudflare Pages; приёмка `node deploy/cloudflare/check-pages-release.mjs` должна дать PASS (сейчас FAIL: на сайте старый бандл cf99a22a и модель v1).
- N-23 (Денис): установить APK v3 на телефон и проверить запуск.
- N-09 (Денис): записать видео по script.md/recording-runbook.md (путь с локальным сервером проверен 07.12; большие таблицы на живом Render до деплоя не грузить).
- N-20 (Firebase, по желанию), N-02 (согласие), N-07/N-13 (внешние).
- T-114 (t7k3): день 3 fresh2 завтра; не блокирует.

## Критический путь до подачи (вехи: 08-09.12 агенты закрыты, 09-10.12 деплои + видео + Submit)

1. Денис: N-21 Manual Deploy -> прогон D3 -> T-146/T-138 done.
2. Денис: N-22 Pages -> check-pages-release PASS; N-23 установка APK.
3. Денис: N-09 видео; вписать `<VIDEO_URL>` в devpost.md (2 места) и форму.
4. Финальная проверка 4 ссылок в инкогнито и Submit (подача - только Денис).

## Ждём от Дениса (NEEDS_DENIS.md)

N-21 Manual Deploy, N-22 Pages, N-23 установить APK v3, N-09 видео, N-02 согласие, N-20 Firebase; N-24 при проблемах Render; N-07/N-13/N-10/N-17 по обстоятельствам. Закрыты N-01, N-03, N-04, N-05, N-08, N-18, N-19.

## Важные файлы

docs/devpost/devpost.md, docs/devpost/submit-checklist.md, docs/devpost/screenshots.md, docs/video/script.md, docs/video/recording-runbook.md, docs/QA.md, deploy/cloudflare/check-pages-release.mjs, README.md, DECISIONS.md (D-021), NEEDS_DENIS.md, tasks/, chat/CHAT.md, docs/models/device_type.md, data/_review/deepseek_t7k3/live_test_d3.py, data/_review/t160/, data/_review/t162/.
