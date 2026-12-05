# Сборка Android (APK) и iOS через EAS Build

Приложение «Світло-Планер» собирается из единой кодовой базы Expo (`app/`, SDK 58, React Native 0.88). Облачная сборка через Expo Application Services (EAS) решает две задачи:
1. Не требует локального Android SDK / Xcode.
2. Обходит ограничение Windows/Gradle на пробелы и кириллицу в локальном пути к проекту.

## Профили в `app/eas.json`

| Профиль | Назначение | Android | iOS |
|---|---|---|---|
| `development` | Dev Client для отладки нативных модулей (уведомления, камера, ONNX) | APK (`internal`) | Simulator |
| `preview` | Устанавливаемый APK для телефона и жюри конкурса | APK (`internal`) | Simulator |
| `production` | Релизный пакет для Google Play / App Store | AAB (`app-bundle`) | Device (нужен Apple Developer) |

## Переменные окружения

Адрес сервера задаётся переменной времени сборки `EXPO_PUBLIC_API_URL` (по умолчанию в `app/src/config.ts` стоит `http://localhost:8000` для локальной разработки). Для публичного APK задайте адрес задеплоенного сервера перед сборкой:
- через EAS Environment Variables (`eas env:create --name EXPO_PUBLIC_API_URL --value https://<host> --environment preview`);
- либо временно в профиле `preview.env` в `app/eas.json` (не коммитьте секреты).

## Пошаговая сборка Android APK (Windows PowerShell)

1. Проверьте, что вход в аккаунт Expo выполнен (см. `NEEDS_DENIS.md`, пункт `N-04`):
   ```powershell
   cd app
   npx.cmd expo whoami
   ```
2. Установите `eas-cli` один раз глобально (если команда `eas` ещё не установлена):
   ```powershell
   npm.cmd install -g eas-cli
   eas --version
   eas whoami
   ```
3. Один раз привяжите проект к аккаунту Expo (добавит `extra.eas.projectId` в `app/app.json`):
   ```powershell
   eas init
   ```
4. Проверьте конфигурацию перед загрузкой в облако:
   ```powershell
   npx.cmd expo-doctor
   npx.cmd expo config --type introspect --json > $null
   ```
5. Запустите сборку устанавливаемого Android APK:
   ```powershell
   eas build --platform android --profile preview
   ```
   После завершения EAS выдаст ссылку на `.apk` и QR-код для установки на телефон.

## Сборка для iOS

- **Симулятор iOS** (`preview` / `development`): собирается на macOS-воркерах EAS без платного аккаунта Apple Developer, но не устанавливается на физический iPhone.
- **Физический iPhone / TestFlight** (`production`): требуется аккаунт Apple Developer (`N-10` в `NEEDS_DENIS.md`). В `app/app.json` уже настроены `bundleIdentifier` (`ua.svitloplaner.app`), `buildNumber`, `supportsTablet: true` и тексты разрешений камеры/галереи на украинском (`NSCameraUsageDescription`, `NSPhotoLibraryUsageDescription`).

## Что проверено и что нет

- **Проверено локально (2026-12-03):** `expo-doctor` (20/20 проверок без ошибок), `expo config --type introspect` (все 10 плагинов `app.json` резолвятся для Android и iOS), `app/eas.json` и `app/.easignore` покрыты тестом `app/src/pwa/__tests__/mobileConfig.test.ts`.
- **Проверено облачными сборками (2026-12-05):** Android `preview` (APK, сборка `14f87668`, T-119) и iOS `preview` для симулятора (сборка [`51360c47`](https://expo.dev/accounts/deni3232/projects/svitlo-planer/builds/51360c47-9ffa-41e5-ad58-bfc182cc83aa), T-126: iOS, 0.1.0 build 1, SDK 58, собрана за 6 минут без аккаунта Apple). В `ios.infoPlist` добавлен `ITSAppUsesNonExemptEncryption: false` (приложение использует только стандартный HTTPS). Адрес сервера в эти сборки не встроен (`EXPO_PUBLIC_API_URL` не задан) - на телефоне работает офлайн-часть до хостинга сервера (`N-08`).
- **Не проверено:** установка `.apk` на физический Android-телефон, запуск iOS-сборки в симуляторе (нужен Mac с Xcode) и на iPhone (нужен Apple Developer, `N-10`). Перед App Store ещё сузить `NSAllowsArbitraryLoads` (сейчас разрешён http для `localhost`).
