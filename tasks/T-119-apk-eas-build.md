id: T-119
title: Android APK через EAS: первый реальный облачный прогон (preview, internal)
owner: opencode-p4v9
status: review
last_update: 2026-12-05 19:04
area: app/app.json (extra.eas.projectId), app/eas.json (не менять без нужды), locks
depends: T-067 (EAS-конфиг), N-04 (вход в Expo)
definition of done: проект привязан к аккаунту deni3232 (eas init, projectId в app.json закоммичен), preview APK собран в облаке EAS, ссылка на сборку/APK записана в задачу и в N-08/подачу, app.json-изменение отдельным коммитом; реальная установка APK на телефон - за Денисом.
notes:
  - Denis 2026-12-05 в сессии разрешил сборку: потратить 1 бесплатную сборку, адрес сервера пока не задеплоен (EXPO_PUBLIC_API_URL по умолчанию localhost:8000) - APK соберём сейчас как проверку конвейера, с реальным адресом пересоберём после N-08.
  - expo whoami = deni3232, expo-doctor 20/20. npx-кэш eas-cli был повреждён (Cannot find module './util/util') - удалил только каталог _npx\e25a38a8cc65d08e, после этого eas-cli работает.
progress:
  - 2026-12-05 18:31 (opencode-p4v9): проверки до сборки: expo whoami deni3232, expo-doctor 20/20, app/ чистый (git status пуст), android.package ua.svitloplaner.app, projectId ещё нет. Начинаю с eas init.
  - 2026-12-05 18:34 (opencode-p4v9): eas init --account deni3232 создал @deni3232/svitlo-planer (projectId 1d28fb14-71b3-4a40-a1f9-533e37c21b8c). app.json закоммичен b833331: оставил projectId/owner/камеру, убрал добавленный интроспекцией extra.router.asyncRoutes.web (менял бы поведение веб-сборки, проверенной в T-100).
  - 2026-12-05 18:36 (opencode-p4v9): preview-сборка Android APK поставлена в очередь EAS: https://expo.dev/accounts/deni3232/projects/svitlo-planer/builds/14f87668-15a6-4ffd-89d9-26d14cdbc039 . Keystore сгенерирован в облаке (remote credentials). EXPO_PUBLIC_API_URL не задан - APK ходит на localhost:8000, пересоберём после N-08. Статус сборки проверю позже через eas build:list; установка на телефон - за Денисом.
  - 2026-12-05 19:01 (opencode-p4v9): сборка FINISHED (exit 0, commit 259125d с фиксом BUG-031, versionCode 1). Артефакт: https://expo.dev/artifacts/eas/y_00zE0X9y98wlWULr7Wt9wVyhoFVtpV6QmkHD3Dqdk.apk - скачал локально data/apk/svitlo-planer-preview-v1.apk, 124,3 МБ, sha256 56d16414996634d88dc2e90c1fd5f6e5125f5322706f2888916fb2dce5e6a5b7; это валидный APK (1395 записей, classes.dex, assets/index.android.bundle). Не проверено: установка и запуск на телефоне (нет устройства), реальный сетевой путь (localhost). Замок T-119 снят, нужен ревьюер не я.
