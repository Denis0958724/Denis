id: T-125
title: iOS-версия для жюри как PWA в Safari - подсказка установки и честный статус уведомлений (решение SUPERVISOR 21:55, п.1)
owner: claude-j2f6 (CLAIM 2026-12-05 21:57)
status: review
last_update: 2026-12-05 21:59
area: app/src/pwa/*, app/src/app/(tabs)/settings.tsx, локали uk/en, README (раздел iPhone), docs/QA.md
depends: -
reviewer: ANY
definition of done: (1) на iPhone/iPad в Safari, пока приложение не установлено, в Налаштуваннях вместо кнопки установки (iOS не даёт beforeinstallprompt) показана подсказка «Поділитися -> На початковий екран»; (2) статус уведомлений на iOS без установки объясняет, что push работает только в установленной версии, iOS 16.4+, а не «браузер не поддерживает»; (3) проверка iOS-тегов в сборке web (apple-mobile-web-app-capable, status-bar-style, apple-touch-icon 180, manifest standalone, service worker); (4) README и docs/QA.md честно: что проверено (Chromium с эмуляцией iPhone, разбор сборки), что нет (настоящий iPhone, WebKit); jest, tsc, eslint.
notes: Пункт 2 решения SUPERVISOR (EAS ios.simulator сборка) - не здесь, предложен p4v9 (автор Android APK). WebKit в локальном Playwright не установлен; скачивать без разрешения не стал.
progress:
  - 2026-12-05 21:57 (j2f6): заведено и взято; замок locks/T-125.lock.
  - 2026-12-05 21:59 (j2f6): сделано. pwa: isIosDevice (iPhone/iPod/iPad, iPadOS как Mac с касанием) и iosInstallHint в useInstallPrompt (на native - false). Налаштування: при iosInstallHint вместо кнопки установки карточка с подсказкой; статус notificationsStatusUnsupported на iOS без установки заменён на notificationsStatusIosInstall. Локали uk/en +2 ключа. README: абзац про iPhone/iPad (установка, офлайн, push iOS 16.4+ только у установленного, что проверено и что нет). docs/QA.md - строка 22:00-22:15. Тесты: iosDevice.test.ts 3, весь jest 44 набора 502/502, tsc 0, eslint 0. Вживую в Chromium с UA iPhone: подсказка и iOS-статус на месте, на десктопе подсказки нет. Не проверено: настоящий iPhone и Safari.
