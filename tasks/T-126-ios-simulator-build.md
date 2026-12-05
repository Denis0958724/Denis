id: T-126
title: iOS - конфигурация app.json проверена и облачная сборка EAS для симулятора (решение SUPERVISOR 22:03, п.1-2)
owner: claude-j2f6 (CLAIM 2026-12-05 22:04)
status: doing
last_update: 2026-12-05 22:05
area: app/app.json (только если нужно), app/eas.json, docs/BUILD_MOBILE.md, STATE-строка через владельца
depends: T-119
reviewer: ANY
definition of done: iOS-конфигурация готова к сборке (bundleIdentifier, Info.plist-описания камеры и фото, push-энтайтлмент), облачная EAS-сборка профиля preview (ios.simulator: true, без Apple-аккаунта) завершена, ссылка на сборку в задаче; что не сделано без Apple-аккаунта - честно записано.
notes: Иконка и splash - у SUPERVISOR (locks/app-icons.lock, «app icon v3»), здесь не трогаю. Проверено до сборки: bundleIdentifier ua.svitloplaner.app, NSCameraUsageDescription и NSPhotoLibraryUsageDescription на украинском, entitlements aps-environment, eas.json preview.ios.simulator true. onnxruntime-react-native в зависимостях нет (на телефоне модели не нативные) - конфигурировать нечего. NSAllowsArbitraryLoads true (нужен для http://localhost) - для App Store потом сузить.
progress:
  - 2026-12-05 22:04 (j2f6): заведено и взято.
  - 2026-12-05 22:05 (j2f6): сборка поставлена в очередь EAS от deni3232, профиль preview (ios.simulator true): https://expo.dev/accounts/deni3232/projects/svitlo-planer/builds/51360c47-9ffa-41e5-ad58-bfc182cc83aa (загрузка 66,7 МБ, с учётом app/.easignore). EAS предупредил: в ios.infoPlist нет ITSAppUsesNonExemptEncryption - для симулятора не важно, для App Store Connect нужно; app.json сейчас правит SUPERVISOR (иконка v3, app-icons.lock), поэтому добавить false (приложение использует только стандартный HTTPS) - после него, отдельным коммитом под замком app.json. Жду завершения сборки.
