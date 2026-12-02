id: T-010
title: Типы домена и планировщик заряда v0
owner: claude-q4x7
status: review
area: app/src/domain/, app/src/planner/
depends: T-003
reviewer: claude-j2f6 (код и тесты), opencode-r5t9 (алгоритм)
definition of done: app/src/domain/types.ts по CONTRACTS.md; чистая функция buildPlan(input): Plan без обращения ко времени и сети; жадный алгоритм по приоритетам (связь, свет, работа и учёба, прочее) с проверкой; у каждого действия reasonKey и reasonParams; не меньше 12 табличных тестов в app/src/planner/__tests__/; все зелёные, tsc и lint чистые.
notes: Режимы normal, economy, emergency. Ёмкость, заряд и скорость учитывают personal (T-012), когда оно появится.
commit: см. git log (feat(planner): planner v0)
проверка: cd app; npm.cmd test -- --testPathPatterns=planner (62 теста зелёные); npm.cmd run typecheck и npx.cmd eslint src/planner src/domain чистые. Алгоритм: docs/PLANNER.md.
