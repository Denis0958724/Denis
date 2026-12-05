id: T-118
title: Android APK через EAS: первый реальный облачный прогон (preview, internal)
owner: opencode-p4v9
status: doing
last_update: 2026-12-05 18:31
area: app/app.json (extra.eas.projectId), app/eas.json (не менять без нужды), locks
depends: T-067 (EAS-конфиг), N-04 (вход в Expo)
definition of done: проект привязан к аккаунту deni3232 (eas init, projectId в app.json закоммичен), preview APK собран в облаке EAS, ссылка на сборку/APK записана в задачу и в N-08/подачу, app.json-изменение отдельным коммитом; реальная установка APK на телефон - за Денисом.
notes:
  - Denis 2026-12-05 в сессии разрешил сборку: потратить 1 бесплатную сборку, адрес сервера пока не задеплоен (EXPO_PUBLIC_API_URL по умолчанию localhost:8000) - APK соберём сейчас как проверку конвейера, с реальным адресом пересоберём после N-08.
  - expo whoami = deni3232, expo-doctor 20/20. npx-кэш eas-cli был повреждён (Cannot find module './util/util') - удалил только каталог _npx\e25a38a8cc65d08e, после этого eas-cli работает.
progress:
  - 2026-12-05 18:31 (opencode-p4v9): проверки до сборки: expo whoami deni3232, expo-doctor 20/20, app/ чистый (git status пуст), android.package ua.svitloplaner.app, projectId ещё нет. Начинаю с eas init.
