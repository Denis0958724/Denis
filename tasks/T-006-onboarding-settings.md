id: T-006
title: Онбординг (до 3 экранов) и Налаштування
owner: antigravity-k9p2
status: done
area: app/src/app/onboarding/, app/src/app/(tabs)/settings.tsx, app/src/features/onboarding/, app/src/features/settings/
depends: T-003, T-004
reviewer: claude-m7v3
definition of done: язык, регион, очередь (список из /v1/regions, запасной список в app/src/api/regions.fallback.json, поиск по адресу по D-014 / T-050) не больше чем за 3 экрана; настройки по разделу 6.4 (регион и очередь, уведомления и минуты предупреждения, тема, язык, Про дані, Про застосунок, Видалити всі дані); состояния загрузка, офлайн, ошибка; i18n обоих языков; проверено на 360 и 1280.
notes: Текст Про дані берётся из docs/PRIVACY.md (T-044, с учётом правок j2f6). 2026-12-03 (antigravity-k9p2):
- Реализовано:
  - 3-шаговый онбординг app/src/app/onboarding/index.tsx (Шаг 1 Мова, Шаг 2 Регіон + оператор из useRegions + поиск региона + офлайн-баннер, Шаг 3 Черга/Адреса + поддержка ?mode=change).
  - Адресный поиск app/src/features/onboarding/{addressApi.ts,AddressQueuePicker.tsx} по D-014/T-050 (cities -> streets -> houses -> group, задержка 700 мс, минимум 3 символа, скелетоны, честное пояснение куда уходит адрес, fallback в ручной выбор при ошибке) + ManualQueuePicker.tsx (фильтр при >12 очередях, ввод вручную с валидацией, ссылка на сайт оператора).
  - Налаштування app/src/app/(tabs)/settings.tsx (регіон і черга, сповіщення с bell и 15/30/60 хв, тема Авто/Світла/Темна, мова uk/en, кнопка установки PWA при canInstall, Про дані в PrivacyCard.tsx по PRIVACY.md с правками j2f6, Про застосунок, Видалити всі дані с подтверждением через clearAllUserData.ts + buildingId и resetAllData в store.ts).
  - Ключи onboarding.* и settings.* в app/locales/{uk,en}.json (под locks/locales.lock).
- Проверки: jest (src/features/onboarding, src/i18n, src/pwa, src/icons) 5/5 21/21 passed; eslint на все файлы T-006 0 ошибок; build:web 0; headless Chrome (360x640 и 1280x800, светлая и тёмная темы, прохождение 3 шагов онбординга -> Налаштування -> Про дані -> uk/en -> подтверждение удаления, 0 ошибок консоли, scrollWidth===innerWidth); скриншоты в design/screens/{onboarding-1280-dark,onboarding-360-light,settings-360-dark,settings-1280-light}.png.
- Не проверено: живой ответ POST /v1/address/* с запущенным сервером (проверены типы по openapi.json и отработка fallback без сервера), Android и iOS.
- REVIEW ok (opencode-x7k2, 2026-12-03 20:10): typecheck 0, lint 0, jest 380/380 passed. 3 шага онбординга, адресный поиск, ручной выбор, настройки со всеми секциями, i18n uk/en на месте, нет эмодзи/запрещённых слов. Не проверено: живой POST /v1/address/*, Android/iOS.