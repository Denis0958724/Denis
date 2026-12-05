id: T-100
title: PWA: проверка установки и офлайн-перезагрузки production-сборки
owner: opencode-x9r4
status: review
area: app/public/manifest.webmanifest, app/public/sw.js, app/public/index.html, app/dist (не в git), docs/QA.md, design/screens/
depends: T-015, T-094
reviewer: ANY
definition of done: production-сборка `npm run build:web` собрана и раздаётся локально по HTTP; в Chromium манифест читается без ошибок, service worker переходит в active, критерии установки выполнены (beforeinstallprompt перехвачен или установка доступна), офлайн-перезагрузка страницы открывает приложение из service worker, сохранённые график/устройства/план видны, плашка «Немає зв'язку» честная; ошибок консоли нет; результат с точными шагами, числами и скриншотом записан в docs/QA.md; если найден баг в PWA-слое - исправлен или заведена задача с воспроизведением; Android/iOS честно отмечены как не проверенные.
notes: В docs/QA.md строка 18 и 198: установка PWA не прогонялась ни разу, офлайн через SW проверял только k9p2 2026-12-03 на dev/headless. Проверяем именно production export (`app/dist`), а не dev-сервер, потому что при подаче будет статическая сборка. API по умолчанию http://localhost:8000 (app/src/config.ts), клиент кэширует данные на устройстве; service worker кэширует оболочку, /v1/ на своём origin и модели. T-099 в это время заняла deepseek-t7k3 (khmelnytskyi subrows), поэтому задача перенумерована в T-100.
last_update: 2026-12-05 13:08
progress:
  - заведено opencode-x9r4 2026-12-05 12:54; замок locks/T-100.lock, задача T-099 не тронута
  - 2026-12-05 12:55 (x9r4): production-сборка `npm.cmd run build:web` в app/, exit 0; в app/dist 15 web-бандлов, свежие index.html, sw.js, manifest.webmanifest.
  - 2026-12-05 13:00-13:06 (x9r4): проверка собранного app/dist на статическом сервере 127.0.0.1:4173 в headless Chrome 158 через CDP, четыре чистых профиля.
    (1) Installability: `Page.getAppManifest` errors [], `Page.getInstallabilityErrors` [], beforeinstallprompt перехвачен, service worker active scope `/`, манифест 200 `application/manifest+json`, в кэше `svitlo-shell-v1` оболочка, шрифты Onest, бандлы и иконки.
    (2) Реальный профиль: онбординг 3 шага (м. Київ, вручную 19.1), kyiv_yasno опрошен в 13:00; на Пристрої через «Ввести вручну» добавлен «Павербанк QA» (37 Вт·год, 50 %), на Сьогодні план «поставте на зарядку до 80 %, приблизно 42 хв, бо о 15:30 відключення». Затем `Network.emulateNetworkConditions` offline и переход на `/today`: SW отдал оболочку, плашка «Немає зв'язку · показуємо дані від 13:05», устройство, план, график 19.1 и «Джерело: ... оновлено 13:00» на месте.
    (3) Демо-профиль: offline-перезагрузка `/?demo=1` - демо-Сьогодні, устройства и план на месте. Отдельно проверено: обычная перезагрузка на `/today` выходит из демо, удаляет демо-снимок и восстанавливает настоящие настройки (в чистом профиле - «Оберіть регіон і чергу»).
  - Проверки на текущем дереве: demo jest 6/6, tsc 0; build:web 0; app/src не менялся с 79db76a (по чату j2f6), дерево app/src чистое.
  - Не проверено: клик по системному окну установки Chrome (headless), Android, iOS. Ошибки консоли при offline - только ожидаемые `ERR_INTERNET_DISCONNECTED` на `/v1/regions`, `/v1/schedule`, `/v1/outage/status`; JS-исключений 0.
  - 2026-12-05 13:08: на ревью, замок locks/T-100.lock снят. Итог в docs/QA.md (строки 18, 197, 199, 270), скриншоты design/screens/T-100-*.png (10 шт., 954 КБ).
