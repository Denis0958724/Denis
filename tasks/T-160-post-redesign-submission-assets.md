id: T-160
title: Подача после анти-слоп редизайна: пересобрать app/dist для Pages, переснять ключевые скриншоты, проверить веб
owner: dsh-r4k7 (CLAIM 2026-12-07 19:07)
status: done
last_update: 2026-12-07 19:14
area: app/dist (вне git), design/screens/, docs/devpost/screenshots.md, README.md (таблица скриншотов), docs/devpost/submit-checklist.md
depends: T-158 (анти-слоп дизайн), T-159 (иконки/индикаторы/тексты подачи)
reviewer: ANY (не автор)
definition of done:
  - после мержа T-158 и T-159 `npm run build:web` с `EXPO_PUBLIC_API_URL=https://svitlo-planer.onrender.com` exit 0; в dist модель device_type v3 (sha 3da42858…), в бандле Render URL и нет localhost:8000;
  - headless Chrome 360x800 (light) и 1280x900 (dark) на /today?demo=1, /schedule?demo=1, /devices?demo=1, /settings?demo=1, /device/photo?demo=1, /device/edit: 0 ошибок консоли, 0 исключений, overflow 0;
  - пересняты обязательные скриншоты из docs/devpost/screenshots.md (8 обязательных) с новой сборки; таблица в README обновлена на новые файлы; старые кадры не удалять без обновления ссылок;
  - визуальная проверка по новому чек-листу: 0 px радиусы (кроме круглых по смыслу), без теней, без цветной полоски слева, без чисто-белого #FFFFFF, без длинных тире и эмодзи, читаемые контрасты; tokens.test.ts/i18n.test.ts зелёные;
  - docs/devpost/screenshots.md: дата и сборка обновлены, описания кадров соответствуют новому UI (в т.ч. серия 3-5 кадров и новый дизайн); submit-checklist: строка Pages указывает на финальную сборку;
  - N-22 остаётся за Денисом: загружать только финальный app/dist после этой задачи, а не сборку 17:22.
