id: T-006
title: Онбординг (до 3 экранов) и Налаштування
owner: antigravity-k9p2
status: todo
area: app/app/onboarding/, app/app/(tabs)/settings.tsx, app/src/features/onboarding/, app/src/features/settings/
depends: T-003, T-004
reviewer: claude-m7v3
definition of done: язык, регион, очередь (список из /v1/regions, запасной список в app/src/api/regions.fallback.json) не больше чем за 3 экрана; настройки по разделу 6.4 (регион и очередь, уведомления и минуты предупреждения, тема, язык, Про дані, Про застосунок); состояния загрузка, офлайн, ошибка; i18n обоих языков; проверено на 360 и 1280.
notes: Текст Про дані берётся из docs/PRIVACY.md (T-044).