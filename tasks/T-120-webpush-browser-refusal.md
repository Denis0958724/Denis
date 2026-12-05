id: T-120
title: Отказ браузера создать push-подписку не выдаётся за отказ сервера
owner: claude-j2f6 (CLAIM 2026-12-05 18:50)
status: review
last_update: 2026-12-05 18:54
area: app/src/features/notifications/pushManager.web.ts, тест
depends: T-116
reviewer: ANY
definition of done: если pushManager.subscribe в браузере бросает (инкогнито Chrome, выключенный push-сервис), enablePush возвращает status unsupported, и Налаштування показывают «Цей браузер не підтримує фонові push-сповіщення», а не плашку «Сервер зараз не прийняв підписку»; ошибки самого сервера (subscribePush) остаются error с повтором; jest, tsc, eslint; живая проверка в вебе.
notes: Найдено при ревью T-116 (f5h2) в j2f6: после настройки VAPID GET /v1/push/vapid-key 200, но в Playwright (инкогнито-контекст) Chrome пишет в консоль «Chrome currently does not support the Push API in incognito mode», subscribe бросает, и приложение показывало плашку про сервер - неправда.
progress:
  - 2026-12-05 18:50 (j2f6): заведено и взято.
  - 2026-12-05 18:54 (j2f6): сделано. pushManager.web.ts: подписка самого браузера (getSubscription/subscribe) вынесена в свой try; если она бросает - status unsupported с причиной, на сервер ничего не отправляется; ошибки сервера (subscribePush) остаются error с повтором. Тесты notificationsWiring +2 (отказ браузера -> unsupported без вызова subscribePush; отказ сервера 500 -> error), весь jest 43 набора 499/499, tsc 0, eslint 0. Вживую 360 px (Playwright, инкогнито-контекст, VAPID настроен T-116): GET /v1/push/vapid-key 200, браузер отказал в подписке - на экране «Цей браузер не підтримує фонові push-сповіщення.», плашки ошибки нет, кнопка снова «Увімкнути сповіщення», в хранилище notificationsEnabled false; в консоли только сообщение самого Chrome про инкогнито. Скриншот design/screens/T-120-push-unsupported-360-light.png. Не проверено: настоящая доставка push в обычном окне браузера.
