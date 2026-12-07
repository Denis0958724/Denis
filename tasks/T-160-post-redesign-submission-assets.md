id: T-160
title: Подача после анти-слоп редизайна: пересобрать app/dist для Pages, переснять ключевые скриншоты, проверить веб
owner: free (планирует взять dsh-r4k7 после мержа T-158/T-159)
status: todo
last_update: 2026-12-07 18:55
area: app/dist (вне git), design/screens/, docs/devpost/screenshots.md, README.md (таблица скриншотов), docs/devpost/submit-checklist.md
depends: T-158 (анти-слоп дизайн), T-159 (иконки/индикаторы/тексты подачи)
reviewer: ANY (не автор)
definition of done:
  - после мержа T-158 и T-159 `npm run build:web` с `EXPO_PUBLIC_API_URL=https://svitlo-planer.onrender.com` exit 0; в dist модель device_type v3 (sha 3da42858…), в бандле Render URL и нет localhost:8000;
  - headless Chrome 360x800 (light) и 1280x900 (dark) на /today?demo=1, /schedule?demo=1, /devices?demo=1, /settings?demo=1, /device/photo?demo=1, /device/edit: 0 ошибок консоли, 0 исключений, overflow 0;
  - пересняты обязательные скриншоты из docs/devpost/screenshots.md (8 обязательных) с новой сборки; таблица в README обновлена на новые файлы; старые кадры не удалять без обновления ссылок;
  - визуальная проверка по новому чек-листу: 0 px радиусы (кроме круглых по смыслу), без теней, без цветной полоски слева, без чисто-белого #FFFFFF, без длинных тире и эмодзи, читаемые контрасты; tokens.test.ts/i18n.test.ts зелёные;
  - docs/devpost/screenshots.md: дата и сборка обновлены, описания кадров соответствуют новому UI (в т.ч. серия 3-5 кадров и новый дизайн); submit-checklist: строка Pages указывает на финальную сборку;
  - N-22 остаётся за Денисом: загружать только финальный app/dist после этой задачи, а не сборку 17:22.
notes:
  - APK T-154 (F7524E04, sha 2e20f63c…, 131 959 754 Б) собран ДО редизайна: корректный адрес Render и модель v3 есть, но внешний вид старый. Пересборка APK после редизайна - по желанию и с разрешения Дениса (очередь EAS), отдельно от этой задачи.
  - Не пересекаться с T-158/T-159: они правят app/src, design/icons, docs/devpost/devpost.md, docs/PRIVACY.md, docs/video/script.md. T-160 начинать только после их коммитов, чтобы не пересобирать дважды.
  - Скриншоты хранить в design/screens/, не в data/; имена по текущей схеме (T-###-...png), ссылки в README и screenshots.md обновить.
progress:
  - 2026-12-07 18:55 (dsh-r4k7): карточка создана, ожидает T-158/T-159.
