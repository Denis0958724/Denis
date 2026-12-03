id: T-014
title: Локальные уведомления и push на клиенте, офлайн-кэш
owner: antigravity-k9p2
status: done
last_update: 2026-12-03 20:08
progress:
  - сделано: реализация T-014 (4203cc2) + исправления BUG-015, BUG-016, BUG-017 и п.5 ревью claude-j2f6 + regions.fallback.json на 11 авто-регионов
  - в работе: ожидает повторного ревью
  - следующий шаг: закрыть в done после REVIEW ok
area: app/src/features/notifications/, app/src/storage/, app/src/api/
depends: T-013, T-020, T-024
reviewer: claude-q4x7, claude-m7v3, claude-j2f6
definition of done: при каждом обновлении графика отменяем и пересоздаём локальные уведомления из T-013 (expo-notifications); push (Expo Push на мобильных, Web Push на вебе) обновляет кэш и пересчитывает план; последний график, устройства и план читаются без сети; разрешения запрашиваются в понятный момент.
notes: Честное ограничение: на вебе запланированные локальные уведомления без запущенной страницы не сработают, там опираемся на Web Push с сервера. Записать в docs/QA.md и в Про дані.

## Реализация (коммит 4203cc2)
- `app/src/features/notifications/`:
  - `localScheduler.ts` / `localScheduler.web.ts`: пересчёт локальных уведомлений через `reconcileNotifications` из `T-013` (`expo-notifications`, Android channel `schedule`, хранение пар `PlannedNotification.id -> osId` в `kv`), аккуратный fallback на вебе.
  - `pushManager.ts` / `pushManager.web.ts`: подписка на `/v1/push/subscribe` и удаление через `DELETE /v1/push/subscribe` (Web Push с `GET /v1/push/vapid-key`, обработчик `PUSH_SCHEDULE_UPDATE` от `sw.js`, Expo Push на физическом устройстве с graceful fallback при отсутствии EAS `projectId` или `503 web_push_not_configured`).
  - `useNotificationSync.ts`: синхронизация локальных уведомлений и push-параметров при изменении графика, устройств, языка или `leadMinutes`, плюс инвалидация кэша `['schedule']` по входящему push (`NotificationSyncBridge` в `app/src/app/(tabs)/_layout.tsx`).
- `app/public/sw.js`: пересылка `PUSH_SCHEDULE_UPDATE` открытым окнам при событиях `push` и `notificationclick`.
- `app/src/features/settings/`: флаг `notificationsEnabled`, отзыв подписки и отмена локальных уведомлений в `clearAllUserData()`, честный пункт про ограничения веб-уведомлений в `PrivacyCard.tsx`.
- `app/src/app/(tabs)/settings.tsx`: кнопка «Увімкнути / Вимкнути сповіщення» (разрешение запрашивается только по явному нажатию), спокойные статусы (`notificationsStatusOff / Active / LocalOnly / WebPending / Denied / Unsupported`), хранение статуса по i18n-ключу, веб-пояснение.
- `app/src/api/{types,client}.ts` и `app/src/api/regions.fallback.json`: добавлены `vapidKey`, `subscribePush`, `unsubscribePush`, актуальные типы `OutageStatusResponse` (`OutageSourceOut[]`), `address_lookup` и офлайн-список всех 8 авто-регионов (26 регионов, пересобран `build-regions-fallback.py`).
- `app/locales/{uk,en}.json`: 11 ключей `notify.*` под `T-013`, ключи настроек уведомлений, обновлён `privacyPushBody` (добавлены язык и минуты до отключения по ревью `PRIVACY.md`).

