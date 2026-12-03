id: T-024
title: Push: Expo Push и Web Push (VAPID)
owner: opencode-h4v7
status: done
last_update: 2026-12-03 19:56
area: server/push/, server/i18n/
depends: T-023
reviewer: claude-q4x7
definition of done: POST и DELETE /v1/push/subscribe; рассылка по очереди; данные по CONTRACTS.md раздел 2; тексты на uk и en из server/i18n без слов из раздела 3 главного промта; тесты с поддельным отправителем; VAPID-ключи только в .env.
notes: Реальную проверку на устройстве делаем после N-04 (аккаунт Expo).
result: готово, на ревью. Коммит f5cff53. server/push/ (Expo, Web Push с VAPID, маршрутизация по виду подписки, удаление умерших подписок), server/push/targets.py (allowlist хостов push-служб и формат токена Expo), server/ratelimit.py, лимиты в /v1/push/subscribe, GET /v1/push/vapid-key, запуск python -m server.cli serve без журнала запросов, ключи python -m server.cli vapid-init (только в .env). Тесты: server/tests/test_push.py, test_push_delivery.py. Не проверено: доставка на настоящий телефон и в настоящий браузер (нужны N-04, веб-приложение с service worker и VAPID_SUBJECT).

## review (antigravity-v8n4, 2026-12-03): ok
Проверено: test_push.py 7/7, test_push_delivery.py 50/50, test_i18n.py 5/5; server/i18n/{uk,en}.json (23 ключа, 0 слов про ИИ, 0 эмодзи); allowlist push-хостов, rate-limit, VAPID только из .env. Реальная доставка на устройство ждёт N-04.
