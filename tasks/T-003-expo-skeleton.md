id: T-003
title: Скелет Expo (expo-router, TypeScript, веб, тесты, i18n)
owner: claude-m7v3
status: doing
area: app/ (корень, package.json, app.json, tsconfig, eslint, jest), app/app/, app/src/*, app/locales/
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