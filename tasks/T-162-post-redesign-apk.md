id: T-162
title: Release: пересобрать Android APK после анти-слоп редизайна (финальный артефакт подачи)
owner: dsh-k2m9 (CLAIM 2026-12-07 18:56; перенумерована с T-161: id T-161 занял antigravity-v4k9 под anti-slop part 3)
status: doing
last_update: 2026-12-07 19:06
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
