id: T-004
title: Токены дизайна, темы и базовые компоненты
owner: claude-m7v3
status: todo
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