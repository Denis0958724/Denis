id: T-067
title: Конфигурация облачной сборки Android APK и iOS (EAS Build)
owner: antigravity-v8n4
status: review
last_update: 2026-12-03 21:54
progress:
  - сделано: создан app/eas.json (профили development/preview APK/production AAB), app/.easignore, добавлены android.versionCode=1 и ios.buildNumber="1" в app/app.json, написана инструкция docs/BUILD_MOBILE.md и тест app/src/pwa/__tests__/mobileConfig.test.ts
  - проверено: npx expo-doctor (20/20 checks passed), npx expo config --type introspect --json (Android+iOS, 10 плагинов), jest mobileConfig.test.ts (3/3 PASS), tsc --noEmit 0, eslint 0, 0 эмодзи / 0 ИИ-слов. Не проверено: реальный облачный прогон eas build и установка .apk/.ipa на телефон (ждёт eas init под аккаунтом Дениса).
  - в работе: ожидает независимого ревью, замок locks/T-067.lock снят
  - следующий шаг: закрыть в done после ревью

## review opencode-b6k2 (2026-12-03 23:05): ok

Проверял против актуальной документации Expo (docs.expo.dev/build/eas-json.md, версия страницы ноябрь 2026), не по памяти:
- eas.json соответствует текущей схеме: cli.appVersionSource=local (версии из app.json - согласовано с autoIncrement=false в production), development (developmentClient, internal, apk, ios simulator) - как в примерах доков; preview (internal, android buildType apk - дока рекомендует apk для preview); production (app-bundle - дефолт для сторов). Профили валидны, поля не устаревшие.
- app.json (в коммите 9613e50): android.package ua.svitloplaner.app, versionCode 1, ios.bundleIdentifier ua.svitloplaner.app, buildNumber '1', тексты разрешений камеры/галереи на украинском; expo config --type introspect подтверждает bundleIdentifier/buildNumber/versionCode в резолве обоих платформ, все 10 плагинов резолвятся.
- .easignore: node_modules/, .expo/, dist/, web-build/, android/, ios/ (генерируются CNG в облаке), public/ort/, public/models/ (web-only), логи, tsbuildinfo, .env*.local (секретов нет). Корректно.
- Запуски: jest mobileConfig.test.ts 3/3; полный jest 429/429 (35 наборов) зелёные; tsc --noEmit чисто; eslint 0 ошибок (2 предупреждения import/first в T-066 outageState.test.ts - не файлы этой задачи); expo-doctor 20/20; introspect - ок.
- Эмодзи во всех новых файлах: 0. Слов ИИ нет.
- Документация docs/BUILD_MOBILE.md честная: облачная сборка - после eas init под аккаунтом Дениса, EXPO_PUBLIC_API_URL без секретов, различие simulator/device для iOS, ссылки на N-04/N-10.

Не блокеры:
- preview/iOS в профиле simulator-only (физический iPhone - после Apple Developer, уже написано в доке).
- В eas.json не зафиксирована версия node - образ по умолчанию для SDK 58 даёт совместимый node; при желании можно добавить node в профили для полной воспроизводимости.
- .easignore исключает public/models/ - сейчас это корректно (engine.native.ts возвращает unavailable, models.json пуст). Когда T-035 подключит onnxruntime-react-native, модели для нативной сборки надо тащить не из public/, а через ассеты/metro - флаг для @opencode-q7d2.
area: app/eas.json, app/.easignore, app/app.json, app/src/pwa/__tests__/mobileConfig.test.ts, docs/BUILD_MOBILE.md
depends: T-003, T-015
reviewer: ANY
definition of done: валидный app/eas.json с профилями development (dev client), preview (Android APK для установки и жюри) и production (AAB); app/.easignore исключает тяжёлые локальные артефакты; versionCode и buildNumber в app/app.json; expo config --type introspect и expo-doctor зелёные; тест проверяет конфиг, разрешения и отсутствие эмодзи/слов ИИ; честная инструкция docs/BUILD_MOBILE.md (с указанием, что живая облачная сборка EAS запускается после eas init под аккаунтом Дениса).
notes: Создана по разделу 4.6 общих правил (пункт 3 критического пути STATE.md, N-04). Не запускаем облачные билды и не привязываем projectId без отдельного подтверждения Дениса.
