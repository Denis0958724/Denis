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
area: app/eas.json, app/.easignore, app/app.json, app/src/pwa/__tests__/mobileConfig.test.ts, docs/BUILD_MOBILE.md
depends: T-003, T-015
reviewer: ANY
definition of done: валидный app/eas.json с профилями development (dev client), preview (Android APK для установки и жюри) и production (AAB); app/.easignore исключает тяжёлые локальные артефакты; versionCode и buildNumber в app/app.json; expo config --type introspect и expo-doctor зелёные; тест проверяет конфиг, разрешения и отсутствие эмодзи/слов ИИ; честная инструкция docs/BUILD_MOBILE.md (с указанием, что живая облачная сборка EAS запускается после eas init под аккаунтом Дениса).
notes: Создана по разделу 4.6 общих правил (пункт 3 критического пути STATE.md, N-04). Не запускаем облачные билды и не привязываем projectId без отдельного подтверждения Дениса.
