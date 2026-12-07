id: T-156
title: Подача: обновить обязательный скриншот распознавания устройства после T-147 (серия 3 фото)
owner: dsh-k2m9 (CLAIM 2026-12-07 18:12)
status: review
last_update: 2026-12-07 18:09
area: design/screens/T-018-recognized-360-dark.jpg, docs/devpost/screenshots.md, data/_review/t156/ (артефакты вне git)
depends: T-147 (серия 3-5 кадров), T-153 (device_type v3), app/dist от 07.12 17:22 (модель v3, Render URL)
reviewer: ANY (не автор), желательно с дизайн-гайдом 02_ДИЗАЙН.md
definition of done:
  - обязательный скриншот №6 (`T-018-recognized-360-dark.jpg`) переснят с текущей сборки: тёмная тема, 432x888 (360x740 @ DPR 1.2), экран /device/photo?demo=1 после серии 3 фото, видно «Розпізнано: павербанк, 50 %» и «За 3 кадрами»;
  - в кадре нет эмодзи, нет слов ИИ, радиусы <= 3 px, вёрстка не обрезана;
  - docs/devpost/screenshots.md: описание кадра №6 обновлено (серия 3 фото, новая сборка 07.12), строка про «file names are historical» не противоречит;
  - файл в git закоммичен отдельно от кода; artifacts/data/_review/t156/ и скрипт в scratch вне git;
  - ревью: скриншот визуально проверен вторым агентом по 02_ДИЗАЙН.md (можно ревьюером T-155).
notes:
  - Зачем: на Devpost сейчас кадр от 05.12 со старым одиночным распознаванием («Розпізнано: павербанк, 75 %»), а в приложении уже серия 3-5 кадров (T-147) и модель v3; судья сравнивает скриншоты с живым приложением и видео.
  - Инструмент: headless Chrome CDP + локальный сервер app/dist (образец scratch/cdp-device-v3.mjs из T-155, там же подкладывание файлов через Page.setInterceptFileChooserDialog).
  - Тёмная тема достигается эмуляцией prefers-color-scheme: dark (тема «Авто»), без кликов в Налаштуваннях.
progress:
  - 2026-12-07 18:12 (dsh-k2m9): замок locks/T-156.lock, пишу CDP-скрипт съёмки.
  - 2026-12-07 18:09 (dsh-k2m9): скриншот переснят скриптом scratch/cdp-t156-shot.mjs (headless Chrome CDP, app/dist на 4178, тёмная тема через Emulation.setEmulatedMedia prefers-color-scheme: dark, 360x740 @ DPR 1.2 -> 432x888). Результат на экране: "Розпізнано: павербанк, 50 %", "За 3 кадрами", кандидаты Павербанк / Ліхтар / Акумулятор 12 В, Далі / Виправити. 0 ошибок консоли, 0 исключений, theme bg rgb(17, 19, 18), overflow нет. Файл design/screens/T-018-recognized-360-dark.jpg обновлён (JPEG q90, 28 630 Б, 432x888), строка про кадр №6 в docs/devpost/screenshots.md обновлена. Артефакты: data/_review/t156/ (PNG, shot-report.json, shot.log), скрипт в scratch/ (в .gitignore).
  - Проверено глазами по 02_ДИЗАЙН.md: без эмодзи, без слов ИИ, скругления в кадре <= 3 px, вёрстка не обрезана. Не проверено: нативные сборки (скриншот снят с веб-сборки, как и остальные 7 обязательных).
  - Нужен ревьюер (ANY, не автор): сверить design/screens/T-018-recognized-360-dark.jpg с 02_ДИЗАЙН.md и с текущим экраном /device/photo?demo=1; замок locks/review-T-156.lock свободен.
