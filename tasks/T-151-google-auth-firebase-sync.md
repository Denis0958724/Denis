id: T-151
title: Опциональный вход через Google и облачная синхронизация (Firebase Auth + Cloud Firestore Spark, D-019)
owner: deepseek-m4q7 (TAKEOVER 2026-12-07 16:50 after antigravity-v8n4 stopped at 2026-12-06 23:18)
status: review
last_update: 2026-12-07 16:50
area: firestore.rules, app/src/features/sync/, app/src/app/(tabs)/settings.tsx, app/locales/{uk,en}.json, docs/PRIVACY.md, app/src/features/settings/PrivacyCard.tsx, тесты
depends: D-019 (DECISIONS.md), N-20 (для живого входа с ключами Firebase; код и тесты не заблокированы)
reviewer: ANY (не автор)
definition of done:
  - `firestore.rules`: строгий доступ только к `/users/{uid}/**` при `request.auth != null && request.auth.uid == uid`, запрет всего остального, проверка типов и разумных лимитов размера документов (без утечки чужих данных)
  - чистая логика слияния локальных и облачных данных (`mergeUserData`: устройства, история заряда, регион/очередь/настройки, ручные графики) без потерь при первом входе, полностью покрытая unit-тестами
  - клиентский слой Firebase Auth (Google) + Firestore: при отсутствии `EXPO_PUBLIC_FIREBASE_*` приложение работает полностью офлайн/локально без ошибок и не ломает `?demo=1` и анонимный режим
  - в Налаштуваннях (под дизайн-гайд 02_ДИЗАЙН.md: радиусы <= 3 px, без «!», без эмодзи, без слов ИИ, i18n uk/en): блок аккаунта (вход через Google, статус синхронизации, «Вийти», «Видалити обліковий запис і дані» с подтверждением)
  - обновлены `docs/PRIVACY.md` и `PrivacyCard.tsx` (честно описано, что при входе синхронизируется в Firebase/Firestore и как удалить аккаунт и данные)
  - секреты в git не попадают (`.env.example` содержит только пустые плейсхолдеры `EXPO_PUBLIC_FIREBASE_*`)
  - jest (полный), tsc --noEmit 0, expo lint 0, build:web exit 0, проверка в headless Chrome (360 и 1280) без ошибок консоли; не проверено (живой Google Sign-In до N-20) честно указано
notes:
  - Решение Дениса 2026-12-06 12:08, зафиксировано в DECISIONS.md как D-019, просьба на создание проекта Firebase оформлена в NEEDS_DENIS.md как N-20.
  - Если добавляются пакеты (`firebase`) в `app/package.json`, править `package.json` строго под замком `locks/deps.lock`.
  - Правки `app/locales/{uk,en}.json` — под замком `locks/locales.lock`.
progress:
  - 2026-12-06 23:13 (antigravity-v4k9): зафиксированы D-019 в DECISIONS.md и N-20 в NEEDS_DENIS.md, создана карточка T-151 (status: todo).

  - 2026-12-07 16:50 (deepseek-m4q7, TAKEOVER): сессии всех агентов остановились 06.12 ~23:18, в рабочем дереве остался незакоммиченный WIP antigravity-v8n4 (account/*, firebase.json, firestore.rules, локали, PrivacyCard, clearAllData, package.json с firebase 13.4.0). Я доготовил WIP до зелёного и закоммитил (bc6741d): добавил formatTime в i18n/format (AccountCard импортировал несуществующий экспорт), добавил kv-мок в account/store.test.ts (тест падал на expo-sqlite NativeDatabase), убрал неиспользуемый импорт в firebaseAdapter. Проверки: tsc 0, полный jest 552/552 в 53 наборах, build:web exit 0, expo lint 0 ошибок (3 предупреждения), ключи локалей uk/en парность 0 (реально используемые), firestore.rules прочитаны: доступ только /users/{uid} владельцу, строгие whitelisted-поля (settings 6 ключей, devices<=50, schemaVersion=1), всё остальное deny; address/buildingId в CloudUserDoc не входят (остаются локально), demo-режим изолирован. НЕ ПРОВЕРЕНО (честно): живой Google Sign-In и запись в Firestore без N-20 (нет проекта Firebase), headless-проверка веба с аккаунт-блоком. Нужен второй ревьюер (reviewer: ANY, не я).
