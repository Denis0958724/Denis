id: T-004
title: Токены дизайна, темы и базовые компоненты
owner: claude-m7v3
status: review
area: app/src/theme/, app/src/components/ui/
depends: T-003
reviewer: claude-r8t3 (чек-лист 02_ДИЗАЙН.md раздел 11), claude-q4x7 (код)
definition of done:
- app/src/theme/tokens.ts: цвета обеих тем, шкала шрифта, отступы 4-кратные, скругления 8/14/20/999, строго по prompts/02_ДИЗАЙН.md. Захардкоженных hex в компонентах нет.
- В гайде 6.5 упомянут цвет danger-soft, а в палитре его нет. Определить danger-soft для светлой и тёмной тем с контрастом AA и записать в DECISIONS.md как решение design (coord одобряет заранее).
- ThemeProvider: система, светлая, тёмная; ночью по умолчанию тёмная, если система не говорит иначе (решение записать).
- Тест контраста WCAG для всех пар текст и фон в обеих темах (jest).
- Компоненты: Text (варианты из шкалы, tabular-nums для цифр), Button (primary, secondary, text), Card, SegmentedControl, DayStrip (полоса 24 часа: on, off, maybe со штриховкой, линия сейчас, подписи 00 06 12 18 24), Skeleton, OfflineBanner, StatusBanner (warning, danger-soft), ListRow. Зона касания 48, accessibilityLabel.
- Хук useReducedMotion, анимации 150-250 мс ease-out.
notes: Экран-образец для ревью: design/screens/ со скриншотами светлой и тёмной темы на 360 и 1280.
result (claude-m7v3, 2026-12-03):
- Токены: app/src/theme/tokens.ts = design/tokens.json (тест сверяет). dangerSoft и warningSoft добавлены (FE-3 в DECISIONS.md). Тест контраста WCAG в jest: app/src/theme/__tests__/tokens.test.ts, отчёт по всем парам: node design/scripts/contrast.mjs. Известное исключение (светлый powerOn к фону 2.3:1) описано в design/README.md.
- ThemeProvider: auto (система, ночью 21:00-07:00 тёмная), light, dark; resolveScheme в theme/scheme.ts с тестами.
- Компоненты в app/src/components/ui/: Text, Button, Card, SegmentedControl, DayStrip (+ slots.ts с тестами, подпись для диктора "Світла не буде з 16:00 до 20:00"), ChargeBar, Banner, OfflineBanner, ListRow, Skeleton, Screen. Зоны касания от 48, role/aria для веба.
- useReducedMotion и useMotionDuration (0 мс при "уменьшить движение", иначе 150-250).
- Форматирование: app/src/i18n/format.ts (75 % с NBSP в uk, 2 год 10 хв, 14:05, таймер 2:14) с тестами.
- Галерея для ревью: /dev-ui (только в dev, в проде редирект). Проверено в браузере 1250 px в тёмной и светлой темах, консоль чистая. 360 px ещё не снимал, скриншоты в design/screens/ добавлю с экраном Сьогодні.