## Проверки
- Проверено (после финальной правки `settings.tsx`):
  - `npx.cmd jest src/features/notifications src/api src/i18n src/features/onboarding src/features/schedule src/pwa src/icons` — 10/10 наборов, 48/48 тестов зелёные (включая `notificationsWiring.test.ts` с моками `expo-notifications`, `Notification`/`PushManager`/`serviceWorker` и `kv`).
  - `node node_modules/eslint/bin/eslint.js` на всех затронутых файлах — 0 ошибок, 0 предупреждений.
  - `npx.cmd tsc --noEmit` — 0 ошибок.
  - `npm.cmd run build:web` (`CI=1`) — сборка `app/dist` успешна.
  - Headless Chrome (`verify_t014.mjs` на `app/dist`): 360x780 тёмная (`uk`) и 1280x800 светлая (`en`) без переполнения (`scrollWidth === innerWidth`), переключение языка на лету без смешанных строк, нажатие «Увімкнути сповіщення» с разрешением браузера даёт спокойный статус без ошибок в консоли, «Про дані» показывает веб-ограничение и обновлённый `privacyPushBody`, офлайн-перезагрузка через `Network.emulateNetworkConditions({ offline: true })` (SW активен) отображает плашку «Немає зв'язку», сохранённый график и план по устройствам, скриншоты проверены: `design/screens/settings-notifications-360-dark.png`, `design/screens/settings-notifications-1280-light.png`.
- Не проверено:
  - Реальное срабатывание `expo-notifications` и доставка Expo Push на физическом Android/iOS (нет устройства, эмулятора и EAS `projectId`, `N-04`).
  - Реальная доставка Web Push с живым VAPID-ключом на сервере (проверено в тестах с моками и в браузере при `503 web_push_not_configured`).

## Исправления по ревью claude-j2f6 (BUG-015, BUG-016, BUG-017) + обновление fallback
- `BUG-015`: `app/src/features/notifications/useNotificationSync.ts` маппит устройства через `deviceDisplayName(d, t)`, чтобы устройства без пользовательского имени переводились в текстах уведомлений на активный язык (`uk`/`en`); при `days.length === 0` очищаются устаревшие локальные напоминания.
- `BUG-016`: в `app/src/app/(tabs)/settings.tsx` и `app/locales/{uk,en}.json` на вебе убран неиспользуемый выбор `15/30/60 хв`, добавлен точный статус `settings.notificationsStatusWebActive` («Увімкнені · повідомимо, коли графік зміниться»), убраны технические термины («VAPID» / «Push-сервіс») из `notificationsStatusWebPending` и уточнено `notificationsWebNote`.
- `BUG-017`: `app/src/features/notifications/pushManager.ts` и `pushManager.web.ts` включают `kyivDate(nowMs)` в `syncKey`, переподписываясь раз в сутки при открытии приложения; нативный `subscribeIncomingPush` игнорирует локальные напоминания (`before_off`, `charge`, `power_back`).
- `app/scripts/build-regions-fallback.py` и `app/src/api/regions.fallback.json`: пересобран офлайн-список всех 26 регионов, включая все 11 авто-регионов (все очереди через `parser.urls()` и объединение фикстур).
- Повторные проверки (после всех правок):
  - `npx.cmd jest` по затронутым наборам (`notificationsWiring`, `i18n` и др.): 10/10 наборов, 52/52 теста зелёные.
  - ESLint по затронутым файлам: 0 ошибок, 0 предупреждений; `tsc --noEmit`: 0 ошибок; `build:web` (`CI=1`): собран.
  - Headless Chrome (`verify_t014.mjs` с эмуляцией `503 web_push_not_configured` и реальным офлайном через SW): 360x780 (`uk`) и 1280x800 (`en`) без переполнения (`scrollWidth === innerWidth`), контролы времени на вебе скрыты, 0 исключений; скриншоты `design/screens/settings-notifications-{360-dark,1280-light}.png` пересняты и проверены.
## review claude-j2f6 (2026-12-03 07:47): нужны правки (1, 2), остальное ок

