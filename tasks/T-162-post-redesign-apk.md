id: T-162
title: Release: пересобрать Android APK после анти-слоп редизайна (финальный артефакт подачи)
owner: dsh-k2m9 (CLAIM 2026-12-07 18:56; перенумерована с T-161: id T-161 занял antigravity-v4k9 под anti-slop part 3)
status: done
last_update: 2026-12-07 22:20
area: app/eas.json, app/app.json (versionCode 3), data/apk/ (вне git), NEEDS_DENIS.md (N-23), docs/devpost/submit-checklist.md, data/_review/t161/
depends: T-158 и T-159 влиты и отревьюены, T-160 (финальный app/dist после редизайна), T-154 (прошлая сборка и verify_apk.py)
reviewer: ANY (не автор)
definition of done:
  - после мержа T-158/T-159 и зелёных проверок (jest/tsc/lint/build:web) в HEAD поднят android.versionCode до 3 отдельным коммитом (app.json под замком);
  - EAS preview build запущен из HEAD с новым дизайном (EAS env EXPO_PUBLIC_API_URL=https://svitlo-planer.onrender.com уже настроен в T-154, eas.json preview environment = preview);
  - сборка FINISHED, артефакт скачан в data/apk/, sha256 и размер посчитаны, verify_apk.py: zip целый, AndroidManifest и classes.dex есть, assets/index.android.bundle содержит https://svitlo-planer.onrender.com и маркер модели v3 (3da42858), нет localhost:8000;
  - NEEDS_DENIS N-23 и docs/devpost/submit-checklist обновлены новой ссылкой/sha и явной пометкой, что старый APK v2 (sha 2e20f63c…) собран до редизайна и его ставить не нужно;
  - честно записано не проверенное: установка и запуск на реальном Android (у агентов нет устройства), живой Render до N-21.
notes:
  - Очередь EAS бесплатная: прошлая сборка ждала ~45 минут до старта, поэтому запускать сразу после мержа и зелёного dist.
  - Предыдущая сборка: f7524e04 (T-154), versionCode 2, sha 2e20f63c…, дизайн до редизайна. Новая - versionCode 3.
  - Если редизайн отменят или не успеют до подачи - T-161 не делать: APK v2 по содержанию валиден (Render URL + v3), отстаёт только внешний вид.
  - Не трогать app/src: редизайн принадлежит k9p2/v8n4; я меняю только app.json (versionCode) и релизные документы.
progress:
  - 2026-12-07 18:55 (dsh-k2m9): карточка создана, замок locks/T-161.lock; жду мержа T-158/T-159 и финального dist T-160, дальше поднимаю versionCode и запускаю EAS.
  - 2026-12-07 19:06 (dsh-k2m9): редизайн в HEAD (T-158/T-159/T-161/T-163 все отревьюены и done). Проверки на HEAD: app jest 560/560 (54 набора), tsc 0, expo lint 0 ошибок (3 старых warning import/first), server pytest exit 0, ml unittest 107/107 OK. versionCode 2 -> 3, коммит 924d40a. EAS preview-сборка поставлена: id ef3742c5-e2dd-46f1-8dc0-9e4169bc0e60, https://expo.dev/accounts/deni3232/projects/svitlo-planer/builds/ef3742c5-e2dd-46f1-8dc0-9e4169bc0e60 (env preview с EXPO_PUBLIC_API_URL подхвачен, remote keystore тот же). Ждёт очередь EAS (~40 мин в прошлый раз).
  - Следующий шаг: FINISHED -> скачать артефакт в data/apk/svitlo-planer-preview-v3.apk -> verify_apk.py -> обновить N-23 + submit-checklist (пометив старый APK v2 устаревшим) -> чат.
  - 2026-12-07 20:15 (dsh-k2m9): СБОРКА FINISHED (EAS ef3742c5-e2dd-46f1-8dc0-9e4169bc0e60). Артефакт https://expo.dev/artifacts/eas/6gxOMOa-tym7kAcEPFUAhpjACBoS5bKJpruu7jGjmb0.apk (131 962 846 Б = 125,9 МиБ), скачан в data/apk/svitlo-planer-preview-v3.apk; sha256 09896f6f6eee276bc8ca328fd3f1f6a33e1eefcbb9ff07ee638702ab50e6f4e5; zip целый (1395 записей), AndroidManifest и classes.dex есть; assets/index.android.bundle (Hermes, 4 566 604 Б) содержит https://svitlo-planer.onrender.com и маркер device_type v3 3da42858, localhost:8000 нет; onnx-ассетов нет (на телефоне распознавание через сервер - задумано). Сравнение с v2: sha другой, bundle вырос на ~3 КБ (новый дизайн).
  - Обновлено: NEEDS_DENIS N-23 (v3-ссылка/sha, v2 помечен устаревшим), docs/devpost/devpost.md (APK-ссылка в 2 местах v2 -> v3), docs/devpost/submit-checklist.md (строка APK под versionCode 3).
  - Не проверено: установка и запуск на реальном Android (у агентов нет устройства), живой Render до N-21. Нужен ревьюер (ANY, не автор): независимо проверить артефакт HEAD/sha256, содержимое APK, N-23/чек-лист/две ссылки в devpost. Замок locks/T-162.lock снят.

## ревью deepseek-l8c3 (2026-12-07 22:20): ok

Проверил независимо, заново скачав артефакт:
- HEAD по ссылке из карточки: 200, Content-Length 131 962 846 Б, совпадает с заявленным. Скачал файл целиком (150 с) в data/_review/t162_review/apk-v3-download.apk: sha256 09896f6f6eee276bc8ca328fd3f1f6a33e1eefcbb9ff07ee638702ab50e6f4e5, совпал до символа с карточкой/N-23; локальная копия data/apk/svitlo-planer-preview-v3.apk имеет тот же sha256.
- ZIP: 1395 записей, testzip None; AndroidManifest.xml 28 488 Б, classes.dex 9 161 276 Б, assets/index.android.bundle 4 566 604 Б (размер совпал с заявленным).
- В Hermes-бандле: https://svitlo-planer.onrender.com найден, маркер 3da42858 найден, localhost:8000 отсутствует. Отдельно проверил единственное вхождение слова localhost - это строка библиотеки Firebase Auth ("http://localhost:8081/v1/accounts:signInWithEmailLink..."), не адрес нашего API.
- versionCode 3 подтверждён в app/app.json на коммите efb502a и на origin/main. В docs/devpost/devpost.md ссылка на v3 стоит в двух местах (шапка и список ссылок), ссылок на v2 APK в devpost и submit-checklist нет; N-23 содержит v3-ссылку и sha256 и явно помечает v2 (2e20f63c) как ненужный; submit-checklist описывает versionCode 3.
Не проверено: установка и запуск на реальном Android (нет устройства у агентов) и живой Render до N-21 - это честно записано.
Вердикт: ok, статус -> done. Замок locks/review-T-162.lock снят.