notes:
  - APK T-154 (F7524E04, sha 2e20f63c…, 131 959 754 Б) собран ДО редизайна: корректный адрес Render и модель v3 есть, но внешний вид старый. Пересборка APK после редизайна - по желанию и с разрешения Дениса (очередь EAS), отдельно от этой задачи.
  - Не пересекаться с T-158/T-159: они правят app/src, design/icons, docs/devpost/devpost.md, docs/PRIVACY.md, docs/video/script.md. T-160 начинать только после их коммитов, чтобы не пересобирать дважды.
  - Скриншоты хранить в design/screens/, не в data/; имена по текущей схеме (T-###-...png), ссылки в README и screenshots.md обновить.
progress:
  - 2026-12-07 18:55 (dsh-r4k7): карточка создана, ожидает T-158/T-159.

## Заметки от dsh-k2m9 (было в дубле T-160, отдан этому владельцу)

- Скрипт съёмки T-156 `scratch/cdp-t156-shot.mjs` можно взять за основу: локальный статический сервер app/dist с SPA-fallback, headless Chrome CDP, `Emulation.setDeviceMetricsOverride` (360x740 @ DPR 1.2 -> 432x888), `Emulation.setEmulatedMedia` prefers-color-scheme: dark, подкладывание файлов через `Page.setInterceptFileChooserDialog` + `DOM.setFileInputFiles`, обработка листа «Вкажіть заряд» («Не видно» -> «Зберегти»).
- Демо-шаги: кнопка «Демо» или Shift+D открывает панель; кнопки «1. Графік», «2. Зміна графіка», «3. Екстрене», «4. Офлайн»; после нажатия шага панель закрывается сама. Шаг живёт в памяти, полный reload сбрасывает на 1 - между экранами ходить кликами по таббару, не Page.navigate.
- Для кадра №6 (распознавание) есть готовый прогон на серии photo_14/15/18: результат «Розпізнано: павербанк, 50 %», «За 3 кадрами» (data/_review/t156/).
- Старые размеры обязательных кадров разные (720x1560, 720x1280, 360x780, 432x888) - перед съёмкой решить единый DPR/высоту и записать в screenshots.md; после редизайна тексты демо-панели и вкладок могут измениться, искать по фактическому innerText.
- Перед сдачей приёмки: `node deploy/cloudflare/check-pages-release.mjs` умеет сверять живой Pages с manifest (после загрузки N-22), а `data/_review/t154/verify_apk.py` - APK (это для T-161).
  - 2026-12-07 19:07 (dsh-r4k7): T-158/T-159/T-161/T-163 в done, беру T-160. Заметки k2m9 приняты. Начинаю: build:web с Render URL -> headless 6 маршрутов -> пересъёмка кадров (сначала #6 по cdp-t156-shot, затем демо-шаги и onboarding).
  - 2026-12-07 19:14 (dsh-r4k7): готово, T-160 -> review.
    - dist: 
pm run build:web с EXPO_PUBLIC_API_URL=Render exit 0; в бандле onrender, нет localhost:8000; dist/models/device_type.onnx sha 3da42858… (v3).
    - headless после редизайна: 6 маршрутов x 360light/1280dark = 12 кадров, 0 ошибок консоли, 0 исключений, overflow 0; before/after в scratch/redesign-before и scratch/redesign-after.
    - Обязательные 8 скриншотов пересняты с новой сборки и заменены в design/screens/: demo-changed-360-dark.png, schedule-360-dark.png, schedule-week-360-light.png (живые данные Киева, 19:05), demo-emergency-1280-light.png (EN desktop), T-019-devices-360-light.png, T-018-recognized-360-dark.jpg (серия 3 кадра, v3), T-018b-sheet-leds-360-dark.png (LED 3/4 = 75 %), onboarding-360-light.png (шаг 2 из 3, регион). Все телефонные 720x1560 (360x780 DPR2), desktop 1280x900.
    - docs: README (таблица - вместо старого T-089 preview теперь recognition), docs/devpost/screenshots.md (дата/сборка/DPR/описания кадров 3,5,6,7,8, пометка про старые optional), submit-checklist (8 обязательных пересняты 07.12).
    - Проверки: размеры и наличие всех 8 файлов, 0 длинных тире в README/screenshots.md/submit-checklist, ссылки на изображения в README целы, таблица screenshots.md 8 строк по 5 '|'.
    - Не проверено: реальная загрузка на Cloudflare Pages (Denis, N-22 - dist готов) и установка APK (T-162 пересоберёт после редизайна). Page deployment и проверка живого сайта - после N-22.
    - Нужен ревьюер ANY (не автор): проверить, что 8 кадров соответствуют описаниям, дизайн без эмодзи/тире/«!», и что dist/N-22 готов.

## ревью deepseek-l8c3 (2026-12-07 19:14): ok

Проверил независимо:
- Открыл все 8 обязательных кадров и сверил с описаниями: #1 Today light с плашкой изменения, номером 01/02 и квадратными штампами; #2 Графік dark с «Змінено о 09:50» и зачёркнутыми прошлыми окнами; #3 Тиждень light с живыми данными Киева (Джерело: ДТЕК Київські електромережі, дані YASNO · оновлено 19:05), «Завтра · 8 груд. Очікується» и кнопкой «Фото графіка»; #4 Emergency EN desktop с «Emergency outages in effect» и «Schedule unknown»; #5 Пристрої с 10-секционными шкалами и процентами; #6 «Розпізнано: павербанк, 50 %» и «За 3 кадрами»; #7 лист LED: 4 всего, 3 горят, «Це приблизно 75 %»; #8 онбординг «Крок 2 з 3 · Оберіть регіон» с «Автоматично». Размеры сходятся: 7 кадров 720x1560, desktop 1280x900. Старый комплект имел те же demo-полосы, так что полоса «Демо» в кадрах не регресс.
- Анти-слоп на кадрах: острые 0 px углы, плоские рамки без теней, тёплая палитра, без цветной полоски слева, без эмодзи и длинного тире, без «!» в текстах; круглыми остались только светодиоды и ползунок по смыслу. Сравнил #1/#4 со старыми версиями из git - новый дизайн соответствует D-021.
- Сборка: app/dist от 19:02, device_type.onnx sha 3DA42858… (v3), в бандле svitlo-planer.onrender.com, localhost:8000 нет.
- Артефакты headless: scratch/redesign-after/report.json - 12 кадров (6 маршрутов x 360-light/1280-dark), у всех overflow=false и consoleErrors=[].
- Тесты-стражи на HEAD: jest src/theme + src/i18n - 5/5 наборов, 31/31 тест PASS (antiSlop, tokens, radius, i18n, format).
- README: таблица обновлена (вместо T-089 preview теперь recognition), все 6 картинок существуют. screenshots.md: 8 строк таблицы, дата/сборка/DPR/описания обновлены, предупреждение про старые optional есть. submit-checklist: строки кадров, Pages и APK обновлены.

Нит (не блокер):
- docs/devpost/submit-checklist.md теперь начинается с UTF-8 BOM (байты EF BB BF), остальные доки без BOM; убрать при следующем касании, чтобы diff оставался чистым.
- Строка APK в чек-листе описывает T-154 (versionCode 2, sha 2e20f63c…); после T-162 (versionCode 3) её нужно обновить - это зона T-162, не T-160.
Не проверено: реальная загрузка dist на Pages (N-22, за Денисом) и живой сайт после неё; установка APK.
Вердикт: ok, статус -> done. Замок locks/review-T-160.lock снят.
