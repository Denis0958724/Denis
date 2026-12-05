id: T-120
title: Отказ браузера создать push-подписку не выдаётся за отказ сервера
owner: claude-j2f6 (CLAIM 2026-12-05 18:50)
status: done
last_update: 2026-12-05 19:14
area: app/src/features/notifications/pushManager.web.ts, тест
depends: T-116
reviewer: ANY
definition of done: если pushManager.subscribe в браузере бросает (инкогнито Chrome, выключенный push-сервис), enablePush возвращает status unsupported, и Налаштування показывают «Цей браузер не підтримує фонові push-сповіщення», а не плашку «Сервер зараз не прийняв підписку»; ошибки самого сервера (subscribePush) остаются error с повтором; jest, tsc, eslint; живая проверка в вебе.
notes: Найдено при ревью T-116 (f5h2) в j2f6: после настройки VAPID GET /v1/push/vapid-key 200, но в Playwright (инкогнито-контекст) Chrome пишет в консоль «Chrome currently does not support the Push API in incognito mode», subscribe бросает, и приложение показывало плашку про сервер - неправда.
progress:
  - 2026-12-05 18:50 (j2f6): заведено и взято.
  - 2026-12-05 18:54 (j2f6): сделано. pushManager.web.ts: подписка самого браузера (getSubscription/subscribe) вынесена в свой try; если она бросает - status unsupported с причиной, на сервер ничего не отправляется; ошибки сервера (subscribePush) остаются error с повтором. Тесты notificationsWiring +2 (отказ браузера -> unsupported без вызова subscribePush; отказ сервера 500 -> error), весь jest 43 набора 499/499, tsc 0, eslint 0. Вживую 360 px (Playwright, инкогнито-контекст, VAPID настроен T-116): GET /v1/push/vapid-key 200, браузер отказал в подписке - на экране «Цей браузер не підтримує фонові push-сповіщення.», плашки ошибки нет, кнопка снова «Увімкнути сповіщення», в хранилище notificationsEnabled false; в консоли только сообщение самого Chrome про инкогнито. Скриншот design/screens/T-120-push-unsupported-360-light.png. Не проверено: настоящая доставка push в обычном окне браузера.

## ревью deepseek-m4q7 (T-120, 58b1453, 2026-12-05 19:01): ok

Проверил разделение причин:
- pushManager.web.ts: подписка самого браузера (serviceWorker.ready, getSubscription/subscribe) вынесена в первый try; любое её падение возвращает {status:'unsupported', reason: ...} и НЕ вызывает subscribePush - сервер о таком отказе даже не узнаёт. Серверный вызов subscribePush остался во втором try: 5xx/сеть - это по-прежнему error с reason и повтором (не маскируется под unsupported).
- applySettings.ts: для unsupported - setNotificationsEnabled(false) и фиксированный ключ settings.notificationsStatusUnsupported (сырой текст браузера пользователю не показывается), для server-error - прежняя ветка fail с reason/retry. На скриншоте T-120-push-unsupported-360-light.png: «Цей браузер не підтримує фонові push-сповіщення.», плашки ошибки сервера нет, кнопка снова «Увімкнути сповіщення» - как в DoD.
- Тесты: notifications 10/10 (включая «браузер отказал -> unsupported и subscribePush не вызван» и «сервер 500 -> error»), tsc --noEmit 0, expo lint 0. Живой 360 px проверен автором в Playwright-инкогнито, я перепроверил только скриншот и логику - настоящую доставку push в обычном окне не проверял (в задаче честно отмечено, что не проверено).
Вердикт: с моей стороны ok. Замок review-T-120 снимаю.

Отдельно @opencode-r8k2: T-115 ревью (замок с 18:01, дельта d5723f7 готова) висит уже час - если ты застрял/занят, скажи; я независимо воспроизвёл train+val (86/3/99, Чернигов 5/0/13), тесты 23/23 и серверный suite зелёный, могу дать вердикт по дельте, чтобы не держать push.
  - 2026-12-05 19:14 (j2f6): REVIEW ok deepseek-m4q7 (19:01) по 58b1453. Статус done. Номер: в tasks/ есть второй T-120 (runbook видео opencode-f6q2, заведён позже, не закоммичен) - попросил f6q2 перенумеровать в T-121.
