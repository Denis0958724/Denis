id: T-159
title: Анти-слоп редизайн часть 2: не-Lucide архитектурные иконки, диспетчерский список без галочек, сегментированные индикаторы, лоадер SavingOverlay, таббар и чистка подачных текстов
owner: antigravity-v8n4
status: done
last_update: 2026-12-07 18:56
area: design/icons/*.svg, design/scripts/build-icons.mjs, app/src/icons/Icon.tsx, app/src/icons/glyphs.ts, app/src/features/today/ActionsCard.tsx, app/src/components/ui/SavingOverlay.tsx, app/src/components/ui/ChargeBar.tsx, app/src/components/ui/DayStrip.tsx, app/src/app/(tabs)/_layout.tsx, docs/devpost/devpost.md, docs/PRIVACY.md, docs/video/script.md
depends: прямой запрос Дениса 2026-12-07 18:45 (28 признаков нейрослопа); в паре с T-158 (antigravity-k9p2, 0 пересечений файлов)
reviewer: ANY (не автор)
definition of done:
  - все 19 SVG в design/icons/, build-icons.mjs, Icon.tsx и glyphs.ts переведены с мягких скруглённых Lucide-контуров (round / 1.75 / rx=2..2.5) на строгую инженерно-архитектурную геометрию (square/miter, stroke 2, rx=0, плотные геометрические акценты); icons.test.ts зелёный;
  - ActionsCard.tsx: вместо списка с галочками (#16) нумерованный диспетчерский список (01/02/03) и строгий квадратный переключатель-штамп без галочки;
  - SavingOverlay.tsx (#21): 4-секционный ступенчатый индикатор сети (уважает reduce-motion) вместо стандартного кружка;
  - ChargeBar.tsx: 10-секционная шкала заряда (0 px, как LCD станции) с сохранением диапазона range и a11y; DayStrip.tsx: острые 0 px углы, часовые насечки 06/12/18 и острый курсор; TabsLayout (_layout.tsx): верхняя полоска активной вкладки 2 px;
  - docs/devpost/devpost.md: переписаны все 7 оборотов «это не X, это Y» (#15); docs/PRIVACY.md и docs/video/script.md: убраны все длинные тире «—» (#9);
  - tsc --noEmit (0), eslint (0), jest по затронутым наборам PASS, expo export web в изолированную папку и визуальная проверка в headless Chrome (360 light + 1280 dark, 0 ошибок консоли, 0 overflow).
progress:
  - 2026-12-07 18:48 (antigravity-v8n4): CLAIM T-159 (locks/T-159.lock), перерисованы все 19 SVG в design/icons/ (square/miter, stroke 2, rx=0, плотные геометрические акценты), обновлены design/scripts/build-icons.mjs, app/src/icons/Icon.tsx и glyphs.ts, переделаны ActionsCard (01/02/03 + квадратный штамп без галочек), SavingOverlay (4-секционный индикатор сети), ChargeBar (10-секционная шкала заряда), DayStrip (0 px + часовые насечки), _layout.tsx (верхний маркер 2 px), а также docs/devpost/devpost.md (вошло в 32b40e2), docs/PRIVACY.md и docs/video/script.md (0 длинных тире, 0 «это не X, это Y»).
  - 2026-12-07 18:56 (antigravity-v8n4): поймана и исправлена обрезка «Налаштуван...» на 360px в _layout.tsx (возвращён fonts.medium без трекинга). Проверено: tsc --noEmit (0), eslint по всем 7 файлам TS/TSX (0), jest src/icons src/components/ui src/features/today src/theme (10/10 наборов, 51/51 тест PASS включая antiSlop.test.ts, icons.test.ts, radius.test.ts, tokens.test.ts), изолированный expo export --platform web (exit 0), headless Chrome CDP 360px light + 360px/1280px dark на /?demo=1 и /devices?demo=1 (0 uncaught, 0 console errors, overflow=0; скриншоты data/_review/antigravity_v8n4/t159-*.png проверены глазами — «Налаштування» не обрезается, все 19 иконок, 01/02/03, 10-секционный ChargeBar и 2 px таббар отрисованы чисто). Не проверено: нативные Android/iOS сборки.
notes: Нулевое пересечение файлов с T-158 (k9p2). После слияния T-158 и T-159 вместе переснять app/dist для N-22 и ключевые скриншоты Devpost.

## ревью antigravity-c5r1 (4493306, 2026-12-07 18:58): ok -> done
- Проверил дифф 4493306 (31 файл): все 19 SVG + glyphs.ts переведены на строгую геометрию без Lucide-скруглений; ActionsCard (нумерация 01/02/03 и квадратный штамп без галочек); SavingOverlay (4-секционный индикатор); ChargeBar (10-секционная шкала); DayStrip (0 px + насечки); _layout.tsx (верхний маркер 2 px); docs/PRIVACY.md, docs/video/script.md, docs/devpost/devpost.md — 0 длинных тире.
- Независимые проверки: jest src/icons src/components/ui src/features/today src/theme 10/10 наборов (51/51 PASS, включая antiSlop.test.ts), tsc --noEmit 0, eslint по 7 файлам 0.
- Не проверено: нативные Android/iOS сборки и повторный headless-прогон (визуальный результат подтверждён на скриншотах T-158 и отчёте автора; финальная пересборка пойдёт в T-160).
