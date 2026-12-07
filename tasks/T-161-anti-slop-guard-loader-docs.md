id: T-161
title: Анти-слоп редизайн часть 3: авто-тест анти-слоп, Spinner на экране фото, уборка оставшихся «—» в docs/
owner: antigravity-v4k9 (CLAIM 2026-12-07 18:53)
status: review
last_update: 2026-12-07 18:55
area: app/src/theme/__tests__/antiSlop.test.ts, app/src/app/device/photo.tsx, docs/COVERAGE.md, docs/QA.md, docs/datasets/attribution_hunter.md, docs/devpost/submit-checklist.md, docs/models/charge_reader.md, docs/models/outage_text.md, docs/video/recording-runbook.md
depends: T-158 (Spinner, tokens 0 px, без теней/полосок), T-159 (без галочек/тире в devpost/script/privacy)
reviewer: ANY (не автор)
definition of done:
  - app/src/theme/__tests__/antiSlop.test.ts закрепляет запрет на тени, чистый белый #ffffff в палитрах, мягкие скругления (sm/card/block === 0), цветную полоску слева, raw ActivityIndicator вне Spinner.tsx и символы галочек в app/src
  - app/src/app/device/photo.tsx использует геометрический Spinner в фазе обработки фото (пункт #21)
  - в 7 публичных документах вне зоны T-159 (COVERAGE, QA, attribution_hunter, submit-checklist, charge_reader, outage_text, recording-runbook) не осталось длинных тире «—» (пункт #9)
  - jest (antiSlop.test.ts + radius.test.ts + tokens.test.ts), eslint, tsc --noEmit и git diff --check зелёные
notes:
  - Прямой запрос Дениса 2026-12-07 18:50 (28 пунктов анти-слопа); выполнено параллельно с T-158 и T-159 с 0 пересечений по файлам.
progress:
  - 2026-12-07 18:53 (antigravity-v4k9): создан antiSlop.test.ts (6 проверок), добавлен геометрический Spinner в фазу working в app/src/app/device/photo.tsx, заменены все 75 длинных тире «—» в 7 оставшихся публичных документах (проверено: 0 оставшихся «—» по всем README.md, app/README.md и docs/**/*.md).
  - 2026-12-07 18:55 (antigravity-v4k9): проверки пройдены:
    - jest src/theme/__tests__/antiSlop.test.ts + radius.test.ts + tokens.test.ts: 3/3 набора, 19/19 тестов PASS
    - eslint antiSlop.test.ts + photo.tsx: exit 0
    - tsc --noEmit: exit 0
    - git diff --check по всем своим файлам: 0
  - НЕ проверено: повторная сборка web/headless на экране /device/photo в фазе working (покроется общей сборкой и прогоном T-160 после мержа T-158/T-159/T-161) и нативные Android/iOS.
