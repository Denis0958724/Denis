# STATE: текущее состояние проекта

Обновлено: 2026-12-07 18:47 (Киев), `dsh-k2m9`, под locks/STATE.md.lock. `origin/main` = `5da36d0` (пуш 18:45: T-157 и STATE); локально поверх 1 docs-коммит `4da0ac5` (T-154 APK + submit-checklist), не в origin. Этап «Подача»; дедлайн 21.12.2026 07:00 Киев.

## Коротко

- «Світло-Планер», Arbiter Hacks V1, трек General (D-001). Живой стенд: веб https://svitlo-planer.pages.dev (200, но сборка от 06.12 - N-22), сервер https://svitlo-planer.onrender.com.
- БЛОКЕР демо: живой Render, скорее всего, всё ещё без T-146. Проверено 07.12 17:36-18:00: Lviv (50 кропов) - 200 дважды, 104 кропа - 200, 132 кропа - 502 через 9 с, полный Чернигов (170) - 502 через 15 с; после падения health 502 и рестарт. Отдельно `/v1/infer/device` на лёгком фото 800x600 проверен 18:20: 200 за 1,6 с, health до и после 200 - это был не второй баг, а следствие уже упавшего процесса. Локально пик при batch16 не зависит от кропов (205-221 МБ), поэтому это не объясняется одним T-146; auto-deploy после 7fab507 не подтверждён. Нужны N-21 (Manual Deploy) и N-24 (Denis смотрит Render Events/Logs). После деплоя ждём D3 98,65/91,67.
- Модель 1 v3 выпущена (T-140/T-153): INT8 `device_type.onnx` sha `3da42858…`, 4,4 МБ, порог 0,72. Clean test 314: top-1 0,7516 / top-3 0,9331; при 0,72 точность 0,970 на 42 % кадров, уверенно-неверных 0,0127; 26 фото Дениса 23/26 и 10/26 уверенно-верных при 0,65 (было 21/26 и 4/26). Минусы в карточке: val 0,7206 vs 0,7316, balanced 0,747 vs 0,761.
- Модель 3 (график) локально 98,65 % клеток / 91,67 % очередей на D3 test; на Render не проверена (N-21). Модель 2 (заряд) в HEAD.
- T-151 закрыта (D-020: устройства + настройки; история заряда и ручные графики локально; живой вход ждёт N-20). T-145 закрыта (hunter исчерпан: ups 4, power_station 0). T-155 (v3 в веб-сборке), T-156 (скриншот распознавания), T-157 (аудит подачных документов) закрыты.
- T-114 (`deepseek-t7k3`): fresh2 день 1 (7) и день 2 (15) собраны и размечены; день 3 завтра, финальный замер около 19-20.12.
- T-154 (`dsh-k2m9`): **APK собран** EAS preview `f7524e04` (FINISHED 18:44; versionCode 2, Render URL, модель v3), артефакт https://expo.dev/artifacts/eas/9kwW0N0sf57ht6lQdrYR7gB45eqxea9L8kwVyN5rgfk.apk , 125,8 МиБ, sha256 `2e20f63c…`, локально data/apk/svitlo-planer-preview-v2.apk. Внутри: bundle с Render URL и v3, localhost нет. N-23 обновлён; карточка в review у antigravity-c5r1. Установка на телефон - за Денисом.

## Что работает

- Клиент: jest 552/552 (53 набора), tsc 0, expo lint 0 ошибок, build:web exit 0; демо-сборка `app/dist` (17:22, Render URL + v3) проверена в headless Chrome на 6 экранах без ошибок консоли и overflow (dsh-k2m9, data/_review/t154/).
- Сервер: pytest 312/312; локальный API D3 98,65/91,67; пик памяти 220-317 МБ (T-146), но живой Render падает на больших таблицах (см. выше).
- ML: unittest 107/107; ONNX в git сходятся с manifest; модель 1 v3 независимо перемерена dsh-r4k7.
- `app/dist` готов к загрузке на Pages (N-22); деплой из CLI невозможен - wrangler не авторизован, токена нет. Приёмка после загрузки: `node deploy/cloudflare/check-pages-release.mjs` (сверяет реестр в живом бандле и байты `/models/device_type.onnx` с `ml/models/manifest.json`; на 18:45 живой сайт ещё отдаёт старую cf99a22a).
- Публичный репозиторий `5f2f45f` проверен свежим shallow clone: `npm ci` + `npm run build:web` (Render URL) собираются, dist с моделью 3da42858; собранные чанки совпали с прод-сборкой.

## Открыто сейчас

- N-21 + N-24 (Denis): Manual Deploy latest (5f2f45f) и/или присылка Render Events/Logs - без этого T-146/T-138 не закрыть.
- N-22 (Denis): загрузить `app/dist` на Cloudflare Pages, либо положить CLOUDFLARE_API_TOKEN (Pages:Edit) в `.env`.
- N-23/T-154: APK собран и проверен (ссылка/sha256 в N-23), ревью T-154 у c5r1; установка на телефон за Денисом.
- N-20 (Denis): проект Firebase для живого входа.
- T-114 (t7k3): день 3 fresh2 завтра; не блокирует.

## Критический путь до подачи

1. Denis: N-21 Manual Deploy -> live_test_d3.py -> закрыть T-146/T-138.
2. Denis: Pages (N-22) и установка APK (N-23).
3. Denis: N-09 видео (script.md + recording-runbook.md; для фото использовать локальный сервер или Lviv), N-02 согласие.
4. Финальная сверка devpost/README (числа обновлены T-153, ссылки абсолютные) и отправка на Devpost вручную.

## Ждём от Дениса (NEEDS_DENIS.md)

N-21 Manual Deploy, N-24 Render Events/Logs, N-22 Pages/токен, N-23 установить APK, N-09 видео, N-02 согласие, N-07 токен alerts.in.ua, N-13 письмо YASNO, N-20 Firebase; N-10/N-17 по желанию. Закрыты N-01, N-03, N-04, N-05, N-08, N-18, N-19.

## Важные файлы

docs/devpost/devpost.md, docs/devpost/submit-checklist.md, docs/video/script.md, docs/video/recording-runbook.md, deploy/cloudflare/README.md, deploy/cloudflare/check-pages-release.mjs, README.md, DECISIONS.md, NEEDS_DENIS.md, tasks/, chat/CHAT.md, docs/models/device_type.md, data/_review/deepseek_t7k3/live_test_d3.py, data/_review/t154/, data/_review/t155/.
