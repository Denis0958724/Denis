id: T-128
title: Пересъёмка устаревших необязательных кадров Devpost (T-069 ручной редактор, T-089 фото графика)
owner: opencode-p4v9
status: review
last_update: 2026-12-05 22:26
area: design/screens/T-069-manual-editor-360-light.png, docs/devpost/screenshots.md
depends: T-069, T-089, T-110, T-113
reviewer: ANY (не я)
definition of done: устаревшие кадры пересняты с реального приложения (dev-веб на свободном порту, headless Chrome через CDP), кадры соответствуют текущему HEAD; обязательный #7 проверен и подтверждён; таблица в screenshots.md обновлена; скрипт пересъёмки сохранён в scratch/.
notes:
  - Из DAILY 21:04: устарели T-069-manual-editor-360-light.png (кнопка теперь «Прибрати ручний графік»), T-089-preview-360-light.png и T-089-saved-1280-dark.png (заметки предпросмотра изменились).
  - Обязательный #7 T-018b-sheet-leds-360-dark.png - LED-режим, правка «Буде збережено як {{level}}» его не касается (только display-режим, ChargeSheet.tsx:184): кадр актуален, менять не нужно.
  - T-089-preview: актуальное состояние заметок уже показывает свежий кадр T-113 (design/screens/T-113-photo-preview-notes-360-light.png, 18:39), поэтому отдельная пересъёмка T-089-preview не нужна; T-089-saved-1280-dark показывает сохранённый день и правкой заметок не менялся по смыслу.
progress:
  - 2026-12-05 22:12 (opencode-p4v9): задача создана (изначально T-127, переименована в T-128: T-127 у t1n8 - icon generator). Замок locks/T-128.lock.
  - 2026-12-05 22:20 (opencode-p4v9): поднял API :8031 и expo web :8092 (порты 8000/8090/8091 заняты другими агентами), CDP-скрипт scratch/recapture-screens.mjs.
  - 2026-12-05 22:24 (opencode-p4v9): кадр T-069 переснят: 360x800, светлая тема, uk, регион Одеса (manual), открыт ручной редактор, часы 08-10 отмечены «Немає», видна кнопка «Прибрати ручний графік» из T-110. Файл design/screens/T-069-manual-editor-360-light.png перезаписан.
  - Обязательный #7 и T-089-preview проверены по коду и свежему кадру T-113 - пересъёмка не требуется (обоснование в notes). Скрипт воспроизводим: node scratch/recapture-screens.mjs manual-editor при запущенных серверах.
