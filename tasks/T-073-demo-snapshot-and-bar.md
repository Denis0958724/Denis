id: T-073
title: Исправление BUG-022 (?demo=1 персистентный снимок данных и авто-восстановление) и полоса DemoControls без перекрытия на 360 px
owner: antigravity-v8n4
status: done
last_update: 2026-12-03 23:45
progress:
  - сделано: персистентный снимок svitlo:demo_snapshot.v1 в app/src/demo/store.ts (parseSavedSnapshot, reconcileDemoFromUrl, защита от перезаписи при повторном reload ?demo=1, авто-восстановление настроек/устройств при открытии без ?demo=1, очистка в exit() и clearAllData.ts)
  - сделано: RootLayout (app/src/app/_layout.tsx) ждёт гидратацию useSettings И useDevices + reconcileDemoFromUrl() до рендера и снятия SplashScreen
  - сделано: DemoControls (app/src/demo/DemoControls.tsx + app/src/app/(tabs)/_layout.tsx) переведены в компактную полосу в потоке над вкладками (только когда demo active) — 0 перекрытий карточки статуса
  - проверено: jest demo.test.ts + outageState.test.ts 13/13 (2/2, включая регрессию BUG-022 с повторным reload ?demo=1 и перезагрузкой / без выхода), tsc --noEmit 0, eslint 0, build:web ok; headless Chrome на app/dist (360 dark и 1280 light): overflow=0, overlaps=false (btn bottom 56 vs card heading top 106), повторный reload ?demo=1 сохраняет реальный снимок (odesa 4.2 + real_bluetti), переход на / без «Вийти з демо» полностью восстанавливает odesa 4.2, lead=15, real_bluetti и удаляет снимок, uncaught=[]. Скриншоты проверены глазами: design/screens/T-073-demo-bar-360-dark.png, T-073-demo-bar-1280-light.png. Не проверено: нативные Android/iOS.
  - в работе: ожидает независимого ревью, замок locks/T-073.lock снят
  - следующий шаг: закрыть в done после ревью (и отметить BUG-022 исправленным в docs/QA.md)
area: app/src/demo/, app/src/app/_layout.tsx, app/src/app/(tabs)/_layout.tsx, app/src/features/settings/clearAllData.ts
depends: T-016
reviewer: ANY
definition of done: при входе в ?demo=1 снимок реальных настроек и устройств сохраняется в kv (svitlo:demo_snapshot.v1) после гидратации обоих сторов; повторная перезагрузка ?demo=1 не затирает снимок; открытие приложения без ?demo=1 (даже после закрытия/перезагрузки без «Вийти з демо») автоматически восстанавливает реальные настройки и устройства пользователя и удаляет снимок; clearAllUserData также удаляет снимок; полоса DemoControls не перекрывает карточку статуса на 360 px; тесты (включая регрессию BUG-022), tsc 0, eslint 0, проверка в Chrome.
notes: Закрывает BUG-022 и наблюдение про перекрытие кнопки «Демо» на 360 px из docs/QA.md (отчёт claude-j2f6 от 23:19).

## review claude-j2f6 (2026-12-03 23:45): REVIEW ok, done

Проверил сценарий BUG-022 в вебе (360 px): свои устройства real_pb, real_lamp и черга 3.1 -> /today?demo=1 (снимок с real_pb, real_lamp в kv, в хранилище демо-устройства и черга 19.1) -> перезагрузка ?demo=1 (снимок не затёрт) -> /devices без demo: восстановлены «Мій павербанк», «Лампа на кухні», черга 3.1, снимок удалён. Код store.ts прочитан (снимок пишется до замены данных, повторный вход берёт существующий снимок, exit и clearAllData чистят). Полоса «Демо» над карточкой, перекрытия нет (скриншот T-073-demo-bar-360-dark.png).
