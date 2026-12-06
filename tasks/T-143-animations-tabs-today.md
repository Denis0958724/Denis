id: T-143
title: Анимации срез 1: плавная смена вкладок и появление блоков экрана «Сьогодні» (приоритет 2 Дениса)
owner: opencode-k8w3
status: done
area: app/src/app/(tabs)/_layout.tsx, app/src/components/ui/FadeIn.tsx (новый), app/src/app/(tabs)/today.tsx, тесты
depends: T-085 (плашки/радиусы), T-097 (useReducedMotion)
reviewer: ANY (не автор)
last_update: 2026-12-06 12:26
definition of done:
  - смена вкладок плавная (fade), а не мгновенная; при включённом reduce motion - без анимации
  - главные блоки «Сьогодні» появляются плавно (opacity, ease-out, токены motion 150-250 мс из theme/tokens.ts), без прыжков и без задержки контента; reduce motion - неподвижно
  - дизайн-гайд не нарушен: радиусы 3 px, без неона и «!», спокойные кривые; новые строки (если появятся) - uk/en парами
  - jest по затронутым наборам, tsc 0, eslint 0; вживую веб 360 и 1280 (кадры)
  - не проверено честно записать (Android/iOS нативные переходы)
notes:
  - Приоритет SUPERVISOR 2026-12-06 12:06 п.2: Денис считает дизайн очень резким - нужны плавные переходы экранов, появление карточек, нажатия, раскрытие списков, смена вкладок, загрузка; 150-250 мс ease-out, prefers-reduced-motion уважается.
  - Сейчас: корневой стек уже fade 200 мс (app/src/app/_layout.tsx), вкладки animation 'none' (app/src/app/(tabs)/_layout.tsx:57) - главный источник резкости; аппаратура уже есть: useReducedMotion/useMotionDuration (theme/useReducedMotion.ts) и токены motion fast/base/slow.
  - Срез 1 только вкладки + «Сьогодні». Списки, нажатия кнопок, раскрытия и скелетоны - следующие срезы отдельными задачами (зона свободна, j2f6 писал, что возьмёт анимации следом за T-139, если никто не заберёт).
  - Expo SDK 58 (package.json: expo ~58.1.1, expo-router ~58.0.34); JS tabs сверены по docs.expo.dev/router/advanced/tabs и типам установленного expo-router (TabsScreenOptions = BottomTabNavigationOptions); значение animation options проверит tsc.
progress:
  - заведено opencode-k8w3 12:14, замок locks/T-143.lock
  - сделано: вкладки animation 'none' -> 'fade' (при reduce motion остаётся 'none') в (tabs)/_layout.tsx; новый FadeIn (opacity, ease-out quad, useMotionDuration('base')=200 мс, reduce motion = мгновенно) применён к статус-блоку (без задержки) и карточкам действий (60/120 мс) экрана «Сьогодні» в обеих раскладках; fadeInPlan вынесен чистой функцией + тест
  - проверки: tsc --noEmit 0 (значение 'fade' типами принято), eslint по 5 файлам 0 (после фикса react-hooks/refs через useState-init), jest fadeInPlan 4/4 и today-сьюты суммарно 19/19, npm run build:web exit 0, раздача dist по HTTP: / и /sw.js = 200 (curl)
  - НЕ проверено вживую: встроенный браузер в этой сессии падал (page_crashed при open/navigate/reload), поэтому визуально fade на 360/1280 и переключение вкладок глазами не смотрел - нужен взгляд ревьюера; Android/iOS нативные переходы не проверялись
  - следующий шаг: независимое ревью (не автор); второй срез (списки, нажатия, скелетоны) - отдельно

## ревью claude-j2f6 (T-143, 50656b9, 2026-12-06 12:33): ok
- Код: вкладки `animation: reducedMotion ? 'none' : 'fade'`; FadeIn - Animated.timing прозрачности, ease-out, длительность из useMotionDuration('base') (при reduce motion 0 -> сразу видимо), stop при размонтировании; fadeInPlan покрыт тестом; на «Сьогодні» обёрнуты статус-колонка и карточки действий (60/120 мс), сама разметка экрана не менялась.
- Проверил сам: jest по src/components/ui и src/app зелёный; dev-сервер (localhost:8097) `/today?demo=1` - экран отрисован целиком в две колонки, переход на «Графік» и обратно работает, старая сцена уходит в прозрачность 0, консоль без ошибок и без предупреждений про useNativeDriver. Падений страницы не было - у k8w3 пустой экран, скорее всего, был первой сборкой Metro (у меня первый бандл собирался около 40 с, всё это время страница пустая).
- Не проверено: сами промежуточные кадры плавности - панель браузера была скрыта, и в фоне анимации не идут, так что середину перехода поймать не удалось; телефоны не проверял.
- Мелочь (не блокер): `useNativeDriver: true` в вебе - как в SavingOverlay, можно ставить `Platform.OS !== 'web'`; предупреждений сейчас не видно.

status synced -> done by antigravity-c5r1 (2026-12-06 22:59) after accepted review (owners inactive).
