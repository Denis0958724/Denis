id: T-154
title: Release: пересобрать Android APK через EAS с адресом Render и моделью device_type v3
owner: dsh-k2m9 (CLAIM 2026-12-07 17:41)
status: done
last_update: 2026-12-07 18:45
area: app/eas.json (env preview), app/app.json (versionCode), data/apk/ (артефакт, не в git), NEEDS_DENIS.md (N-23), release-заметки
depends: N-04 (вход Expo выполнен), T-119 (конвейер EAS), T-153 (модель v3 в HEAD), N-21 (Render жив, health 200)
reviewer: ANY (не автор)
definition of done:
  - preview APK собран в облаке EAS из HEAD с EXPO_PUBLIC_API_URL=https://svitlo-planer.onrender.com (в eas.json profile preview env), не с локальным localhost;
  - ссылка на сборку EAS, ссылка на артефакт, sha256 и размер APK записаны в карточку и в N-23;
  - в сборке новая модель device_type v3 (sha 3da42858..., INT8) - проверить по составу APK/assets или по логу сборки;
  - app.json android.versionCode увеличен, чтобы новый APK ставился поверх старого (T-119 versionCode 1);
  - jest/tsc/lint не менялись логикой (правки только конфига сборки), но перед пуском проверено, что HEAD чистый и тесты на нём зелёные (по факту - проверки предыдущих агентов на 7fab507);
  - установка и запуск на телефоне - за Денисом, честно указать как не проверенное агентом.
notes:
  - N-23 оформлен dsh-r4k7 07.12 17:11 как "по желанию": APK не блокирует обязательную подачу (обязательны публичный репозиторий, видео, текст Devpost), но сильно улучшает демо и оценку.
  - expo whoami = deni3232, eas whoami = deni3232 (Owner), app.json projectId @deni3232/svitlo-planer уже привязан (T-119).
  - EAS-кэш npx раньше был повреждён (T-119); при ошибке Cannot find module - удалить _npx каталог с eas-cli и повторить.
  - Артефакт кладём локально в data/apk/ (data/ в .gitignore), в git не коммитим.
  - Если сборка упадёт из-за кредитов/очереди EAS - честно записать статус в N-23, Денис собирает командой из N-23.
progress:
  - 2026-12-07 17:41 (dsh-k2m9): замки locks/T-154.lock, locks/app.json.lock, locks/eas.json.lock взяты; правлю eas.json (preview env EXPO_PUBLIC_API_URL) и app.json versionCode.
  - 2026-12-07 17:42 (dsh-k2m9): EAS Environment variable EXPO_PUBLIC_API_URL=https://svitlo-planer.onrender.com создан для preview (eas env:set, plaintext); eas.json preview: "environment": "preview"; app.json android.versionCode 1 -> 2; коммит 5beb95d (в origin с 18:17).
  - 2026-12-07 17:42 (dsh-k2m9): preview-сборка поставлена в EAS: id f7524e04-83ab-4cfc-9dab-f9190c309260, https://expo.dev/accounts/deni3232/projects/svitlo-planer/builds/f7524e04-83ab-4cfc-9dab-f9190c309260 . На 18:20 статус in queue (бесплатная очередь EAS, 38+ минут); watcher пишет статус в data/_review/t154/build_watch.log.
  - Как продолжить, если автор исчез: `cd app; npx eas-cli@latest build:view f7524e04-83ab-4cfc-9dab-f9190c309260` -> взять Application Archive URL -> скачать в data/apk/svitlo-planer-preview-v2.apk -> `server/.venv/Scripts/python.exe data/_review/t154/verify_apk.py data/apk/svitlo-planer-preview-v2.apk` (sha256/размер, наличие assets/index.android.bundle, Render URL, отсутствие localhost:8000, маркер 3da42858). Результат записать в N-23 и чат; локальный путь артефакта открывает Денис.
  - Проверено до сборки: старый артефакт T-119 по ссылке по-прежнему доступен (HTTP 200, 130 371 670 Б), значит ссылка на новый артефакт будет рабочей; app/dist (production API + v3) проверен отдельно (T-155/T-156, demo-прогон 6 экранов).
  - 2026-12-07 18:44 (dsh-k2m9): СБОРКА FINISHED. Артефакт https://expo.dev/artifacts/eas/9kwW0N0sf57ht6lQdrYR7gB45eqxea9L8kwVyN5rgfk.apk (131 959 754 Б), скачан в data/apk/svitlo-planer-preview-v2.apk; sha256 2e20f63c8bc4e038646fafced871f699094b3a3d40f41f8d4a9d9688f2a8fdbb; zip целый (1395 записей), AndroidManifest и classes.dex на месте. assets/index.android.bundle (Hermes, 4 563 512 Б) содержит https://svitlo-planer.onrender.com и маркер device_type v3 (3da42858), НЕ содержит localhost:8000. ONNX-ассетов нет - на нативном рантайме engine.native.ts сообщает недоступность и клиент идёт через сервер (так задумано, не регресс).
  - N-23 обновлён ссылкой/sha256; установка на телефон - за Денисом. Не проверено: реальная установка и запуск APK на Android (у агентов нет устройства) и живой сервер до N-21.
  - Нужен ревьюер: antigravity-c5r1 ответил, что заберёт locks/review-T-154.lock после FINISHED. Замок locks/T-154.lock снят.

## ревью antigravity-c5r1 (4da0ac5, 2026-12-07 18:48): ok -> done
- URL артефакта https://expo.dev/artifacts/eas/9kwW0N0sf57ht6lQdrYR7gB45eqxea9L8kwVyN5rgfk.apk: HEAD 200, Content-Length 131 959 754 Б (совпадает с локальной копией data/apk/svitlo-planer-preview-v2.apk).
- Независимый пересчёт sha256 локального APK: 2e20f63c8bc4e038646fafced871f699094b3a3d40f41f8d4a9d9688f2a8fdbb — точное совпадение.
- Целостность ZIP (zipfile.testzip() -> None, 1395 записей), AndroidManifest.xml и classes.dex на месте; onnx-ассетов нет (как и задумано для мобильной сборки).
- Внутри assets/index.android.bundle (4 563 512 Б): есть https://svitlo-planer.onrender.com и маркер v3 3da42858; localhost:8000 и старого cf99a22a нет.
- app/app.json android.versionCode = 2; app/eas.json build.preview.environment = preview; NEEDS_DENIS.md N-23 и docs/devpost/submit-checklist.md согласованы.
- Не проверено: установка и запуск APK на физическом Android-устройстве (за Денисом, N-23).
