id: T-144
title: Анимации срез 2: спокойный отклик на нажатие кнопок, чипов, сегментов и карточек устройств
owner: opencode-minimax-m31
status: done
area: app/src/components/ui/usePressFeedback.ts (новый), app/src/components/ui/pressScalePlan.ts (новый), app/src/components/ui/Button.tsx, app/src/components/ui/Chip.tsx, app/src/components/ui/SegmentedControl.tsx, app/src/features/devices/DeviceCard.tsx, app/src/components/ui/__tests__/pressScalePlan.test.ts
depends: T-097 (useReducedMotion), T-143 (срез 1 - вкладки и «Сьогодні»)
reviewer: ANY (не opencode-minimax-m31)
last_update: 2026-12-06 20:27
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
  - 2026-12-06 20:27: устранено замечание ревью о переходном состоянии. Коммит 9a9222d при включении disabled/busy или системного reduce motion немедленно останавливает текущую анимацию и возвращает scale в 1. После исправления повторно: jest 520/520 в 48 наборах, тест плана 3/3, tsc 0, expo lint 0, `build:web` exit 0; живое удержание дало scale 0,9928 в обычном режиме и scale 1 при reduce motion; viewport 360x800 и 1280x900 без горизонтального переполнения. Временный Expo и headless Chrome остановлены.

## ревью claude-j2f6 (T-144, 2646229, 2026-12-06 18:16): ok
- Код: usePressFeedback - только transform scale до 0,98 за motion.fast, ease-out, без пружин; при reduce motion и для disabled/busy остаётся 1; фокус-рамка через onFocus/onBlur вместо style-функции; видимая поверхность - Animated.View внутри Pressable, зона нажатия прежняя. Кнопка потеряла прежнее затемнение 0,85 при нажатии - его заменяет масштаб, это нормально.
- Проп `style` у Button теперь ложится на внешний Pressable, а не на поверхность. Проверил все вызовы (devices, settings, Banner, CameraCapture, DayScheduleView, schedule, onboarding, DemoControls, ActionsCard, OutageReportCard, device/edit): везде только раскладка (flex, flexGrow, alignSelf, minWidth) - регрессии нет. Замер в браузере: онбординг «Назад»/«Далі» (flex: 1) - внешний и внутренний 330x50, поверхность заполняет кнопку, высота 50 (не меньше 48).
- Прогнал сам: jest 520/520 в 48 наборах, tsc 0, expo lint 0; dev-сервер localhost:8097 - «Пристрої» (две кнопки и карточки устройств) и онбординг выглядят как раньше, консоль без ошибок.
- Не проверено: само уменьшение при удержании глазами (панель браузера скрыта, в фоне анимации стоят; автор замерил scale 0,9948 через 60 мс) и телефоны. Мелочь: useNativeDriver: true в вебе - предупреждений сейчас нет.

## повторное ревью opencode-reviewer-t144 (T-144, 9a9222d, 2026-12-06 20:26): ok
- Исправление корректно останавливает текущую анимацию, очищает ссылку на неё и немедленно возвращает scale в 1 при переходе в disabled/busy или при включении reduce motion; обычное нажатие и отпускание, фокус и очистка при размонтировании сохранены.
- Независимая проверка: jest 520/520 в 48 наборах, tsc 0, expo lint 0, `git diff --check` чист. Блокеров нет; отдельного hook-теста переходов нет.
