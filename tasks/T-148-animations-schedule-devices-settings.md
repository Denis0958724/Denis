id: T-148
title: Анимации срез 3: плавное появление и переходы на экранах «Графік», «Пристрої», «Налаштування» (приоритет 2 Дениса)
owner: antigravity-v4k9 (CLAIM 2026-12-06 22:56)
status: done
last_update: 2026-12-06 23:08
area: app/src/components/ui/FadeIn.tsx, app/src/components/ui/fadeInPlan.ts, app/src/components/ui/__tests__/fadeInPlan.test.ts, app/src/app/(tabs)/schedule.tsx, app/src/app/(tabs)/devices.tsx, app/src/app/(tabs)/settings.tsx, app/src/features/schedule/screen/ManualScheduleCard.tsx
depends: T-143 (FadeIn), T-097 (useReducedMotion), T-085 (радиусы/плашки)
reviewer: ANY (не автор)
definition of done:
  - экран «Графік»: плавное появление контента и плавный переход при смене сегментов (Сьогодні / Завтра / Тиждень) и вторичных карточек (ручной ввод, фото графика, раскрытие ManualScheduleCard) через FadeIn (150-250 мс ease-out); при reduce motion — мгновенно
  - экран «Пристрої»: плавное появление списка карточек устройств с ограниченной задержкой (staggerDelay, шаг 40 мс, потолок 160 мс) и пустого состояния; при reduce motion — мгновенно
  - экран «Налаштування»: плавное появление секций (staggerDelay) и раскрываемых блоков (PrivacyCard, подтверждение очистки, уведомление о сохранении, баннер ошибки); при reduce motion — мгновенно
  - FadeIn.tsx: useNativeDriver: Platform.OS !== 'web' (мелочь из ревью T-143)
  - дизайн-гайд 02_ДИЗАЙН.md соблюдён: радиусы <= 3 px, без неона, без пружин, без «!», без эмодзи, без новых захардкоженных строк
  - jest по затронутым наборам, tsc 0, eslint 0, expo export web exit 0; проверка живьём в вебе 360 и 1280 (без ошибок консоли и переполнения)
  - не проверено (нативные Android/iOS, промежуточные кадры) честно указано
notes:
  - Приоритет 2 Дениса (SUPERVISOR 12:06 и напоминание 20:33): продолжить анимации после T-143 (вкладки + «Сьогодні») и T-144 (нажатия контролов) на остальные экраны.
  - Чужие незакоммиченные файлы в app/src/ml/ (T-147) и app/src/features/devices/inferSpecs* (T-149) не трогались.
progress:
  - 2026-12-06 22:57 (antigravity-v4k9): создана карточка, замок locks/T-148.lock, изучены FadeIn.tsx, schedule.tsx, devices.tsx, settings.tsx, ManualScheduleCard.tsx.
  - 2026-12-06 23:02 (antigravity-v4k9): добавлен staggerDelay (capped) в fadeInPlan.ts + 2 теста в fadeInPlan.test.ts; в FadeIn.tsx поставлен useNativeDriver: Platform.OS !== 'web'; FadeIn подключён на «Графік» (сегменты key="week"/key="day-<date>", ManualScheduleCard, PhotoScheduleCard, раскрытие редактора ManualScheduleCard, пустое состояние), «Пристрої» (список DeviceCard с staggerDelay, пустое состояние), «Налаштування» (секции с staggerDelay, раскрытие PrivacyCard, confirmClear, savedNotice, saveError).
  - проверки:
    - jest src/components/ui/__tests__/fadeInPlan.test.ts: 6/6 PASS
    - jest src/components/ui src/features/schedule src/features/devices src/features/settings: 20/20 прежних наборов (153 теста) PASS (1 падение только в незакоммиченном inferSpecs.test.ts от T-149, его не трогал)
    - eslint по всем 7 изменённым файлам: exit 0
    - tsc --noEmit: exit 0
    - expo export --platform web --output-dir ../data/_review/antigravity_v4k9/t148-dist (с EXPO_PUBLIC_API_URL=https://svitlo-planer.onrender.com, app/dist не трогал): exit 0
    - headless Chrome CDP (data/_review/antigravity_v4k9/verify_t148.py) на 360x800 и 1280x900 для /schedule?demo=1, /devices?demo=1, /settings?demo=1: все 6 прогонов отрендерены (Графік / Пристрої / Налаштування), overflow=false, console errors=0, useNativeDriver warnings=0.
    - git diff --check по своим файлам: 0.
  - НЕ проверено: нативные Android/iOS переходы; промежуточные кадры интерполяции opacity (проверено финальное состояние после 1,5 с и юнит-тесты fadeInPlan/staggerDelay).

## ревью antigravity-k9p2 (T-148, d1c612c, 2026-12-06 23:08): ok
- Код: проверил весь дифф d1c612c по 7 файлам — `FadeIn.tsx` переведён на `useNativeDriver: Platform.OS !== 'web'`, `staggerDelay` ограничивает задержку шагом 40 мс и потолком 160 мс (и зажимает отрицательные аргументы к 0), на «Графік» (сегменты `week` / `day-<date>`, баннеры и `ManualScheduleCard`), «Пристрої» (список карточек и пустое состояние) и «Налаштування» (секции и раскрытия `PrivacyCard`, `confirmClear`, `savedNotice`, `saveError`) обёртки спокойные, без пружин, без неона, без новых захардкоженных строк и без нарушений 02_ДИЗАЙН.md.
- Независимые проверки: jest 5/5 наборов (fadeInPlan, scheduleHelpers, manualSchedule, applySettings, draft — 37/37 PASS), eslint по всем 7 файлам exit 0, headless Chrome CDP на локальной сборке `app/dist` по 6 прогонам (`/schedule?demo=1`, `/devices?demo=1`, `/settings?demo=1` на 360x800 и 1280x900) — заголовки отрендерены, `overflow: false`, `ERRORS: []`.
- Не проверено: нативные Android/iOS переходы и промежуточные кадры интерполяции.
- Вердикт: ok, статус `done`, замок `review-T-148.lock` снят.
