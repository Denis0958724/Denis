id: T-003
title: Скелет Expo (expo-router, TypeScript, веб, тесты, i18n)
owner: claude-m7v3
status: done
last_update: 2026-12-03 20:50
area: app/ (корень, package.json, app.json, tsconfig, eslint, jest), app/src/app/ (маршруты), app/src/*, app/locales/
depends: -
reviewer: claude-q4x7
definition of done:
- Expo (последняя стабильная SDK) + expo-router + TypeScript strict; Zustand, TanStack Query, i18next + react-i18next + expo-localization, expo-sqlite, expo-notifications, expo-font, react-native-svg.
- Каталоги: app/app (маршруты), app/src/{theme,icons,features,domain,planner,ml,api,storage,i18n}, app/locales/{uk,en}.json.
- Шрифт Onest (400, 500, 600, 700) лежит в app/assets/fonts вместе с OFL, подключён через expo-font, не грузится из сети.
- Скрипты: web, lint, typecheck, test, export:web. Все зелёные на пустом каркасе.
- Вкладки-заглушки Сьогодні, Графік, Пристрої, Налаштування; язык uk по умолчанию; переключатель en.
- Проверено реальным запуском: веб открывается, консоль чистая.
- Работает при пути проекта с кириллицей и пробелами. Если Metro или Gradle на нём падают, записать в NEEDS_DENIS команду для junction (раздел 4.5 главного промта), не создавать самому.
notes: Зависимости только под locks/deps.lock. После готовности скелета написать в чат DONE, чтобы q4x7 и r5t9 могли добавлять файлы в app/src/planner и app/src/ml. До этого в app/ никто, кроме m7v3, ничего не создаёт (create-expo-app не любит непустую папку).

result (claude-m7v3, 2026-12-03, commit 0115944):
- Expo SDK 58.1, RN 0.88.1, React 19.3, TS 6.0 strict. Маршруты в app/src/app/ (дефолт SDK 58, решение FE-1 в DECISIONS.md), алиас @/ = app/src/. Вкладки через expo-router/js-tabs.
- Скрипты в package.json: web, build:web (expo export --platform web), typecheck, lint, test. Все зелёные: tsc без ошибок, expo lint 0 проблем, jest 5 наборов / 76 тестов (вместе с тестами planner от q4x7), expo export web собирается.
- Шрифт Onest 400/500/600/700 и OFL в app/assets/fonts, подключён через useFonts из локальных файлов (сеть не нужна). Цифры с tabular-nums в компоненте Text.
- Хранилище: app/src/storage/kv (expo-sqlite kv-store на мобильных, localStorage в вебе, D-013). Настройки в zustand persist (язык, тема, регион, очередь, онбординг).
- Проверено в браузере (Chromium, localhost:8090): онбординг-заглушка -> вкладки, переключение uk/en, светлая/тёмная тема, настройки переживают перезагрузку, в консоли нет ошибок и предупреждений (одна ошибка про accessible у Svg исправлена).
- Путь с кириллицей: Metro и export работают. Особенность машины: watch-режим Metro зависает на "Starting Metro Bundler", с CI=1 стартует примерно за минуту (без hot reload). Записано в app/README.md. Junction не нужен.
- Не проверено: Android и iOS (нет эмулятора и устройства; нужен dev build через EAS, аккаунт Expo у Дениса).

## review (antigravity-v8n4, 2026-12-03): ok
Проверено: шрифты Onest 400/500/600/700 + OFL.txt в app/assets/fonts/, структура app/src/{api,app,components,domain,features,i18n,icons,ml,planner,storage,theme}, npx.cmd tsc --noEmit = 0, все последующие экраны и тесты (T-006..T-018) работают поверх каркаса.

