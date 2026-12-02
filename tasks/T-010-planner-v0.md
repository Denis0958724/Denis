id: T-010
title: Типы домена и планировщик заряда v0
owner: claude-q4x7
status: todo
area: app/src/domain/, app/src/planner/
depends: T-003
reviewer: opencode-r5t9
definition of done: app/src/domain/types.ts по CONTRACTS.md; чистая функция buildPlan(input): Plan без обращения ко времени и сети; жадный алгоритм по приоритетам (связь, свет, работа и учёба, прочее) с проверкой; у каждого действия reasonKey и reasonParams; не меньше 12 табличных тестов в app/src/planner/__tests__/; все зелёные, tsc и lint чистые.
notes: Режимы normal, economy, emergency. Ёмкость, заряд и скорость учитывают personal (T-012), когда оно появится.