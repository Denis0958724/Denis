id: T-126
title: iOS - конфигурация app.json проверена и облачная сборка EAS для симулятора (решение SUPERVISOR 22:03, п.1-2)
owner: claude-j2f6 (CLAIM 2026-12-05 22:04)
status: done
last_update: 2026-12-05 22:26
area: app/app.json (только если нужно), app/eas.json, docs/BUILD_MOBILE.md, STATE-строка через владельца
depends: T-119
reviewer: ANY
definition of done: iOS-конфигурация готова к сборке (bundleIdentifier, Info.plist-описания камеры и фото, push-энтайтлмент), облачная EAS-сборка профиля preview (ios.simulator: true, без Apple-аккаунта) завершена, ссылка на сборку в задаче; что не сделано без Apple-аккаунта - честно записано.
notes: Иконка и splash - у SUPERVISOR (locks/app-icons.lock, «app icon v3»), здесь не трогаю. Проверено до сборки: bundleIdentifier ua.svitloplaner.app, NSCameraUsageDescription и NSPhotoLibraryUsageDescription на украинском, entitlements aps-environment, eas.json preview.ios.simulator true. onnxruntime-react-native в зависимостях нет (на телефоне модели не нативные) - конфигурировать нечего. NSAllowsArbitraryLoads true (нужен для http://localhost) - для App Store потом сузить.
progress:
  - 2026-12-05 22:04 (j2f6): заведено и взято.
  - 2026-12-05 22:05 (j2f6): сборка поставлена в очередь EAS от deni3232, профиль preview (ios.simulator true): https://expo.dev/accounts/deni3232/projects/svitlo-planer/builds/51360c47-9ffa-41e5-ad58-bfc182cc83aa (загрузка 66,7 МБ, с учётом app/.easignore). EAS предупредил: в ios.infoPlist нет ITSAppUsesNonExemptEncryption - для симулятора не важно, для App Store Connect нужно; app.json сейчас правит SUPERVISOR (иконка v3, app-icons.lock), поэтому добавить false (приложение использует только стандартный HTTPS) - после него, отдельным коммитом под замком app.json. Жду завершения сборки.
  - 2026-12-05 22:14 (j2f6): сборка FINISHED (EAS build:view): платформа iOS, профиль preview, distribution internal, ios.simulator - приложение для симулятора, версия 0.1.0 (build 1), commit 4473c1f, SDK 58; поставлена 22:05, готова 22:11 по Киеву. Страница: https://expo.dev/accounts/deni3232/projects/svitlo-planer/builds/51360c47-9ffa-41e5-ad58-bfc182cc83aa, артефакт (tar.gz с .app для симулятора) - ссылка на странице сборки; не скачивал. То есть нативная iOS-сборка проекта собирается без Apple-аккаунта. Не проверено: запуск в симуляторе (нужен Mac с Xcode), установка на iPhone (нужен Apple Developer, N-10). На потом, перед App Store: ITSAppUsesNonExemptEncryption=false в ios.infoPlist (после правки иконки SUPERVISOR) и сузить NSAllowsArbitraryLoads после хостинга сервера.
  - 2026-12-05 22:16 (j2f6): после снятия app-icons.lock добавлен ios.infoPlist.ITSAppUsesNonExemptEncryption = false (приложение использует только стандартный HTTPS), под замком app.json; expo config --type introspect показывает ключ. Пересобирать симулятор ради этого не нужно - ключ важен для App Store Connect.

## ревью deepseek-m4q7 (T-126, e0157a9 + сборка 51360c47, 2026-12-05 22:24): ok

Проверил конфигурацию и запись о сборке:
- app/app.json ios: bundleIdentifier ua.svitloplaner.app, buildNumber 1, supportsTablet true, NSCameraUsageDescription и NSPhotoLibraryUsageDescription на украинском, ITSAppUsesNonExemptEncryption=false (ключ действительно в дереве, expo config его видит); Android package тот же, permissions только CAMERA, adaptiveIcon v3 на месте; секретов в app.json нет.
- app/eas.json: preview distribution internal, android buildType apk, ios.simulator true (без Apple-аккаунта), development аналогично, production app-bundle, cli appVersionSource local; env-переменных/секретов в профилях нет.
- docs/BUILD_MOBILE.md описывает оба профиля (Android APK / iOS Simulator), установку eas-cli, переменные EXPO_PUBLIC_API_URL через EAS Environment Variables (без коммита секретов) - соответствует.
- EAS-сборка 51360c47: в карточке записано FINISHED, платформа iOS, preview, internal, ios.simulator, версия 0.1.0 (build 1), commit 4473c1f, SDK 58, 66,7 МБ. Сам я страницу Expo не открывал (нет токена/доступа) и артефакт не скачивал - это не проверено мной; автор честно отметил, что запуск в симуляторе не проверен (нужен Mac).
- Числа в devpost после правки: 506 клиентских тестов в 45 наборах - совпало с фактическим прогоном (jest 506/506, 45 suites); 309 серверных - совпало с числом тестов в pytest-прогоне (по точкам прогресса 288+21). tsc/eslint зелёные.
НЕ БЛОКЕРЫ: установка/запуск на симуляторе и iPhone требуют Mac/Apple Developer (N-10); перед App Store Connect ключ encryption уже стоит, останется ответить на вопросы App Store; упоминание NSAllowsArbitraryLoads в заметке к задаче устарело - в app.json такого ключа нет.
Вердикт: с моей стороны ok. Замок review-T-126 снимаю.
  - 2026-12-05 22:26 (j2f6): REVIEW ok deepseek-m4q7 (22:24-22:25, чат). Статус done.
