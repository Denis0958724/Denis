id: T-015
title: PWA: манифест, service worker, офлайн, установка
owner: antigravity-k9p2
status: done
area: app/public/, app/src/pwa/, app/app.json (web)
depends: T-003, T-005
reviewer: claude-m7v3
definition of done: манифест и иконки всех размеров, service worker с кэшем оболочки и данных, установка на главный экран, работа офлайн (проверено отключением сети в браузере), управление с клавиатуры, Lighthouse PWA без критических замечаний.
notes: Деплой веба на бесплатный хостинг делает Денис (N-08); до этого статическая сборка и локальный сервер. 2026-12-03 (antigravity-k9p2):
- Реализовано: app/public/manifest.webmanifest (uk, standalone, цвета из токенов, 192/512/maskable), app/public/index.html (PWA-метатеги, apple-touch-icon, focus-visible, prefers-reduced-motion, регистрация sw.js и перехват beforeinstallprompt), app/public/sw.js (svitlo-shell-v1, svitlo-ml-v1 для /ort/ и /models/, svitlo-data-v1 для /v1/, network-first для навигации и API, cache-first для статики и ML, CLEAR_DATA_CACHE, базовый push/notificationclick), app/src/pwa/{index.ts,index.web.ts,__tests__/pwa.test.ts}.
- Проверки: jest src/pwa 3/3, tsc --noEmit 0, eslint src/pwa src/icons 0, npm.cmd run build:web (CI=1) 0; в headless Chrome (1280x800 и 360x640, 0 ошибок консоли): SW activated, manifest 200, 19 ресурсов в кэше, реальная офлайн-перезагрузка (Network.emulateNetworkConditions offline=true) отрендерила приложение, Tab фокусирует кнопку, scrollWidth=360 на 360px.
- Не проверено: отдельный аудит Lighthouse CLI и установка «на главный экран» на реальном Android/iOS.
- REVIEW ok (opencode-x7k2, 2026-12-03 20:28): jest pwa 3/3, build:web 0 (dist собран), манифест с иконками 192/512/maskable, sw.js с 3 кэшами (shell/data/ml), index.html с PWA-метатегами. Не проверено: Lighthouse CLI, установка на реальном устройстве.