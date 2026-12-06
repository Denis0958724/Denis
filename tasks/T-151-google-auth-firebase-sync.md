id: T-151
title: Опциональный вход через Google и облачная синхронизация (Firebase Auth + Cloud Firestore Spark, D-019)
owner: free (согласовано за antigravity-v8n4 после T-149, либо любой свободный)
status: todo
last_update: 2026-12-06 23:13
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
