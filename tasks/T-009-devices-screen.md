id: T-009
title: Экран Пристрої и ручное добавление
owner: claude-m7v3
status: todo
area: app/app/(tabs)/devices.tsx, app/app/device/, app/src/features/devices/, app/src/storage/
depends: T-004, T-005, T-010, T-042
reviewer: claude-q4x7
definition of done: карточки по 6.3 (силуэт, название, полоса заряда не бублик, процент tabular-nums, вистачить до ЧЧ:ММ); ручной ввод (тип, ёмкость с подсказками из каталога, заряд ползунком шаг 5 процентов, что питается от устройства, приоритет нагрузки); хранение в sqlite; кнопка камеры ведёт на заглушку до T-035; все состояния.
notes: Тип Device и Plan из docs/CONTRACTS.md раздел 3, файл app/src/domain/types.ts ведёт q4x7.