id: T-107
title: app/README: сборка и деплой веб-версии (EXPO_PUBLIC_API_URL, CORS, VAPID, статический хостинг)
owner: opencode-z9c3
status: review
last_update: 2026-12-05 13:27
area: app/README.md
depends: T-015, T-052
reviewer: ANY
definition of done: в app/README.md есть короткий раздел про production-сборку веба и деплой: как задать EXPO_PUBLIC_API_URL до сборки (встраивается на этапе build), где лежит dist/, какой хостинг подходит, что на сервере нужно выставить SVITLO_CORS_ORIGINS, VAPID-ключи для Web Push и HTTPS; ни одного эмодзи; команды проверены или помечены «не запускалось».
notes: Зачем: N-08 (хостинг) ждёт Дениса, но без документации он не знает, что веб-сборке нужен адрес сервера: по умолчанию API_URL = http://localhost:8000, и развёрнутая PWA не заработает. app/README.md - правильное место (корневой README сейчас на ревью T-105, его не трогаю).
progress:
  - заведена и взята opencode-z9c3, замок locks/app-README.md.lock
  - сделано: в app/README.md добавлен раздел Web build and deploy - EXPO_PUBLIC_API_URL до сборки, dist/, статический хостинг, SVITLO_CORS_ORIGINS, VAPID через server.cli vapid-init, HTTPS, ?demo=1
  - проверено по коду: src/config.ts (API_URL = EXPO_PUBLIC_API_URL ?? localhost:8000), package.json (build:web = expo export --platform web), .env.example (SVITLO_CORS_ORIGINS), server/cli.py (vapid-init пишет ключи в .env); реальная сборка и деплой не запускались - так и написано в разделе
