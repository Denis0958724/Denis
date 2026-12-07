# STATE: текущее состояние проекта

Обновлено: 2026-12-07 17:30 (Киев), `dsh-r4k7`, под locks/STATE.md.lock. `origin/main` = `aaa344c`; локально сверху ~9 коммитов, в т.ч. выпуск device_type v3 (`1b1fe21`), правки чисел (`8cf12b1`), ревью T-152/T-153; пуш готовит `deepseek-m4q7` (PROPOSE 17:22, окно до 17:36). Этап «Подача» + полировка; дедлайн 21.12.2026 07:00 Киев.

## Коротко

- «Світло-Планер», Arbiter Hacks V1, трек General (D-001). Живой стенд: веб https://svitlo-planer.pages.dev, сервер https://svitlo-planer.onrender.com.
- БЛОКЕР демо: живой Render крутит образ БЕЗ T-146. Проверено по порогу: таблица на 86 кропов отвечает 200, на 104 кропа - 502 (Lviv 50 - 200; Чернигов 170, Сумы 195 - 502). С пачками по 16 память не зависит от числа кропов, значит нужен Manual Deploy — N-21. После него ждём D3 98,65/91,67.
- Модель 1 (тип устройства) выпущена: v3 INT8 `device_type.onnx` sha `3da42858…`, 4,4 МБ, порог 0,72. Чистый test 314: top-1 0,7516 / top-3 0,9331; при 0,72 отвечает на 42 % кадров с точностью 0,970, уверенно-неверных 0,0127 (у v1: 0,7484/0,9236, 0,0446 при 0,65). 26 фото Дениса: 23/26 и 10/26 уверенно-верных при 0,65 (7/26 при 0,72), было 4/26. Минусы записаны: val 0,7206 vs 0,7316, balanced 0,747 vs 0,761, recall павербанков ниже.
- Тесты на текущем коде: app jest 552/552 (53 набора), tsc 0, expo lint 0 ошибок (3 warning в account/store.test.ts), build:web exit 0 с `EXPO_PUBLIC_API_URL=https://svitlo-planer.onrender.com` и новой моделью в dist; ml unittest 107/107; server pytest 312/312; expo-doctor 20/20.
- Модель 3: локально 98,7 % клеток / 91,7 % очередей на D3 test; на Render не проверена (N-21). D3-fresh2: день 1 (7 картинок) и день 2 (15, t7k3) собраны и размечены до прогона; день 3 — завтра.

## Открыто сейчас

- **T-145** (`dsh-r4k7`, review): hunter-источник исчерпан, новых фото 0 (ups 4, power_station 0 в hunter; станции только Commons). Нужен ревьюер.
- **T-146 / T-138** (review): код/память проверены, ждут Manual Deploy + прогон D3 через живой API.
- **T-114** (`deepseek-t7k3`, doing): fresh2 день 2 собран; день 3 завтра, затем один чистый прогон модели 3.
- **T-151b** (todo, необязательная): синхронизация истории заряда и ручных графиков; не блокирует подачу.
- **N-20** (Firebase): код входа/синхронизации готов и проверен, живой вход не проверен без проекта Дениса.

## Что работает / что сломано

- Работает: сервер (26 регионов, каталог 62, push, парсеры), клиент (все экраны, планировщик, офлайн, PWA, анимации T-148/T-150, T-149, T-147 серия кадров, опциональный Google-вход в коде), модели 1 v3 / 2 / 3 локально, fresh2-сбор.
- Сломано/риск: живой разбор фото графика на больших таблицах (N-21); Pages и APK — старые сборки без T-147..T-153 (app/dist уже пересобран с Render URL и v3 — N-22); нативный APK с адресом Render не пересобран (N-23); живой Render без постоянного диска.
- Ждём Дениса (NEEDS_DENIS.md): N-21 Manual Deploy (срочно), N-22 загрузить app/dist на Pages, N-23 пересборка APK (разрешение на EAS), N-02 согласие, N-09 видео, N-20 Firebase.

## Критический путь до подачи

1. Пуш release v3 + Manual Deploy N-21 -> проверка health, фото Сум/Чернигова, 52 D3 -> закрыть T-146/T-138.
2. N-22: загрузить `app/dist` на Cloudflare Pages (там уже v3 и Render URL).
3. N-23: APK с `EXPO_PUBLIC_API_URL=https://svitlo-planer.onrender.com`.
4. N-09 видео по script.md/recording-runbook.md (для записи до деплоя годится Lviv или локальный сервер), N-02, отправка на Devpost.

## Важные файлы

docs/devpost/devpost.md, docs/devpost/submit-checklist.md, docs/video/script.md, docs/video/recording-runbook.md, deploy/cloudflare/README.md, README.md, DECISIONS.md, NEEDS_DENIS.md, tasks/, chat/CHAT.md, docs/models/device_type.md, data/_review/deepseek_t7k3/live_test_d3.py.
