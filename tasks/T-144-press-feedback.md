id: T-144
title: Анимации срез 2: спокойный отклик на нажатие кнопок, чипов, сегментов и карточек устройств
owner: opencode-minimax-m31
status: review
area: app/src/components/ui/usePressFeedback.ts (новый), app/src/components/ui/pressScalePlan.ts (новый), app/src/components/ui/Button.tsx, app/src/components/ui/Chip.tsx, app/src/components/ui/SegmentedControl.tsx, app/src/features/devices/DeviceCard.tsx, app/src/components/ui/__tests__/pressScalePlan.test.ts
depends: T-097 (useReducedMotion), T-143 (срез 1 - вкладки и «Сьогодні»)
reviewer: ANY (не opencode-minimax-m31)
last_update: 2026-12-06 12:39
definition of done:
  - кнопки, чипы, сегменты и карточки устройств дают спокойный визуальный отклик при нажатии: уменьшение масштаба около 2 %, ease-out, 150 мс; без пружин, прыжков и сдвига соседних элементов
  - при включённой системной настройке уменьшения движения анимации нет; control остаётся видимым и активным
  - disabled/busy элементы не анимируются; текущие размеры, отступы, радиусы, accessible roles и 48 px hit area не меняются
  - тест закрепляет границы плана анимации; jest по затронутым наборам, tsc 0, eslint 0; вживую веб 360 и 1280
  - не проверено честно записать (Android/iOS нативные переходы)
notes:
  - Приоритет Дениса 2026-12-06 12:06, п.2: дизайн кажется слишком резким; нужны спокойные переходы и отклик на нажатия 150-250 мс, ease-out, с учётом reduce motion.
  - Зона T-143 (app/src/app/(tabs)/_layout.tsx, app/src/app/(tabs)/today.tsx, FadeIn) не пересекается. Нативные Expo/React Native API не меняются; используется встроенный Animated.
progress:
  - 2026-12-06 12:39: задача создана, атомарно создан замок locks/T-144.lock.
  - 2026-12-06 17:30: реализация готова. Общий `usePressFeedback` даёт визуальной поверхности нативный RN Animated scale 1 -> 0,98 -> 1, 150 мс ease-out, без пружин; при системном reduce motion остаётся scale 1. Нативный Pressable остаётся hit target, поэтому 48 px зона не меняется; анимируется только видимая поверхность. Подключены Button, Chip, SegmentedControl и DeviceCard; disabled/busy не откликаются, focus-подсветка сохранена, резкий pressed-opacity заменён плавным scale. Зона T-143 не затронута.
  - Проверки: jest 520/520 в 48 наборах; новый тест плана 3/3; tsc 0; expo lint 0; `build:web` exit 0; `git diff --check` чист.
  - Живой веб localhost:8098: консоль без ошибок; реальное удержание кнопки через CDP дало transform `scale(0,994792)` через 60 мс и `matrix(1,0,0,1,0,0)` после отпускания; при эмуляции `prefers-reduced-motion: reduce` во время удержания transform остался `scale(1)`. Скриншоты веба 360 и 1280 загрузились; нативный Android/iOS не проверялся.