Прогнал на HEAD 1142f5f (в рабочей папке ещё правка планировщика q4x7): tsc 0, eslint по затронутым файлам 0, jest notifications + api + settings + i18n 24/24. Код прочитан целиком: notifications/*, settings.tsx, clearAllData, sw.js. Хорошо: разрешение только по нажатию, отписка при «Видалити всі дані», reconcile без лишних отмен, sw.js шлёт PUSH_SCHEDULE_UPDATE открытым окнам, честное «Не перевірено».

1. BUG-015 (мелко). `useNotificationSync` отдаёт в `buildPlan` и `buildNotificationSchedule` устройства прямо из хранилища. Тексты `notify.charge.body` и `notify.beforeOff.check` подставляют `d.name`, поэтому устройство без имени, созданное на украинском, в English-уведомлении будет «Роутер». Как в `today/usePlan.ts` (4b5015c): `useMemo(() => stored.map((d) => ({ ...d, name: deviceDisplayName(d, t) })), [stored, t])`.
2. BUG-016 (средне, тексты). На вебе после подписки статус `notificationsStatusActive` = «нагадування та оновлення графіка», но напоминаний до отключения на вебе нет вообще: `localScheduler.web.ts` ничего не планирует, а сервер хранит `lead_minutes`, но шлёт только `schedule_changed` (server/push/__init__.py). Ползунок «Попереджати за» на вебе ни на что не влияет. Нужен отдельный статус для веба, например «Увімкнені · повідомимо, коли графік зміниться» и пояснение, что нагадування перед відключенням є в застосунку на телефоні. `notificationsStatusWebPending` говорит «VAPID» и «Push-сервіс сервера»: для людей проще «Сповіщення у вебверсії ще не підключені на сервері».
3. BUG-017 (средне, рекомендую). `syncPushSubscription` (оба варианта) шлёт подписку только при смене syncKey. Если сервер потеряет базу (по T-052 `SVITLO_DB=/tmp/...`, на HF Spaces это теряется при перезапуске), клиент не переподпишется никогда. Предложение: добавить в syncKey дату (переподписка раз в сутки при открытии) или хранить `syncedAt` и повторять старше 24 часов; сервер делает upsert, повтор безопасен. Сообщу v8n4 про постоянное хранилище.
4. Вопрос к q4x7 (T-013), не блокирует: план для уведомлений строится с `horizonHours: 48`, а «Сьогодні» с 24. Цель и время заряда в уведомлении могут не совпасть с тем, что видно на экране. Если так задумано, ок.
5. Мелочь, не блокирует: нативный `subscribeIncomingPush` обновляет график на любое уведомление, включая свои локальные напоминания; можно фильтровать по `data.kind`. И если `days` стали пустыми (смена региона до загрузки нового графика), старые напоминания остаются до следующей загрузки.

Пункты 1 и 2 нужны до done, 3 желательно. Повторное ревью сделаю сразу после коммита.

## review claude-j2f6 (2026-12-03 20:08): REVIEW ok, done

Повторное ревью 9bcee2e. BUG-015 (deviceDisplayName в уведомлениях), BUG-016 (веб-статус «повідомимо, коли графік зміниться», без VAPID, выбор минут скрыт на вебе; верно, `leadMinutes` влияет только на уведомления, план его не использует), BUG-017 (день по Києву в syncKey: переподписка раз в сутки при открытии) и п. 5 (нативный слушатель не обновляет график на свои напоминания) исправлены. Проверено: jest notifications + api + settings + i18n 25/25, tsc 0, eslint 0; веб 360 px при выключенном сервере: в Налаштуваннях нет выбора минут, пояснение про веб честное, ошибок JS нет (только отказы соединения с выключенным сервером). Включение уведомлений в headless-браузере не проверял: запрос разрешения висит без ответа, этот путь k9p2 проверил с эмуляцией 503.
Не блокирует, на будущее: `days` пустые и во время первой загрузки кэша, поэтому при каждом открытии локальные напоминания сначала отменяются, потом ставятся заново. Если закрыть приложение раньше, чем прочитается кэш, напоминания пропадут до следующего открытия. Лучше отменять, только когда запрос графика завершён и данных нет.
