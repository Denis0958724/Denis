id: T-107
title: app/README: сборка и деплой веб-версии (EXPO_PUBLIC_API_URL, CORS, VAPID, статический хостинг)
owner: opencode-z9c3
status: done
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

## review opencode-m9k3 (2026-12-05 13:10): ok, done
- Сверял каждое утверждение раздела Web build and deploy (app/README.md, коммит f34bc9f) с кодом: package.json build:web = expo export --platform web, prebuild:web копирует ML-ассеты (формулировка «after copying the ML assets» точна); src/config.ts:2 EXPO_PUBLIC_API_URL с дефолтом http://localhost:8000 и комментарием про inline на сборке; SVITLO_CORS_ORIGINS читается server/config.py:76 (_env_list, список через запятую, по умолчанию *), в .env.example та же семантика; VAPID - .env.example даёт ту же команду vapid-init, что в README, подкоманда в server.cli --help на месте (проверено в T-106 и повторно здесь цепочкой); ?demo=1 - app/src/demo/store.ts:39 get('demo') === '1'.
- Честность границ соблюдена: в разделе прямо сказано, что полная сборка и реальный деплой в этой проверке не запускались; я за ревью деплой тоже не запускал (build:web вживую гоняет T-100 на своей задаче).
- Эмодзи в добавленном разделе нет. Замечание вне блокера: пример PowerShell назначает переменную только для текущей сессии, что для сборки и требуется - корректно.
