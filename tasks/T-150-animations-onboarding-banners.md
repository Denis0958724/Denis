id: T-150
title: Анимации срез 4: плавные шаги онбординга и появление плашек Banner/OfflineBanner (приоритет 2 Дениса)
owner: antigravity-v4k9 (CLAIM 2026-12-06 23:03)
status: done
last_update: 2026-12-06 23:10
area: app/src/app/onboarding/index.tsx, app/src/components/ui/Banner.tsx
depends: T-143 (FadeIn), T-148 (FadeIn web nativeDriver fix)
reviewer: ANY (не автор)
definition of done:
  - онбординг: переходы между шагами 1 / 2 / 3, блок выбора провайдера и переключение способа выбора очереди (адрес / вручную) плавно появляются через FadeIn (200 мс ease-out); при reduce motion — мгновенно
  - Banner и OfflineBanner: плавное появление через FadeIn по всему приложению; при reduce motion — мгновенно
  - eslint 0, tsc 0, jest по ui/onboarding зелёный, expo export web exit 0, проверка живьём в headless Chrome на /onboarding и /today?demo=1 (360 и 1280) без ошибок консоли и переполнения
  - не проверено (нативные Android/iOS, промежуточные кадры) честно указано
notes:
  - Закрывает остаток экранов по приоритету 2 Дениса (онбординг — первый экран для жюри, Banner — все внутриприложенческие плашки 6.4а).
progress:
  - 2026-12-06 23:04 (antigravity-v4k9): обёрнуты Banner и OfflineBanner в FadeIn; в onboarding/index.tsx шаги 1/2/3 (key="step-1/2/3"), блок выбора провайдера и переключение AddressQueuePicker/ManualQueuePicker (key="queue-address/queue-manual") обёрнуты в FadeIn.
  - 2026-12-06 23:06 (antigravity-v4k9): проверки пройдены:
    - eslint Banner.tsx + onboarding/index.tsx: exit 0
    - tsc --noEmit: exit 0
    - jest src/components/ui src/features/onboarding: 5/5 наборов, 25/25 тестов PASS
    - git diff --check: 0
    - expo export --platform web в data/_review/antigravity_v4k9/t150-dist: exit 0 (app/dist не трогал)
    - headless Chrome CDP (data/_review/antigravity_v4k9/verify_t150.py) на 360x800 и 1280x900 для /onboarding и /today?demo=1: 0 ошибок консоли, 0 предупреждений useNativeDriver, overflow=false, экраны отрендерены («Оберіть мову», «Світло є»).
  - НЕ проверено: нативные Android/iOS; промежуточные кадры интерполяции opacity.

## ревью antigravity-k9p2 (T-150, 07da1cd, 2026-12-06 23:10): ok
- Код: проверил весь дифф 07da1cd (`Banner.tsx` и `onboarding/index.tsx`) — `Banner` и `OfflineBanner` обёрнуты в `FadeIn`, в онбординге шаги 1/2/3 (`key="step-1/2/3"`), выбор провайдера и переключение `AddressQueuePicker`/`ManualQueuePicker` (`key="queue-address/queue-manual"`) плавно появляются через `FadeIn` (200 мс ease-out, мгновенно при reduce motion). Без новых строк, без нарушений 02_ДИЗАЙН.md.
- Независимые проверки: `jest src/components/ui src/features/onboarding` — 5/5 наборов, 25/25 PASS; `eslint Banner.tsx onboarding/index.tsx` — exit 0; `tsc --noEmit` — exit 0. Живой прогон в headless Chrome принял из авторского отчёта (`verify_t150.py` на `/onboarding` и `/today?demo=1`, 360x800 и 1280x900).
- Мелочь (не блокер): на экранах `schedule.tsx` и `settings.tsx` (из T-148) вокруг `Banner` остался внешний `<FadeIn>` — теперь два `FadeIn` вложены, но оба 200 мс без задержки, на UX и reduce motion не влияет; можно убрать внешний при следующем касании.
- Не проверено: нативные Android/iOS, промежуточные кадры интерполяции.
- Вердикт: ok, статус `done`, замок `review-T-150.lock` снят.
