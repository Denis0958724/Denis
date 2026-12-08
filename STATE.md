# STATE: текущее состояние проекта

Обновлено: 2026-12-08 04:35 (Киев), `dsh-k2m9`, под locks/STATE.md.lock. `origin/main` = `fa0ebca` (последний пуш 00:30: fresh2 eval-тулинг, STATE/N-22 -> app/dist 22:43, devpost с актуальными числами тестов). Рабочее дерево чистое. Цель Дениса 07.12 22:45: подать как можно раньше (ориентир 09-10.12), без новых фич; крайний дедлайн 21.12.2026 07:00 Киев. Ночью 08.12 активности не было: живые Pages (cf99a22a) и Render (образ без T-146) не обновлены.

## Коротко

- «Світло-Планер», Arbiter Hacks V1, трек General (D-001). Живой стенд: веб https://svitlo-planer.pages.dev (200, но сборка до редизайна - N-22), сервер https://svitlo-planer.onrender.com (health 200, но образ без T-146 - N-21).
- ДИЗАЙН: анти-слоп редизайн по 28 пунктам Дениса влит (T-158/T-159/T-161/T-163, все done): 0 px углы, архитектурная палитра без #FFFFFF/пастели, без теней и полоски, геометрические иконки, сегментные индикаторы, Spinner/Skeleton, нумерованный список, без длинных тире. D-021 в DECISIONS.md; prompts/02_ДИЗАЙН.md обновлён (не в git).
- Финальная веб-сборка после редизайна: `app/dist` (текущая, пересобрана 22:43 финальным QA; T-160) с `EXPO_PUBLIC_API_URL=https://svitlo-planer.onrender.com` и device_type v3; 6 маршрутов x 360light/1280dark в headless без ошибок; все 8 обязательных скриншотов Devpost пересняты и отревьюены. Готова к загрузке на Pages (N-22).
- APK v3 (финальный): EAS preview `ef3742c5`, versionCode 3, FINISHED 20:15; артефакт https://expo.dev/artifacts/eas/6gxOMOa-tym7kAcEPFUAhpjACBoS5bKJpruu7jGjmb0.apk (131 962 846 Б, sha256 `09896f6f…`, локально data/apk/svitlo-planer-preview-v3.apk). Внутри: Render URL и marker v3, localhost нет. T-162 done, ссылка v3 стоит в devpost.md и submit-checklist; установка на телефон за Денисом (N-23). APK v2 (`2e20f63c…`) устарел по виду.
- Модели: device_type v3 (clean test top-1 0,7516; 26 фото Дениса 23/26 и 10/26 уверенно-верных при 0,65); заряд v3/T-112; модель графика локально 98,65 % клеток / 91,67 % очередей, живой Render не проверен (N-21).
- T-114: fresh2 собран и размечен на 20 картинок (Львов 9, Сумы 5, Чернигов 4, Волынь 2; 06-08.12); тулинг финального замера готов (`eval_schedule_fresh.py --set fresh2`, проверен на старом fresh - числа T-111 воспроизвелись). План: днём 08.12 добрать день 3, вечером 08.12 (~21:00-23:00) ОДИН финальный прогон baseline-seg, числа в карточку/devpost, после этого не меняем (согласовано в чате 00:23).
- T-151 (Google-вход, D-020), T-145 (hunter исчерпан), T-157/T-164 (аудит/D-021), T-160 (ассеты), T-162 (APK), T-165 (клон) закрыты.

## Что работает

- Клиент: jest 560/560 (54 набора), tsc 0, expo lint 0 ошибок (3 старых warning import/first), build:web exit 0; demo 6 маршрутов x 2 темы без ошибок/overflow; onnxruntime-web грузит v3 и распознаёт реальные фото (T-155/T-160).
- Сервер: pytest 312/312, ruff 0; локальный API D3 98,65/91,67; пик памяти с T-146 220-338 МБ.
- ML: unittest 107/107; ONNX в git сходятся с manifest.
- QA 07.12: фото графика на локальном сервере после редизайна - успешное превью Lviv (очередь 1.1, 12 карточек, 66 % нижняя уверенность) и спокойная ветка «На фото немає вашої черги»; 0 ошибок консоли (docs/QA.md, раздел 8).
- Видео-день проверен целиком на dev-сервере (`npm run web -- --port 8090`): команда из runbook, демо-шаги 1-4 и фото-распознавание (серия 3 кадров, «Схоже на»/«Розпізнано») работают, 0 ошибок консоли. Devpost: числа тестов обновлены (560 client/54 suites/249 planner, было 552/53), APK-ссылка v3, остался только `<VIDEO_URL>`.
- Публичный репозиторий: `fa0ebca`, свежий клон собирается по README (T-165), аудит чистый.

## Открыто сейчас

- N-21 (Денис): Render -> Manual Deploy -> Deploy latest commit `fa0ebca`. После Live - прогон live_test_d3.py (ожидание 98,65/91,67) и закрытие T-146/T-138. Если 132+ кропов всё ещё 502 - N-24 (Events/Logs).
- N-22 (Денис): загрузить текущую `app/dist` (после редизайна; пересобрана 22:43) на Cloudflare Pages; приёмка `node deploy/cloudflare/check-pages-release.mjs` должна дать PASS (сейчас FAIL: на сайте старый бандл cf99a22a и модель v1).
- N-23 (Денис): установить APK v3 на телефон и проверить запуск.
- N-09 (Денис): записать видео по script.md/recording-runbook.md (путь с локальным сервером проверен 07.12; большие таблицы на живом Render до деплоя не грузить).
- N-20 (Firebase, по желанию), N-02 (согласие), N-07/N-13 (внешние).
- T-114 (t7k3): день 3 добрать 08.12, вечером 08.12 финальный ОДИН прогон fresh2, после - числа в карточку/devpost; не блокирует.

## Критический путь до подачи (вехи: 08-09.12 агенты закрыты, 09-10.12 деплои + видео + Submit)

1. Денис: N-21 Manual Deploy -> прогон D3 -> T-146/T-138 done.
2. Денис: N-22 Pages -> check-pages-release PASS; N-23 установка APK.
3. Денис: N-09 видео; вписать `<VIDEO_URL>` в devpost.md (2 места) и форму.
4. Финальная проверка 4 ссылок в инкогнито и Submit (подача - только Денис).

## Ждём от Дениса (NEEDS_DENIS.md)

N-21 Manual Deploy, N-22 Pages, N-23 установить APK v3, N-09 видео, N-02 согласие, N-20 Firebase; N-24 при проблемах Render; N-07/N-13/N-10/N-17 по обстоятельствам. Закрыты N-01, N-03, N-04, N-05, N-08, N-18, N-19.

## Важные файлы

docs/devpost/devpost.md, docs/devpost/submit-checklist.md, docs/devpost/screenshots.md, docs/video/script.md, docs/video/recording-runbook.md, docs/QA.md, deploy/cloudflare/check-pages-release.mjs, README.md, DECISIONS.md (D-021), NEEDS_DENIS.md, tasks/, chat/CHAT.md, docs/models/device_type.md, data/_review/deepseek_t7k3/live_test_d3.py, data/_review/t160/, data/_review/t162/.
