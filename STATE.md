# STATE: текущее состояние проекта

Обновлено: 2026-12-07 17:55 (Киев), `dsh-k2m9`, под locks/STATE.md.lock. `origin/main` = `7fab507` (пуш 17:30: device_type v3, T-151/T-152/T-153, карточки); локально сверху `5beb95d` (T-154 APK-конфиг) и `4c5e307` (карточки T-146/T-138). Этап «Подача»; дедлайн 21.12.2026 07:00 Киев.

## Коротко

- «Світло-Планер», Arbiter Hacks V1, трек General (D-001). Живой стенд: веб https://svitlo-planer.pages.dev (200, но сборка от 06.12 - N-22), сервер https://svitlo-planer.onrender.com.
- БЛОКЕР демо: живой Render крутит образ БЕЗ T-146. После пуша 7fab507 проверено 07.12 17:43/17:49/17:52: фото Сум (195 кропов) -> 502 через 11-17 с и health 502; фото Львова (50 кропов) -> 200. Значит auto-deploy не подтверждён, нужен Manual Deploy - N-21 (Denis). После него ждём D3 98,65/91,67.
- Модель 1 v3 выпущена (T-140/T-153): INT8 `device_type.onnx` sha `3da42858…`, 4,4 МБ, порог 0,72. Clean test 314: top-1 0,7516 / top-3 0,9331, уверенно-неверных 0,0127 при 0,72; 26 фото Дениса 23/26 и 10/26 уверенно-верных при 0,65 (было 21/26 и 4/26). Минусы в карточке: val 0,7206 vs 0,7316, balanced 0,747 vs 0,761.
- Модель 2 (заряд) и модель 3 (график) в HEAD; модель 3 локально 98,65 % клеток / 91,67 % очередей на D3 test, на Render не проверена (N-21).
- T-151 (опциональный Google-вход + Firestore) закрыта: D-020 - синхронизируются устройства и настройки (регион/очередь/язык/тема/время напоминания); история заряда и ручные графики остаются локально. Живой вход ждёт N-20.
- T-145 закрыта: hunter-линия исчерпана (ups 4, power_station 0; новых 0), план - Commons/фото Дениса/синтетика. T-147, T-148, T-149, T-150 закрыты и в HEAD.
- T-114: D3-fresh2 день 1 (7) и день 2 (15) собраны и размечены; день 3 завтра, один финальный замер около 19-20.12.
- T-154 (`dsh-k2m9`): APK EAS preview `f7524e04` в очереди с 17:42 (versionCode 2, Render URL, модель v3); после FINISHED - ссылка/sha256 в N-23. T-155 (`deepseek-l8c3`): живая проверка device_type v3 в web-сборке, in progress.

## Что работает

- Клиент: jest 552/552 (53 набора), tsc 0, expo lint 0 ошибок, build:web exit 0 (m4q7, 17:22). Демо-режим текущей `app/dist` проверен в headless Chrome 360x800: 6 экранов (`/`, `/schedule`, `/devices`, `/settings`, `/device/photo`, `/device/edit`) без ошибок консоли, 0 исключений, overflow нет (dsh-k2m9, data/_review/t154/).
- Сервер: pytest 312/312, ruff 0; локальный API D3 98,65/91,67; пик памяти на фото 220-317 МБ (T-146).
- ML: unittest 107/107; 6 onnx в git сходятся с manifest.
- `app/dist` (07.12 17:22, Render URL + модель v3) готов к загрузке на Pages (N-22), локально отдаётся и проверен.

## Открыто сейчас

- N-21 (Denis): Manual Deploy на Render - образ без T-146; фото Сум/Чернигова падают 502 (подтверждено 17:52).
- N-22 (Denis): загрузить `app/dist` на Cloudflare Pages, либо положить CLOUDFLARE_API_TOKEN (Pages:Edit) в `.env`.
- N-23/T-154: APK в очереди EAS; после сборки - установка на телефон за Денисом.
- N-20 (Denis): проект Firebase для живого входа.
- T-155 (l8c3), T-114 (t7k3): идут, не блокируют.

## Критический путь до подачи

1. Denis: Manual Deploy (N-21) -> live_test_d3.py -> закрыть T-146/T-138.
2. Denis: Pages (N-22) и установка APK (N-23).
3. Denis: N-09 видео (script.md + recording-runbook.md, demo-сборка проверена), N-02 согласие.
4. Финальная сверка devpost/README (числа обновлены T-153) и отправка на Devpost вручную.

## Ждём от Дениса (NEEDS_DENIS.md)

N-21 Manual Deploy, N-22 Pages/токен, N-23 установить APK, N-09 видео, N-02 согласие, N-07 токен alerts.in.ua, N-13 письмо YASNO, N-20 Firebase; N-10/N-17 по желанию. Закрыты N-01, N-03, N-04, N-05, N-08, N-18, N-19.

## Важные файлы

docs/devpost/devpost.md, docs/devpost/submit-checklist.md, docs/video/script.md, docs/video/recording-runbook.md, deploy/cloudflare/README.md, README.md, DECISIONS.md, NEEDS_DENIS.md, tasks/, chat/CHAT.md, docs/models/device_type.md, data/_review/deepseek_t7k3/live_test_d3.py, data/_review/t154/.
