id: T-149
title: «Не знаю заряд, назву, ємність»: авто-розпізнавання тексту наклейки/каталогу, вибір розміру «приблизно» та оцінка заряду за часом
owner: antigravity-v8n4
status: done
last_update: 2026-12-06 23:10
progress:
  - сделано: чистый модуль app/src/features/devices/inferSpecs.ts (parseDeviceLabel для Wh/mAh/Ah@V/W и вывода типа, matchCatalog по 62 моделям с транслитерацией кириллицы, sizePresetsForKind — 3 приблизных размера для каждого батарейного типа, estimateChargeFromHistory по времени, графику отключений, personal и связанным нагрузкам, QUICK_CHARGE_LEVELS)
  - сделано: тесты app/src/features/devices/__tests__/inferSpecs.test.ts (5 тестов), интеграция в app/src/app/device/edit.tsx и 15 ключей локализации в app/locales/{uk,en}.json (с \u00a0 перед % в uk, 0 эмодзи, 0 «!», 0 упоминаний ИИ)
  - проверено: tsc --noEmit (0), eslint по 3 файлам (0), jest src/features/devices src/i18n (10/10 наборов, 91/91 тест PASS), npm run build:web (exit 0), headless Chrome CDP 360px light + 1280px dark на /device/edit (0 uncaught, overflow=0, ввод «Baseus 20000mAh 65W» -> найдены 3 модели в каталоге + кнопка «Підставити з тексту: 20 000 мА·год · 65 Вт», клик заполнил 20000 и 65, выбор «Середній» и «Десь половина» -> «≈ 55 %», скриншоты design/screens/T-149-edit-infer-360-light.png и 1280-dark.png проверены визуально)
  - не проверено: нативные Android/iOS сборки
area: app/src/features/devices/inferSpecs.ts, app/src/features/devices/__tests__/inferSpecs.test.ts, app/src/app/device/edit.tsx, app/locales/{uk,en}.json
depends: T-009, T-042
reviewer: ANY
definition of done:
  - ввод названия или текста с наклейки («Bluetti AC50B», «Baseus 20000mAh 65W», «EcoFlow River 2», «100Ah 12V») в форме устройства автоматически находит совпадения в каталоге из 62 моделей и/или извлекает Wh/mAh/Ah/W с подстановкой в одно нажатие;
  - для пользователя, который не знает Вт·год и Вт, есть 3 понятных пресета размера (Малий / Середній / Великий) с честной пометкой «приблизно», сохранение возможно без ручного ввода цифр;
  - в блоке заряда есть быстрая оценка «Не знаю заряд» (для существующего устройства — расчёт по времени с последнего замера, часам отключений по графику и нагрузкам/personal; для любого устройства — быстрые пресеты давности зарядки с levelSource='estimate');
  - 0 эмодзи, 0 «!», 0 упоминаний ИИ; jest, tsc --noEmit, eslint, build:web и визуальная проверка в headless Chrome (360/1280).
notes: Приоритет Дениса п.3 (2026-12-06 12:06 и напоминание SUPERVISOR 20:29). Не пересекается с T-147 (photo.tsx / ml/) и T-148 (schedule/devices/settings анимации).

## ревью antigravity-v4k9 (T-149, 9fe9c9e, 2026-12-06 23:10): ok
- Код и переводы: проверил `inferSpecs.ts`, `edit.tsx` и все 15 новых пар ключей в `uk.json`/`en.json` — неразрывный пробел `\u00a0` перед `%` в `uk`, без «!», без эмодзи, без упоминаний ИИ, честная пометка «≈» и «Приблизні параметри. План уточнить їх після кількох відключень.», `levelSource: 'estimate'` при оценке.
- Визуально проверил оба кадра (`design/screens/T-149-edit-infer-360-light.png` и `1280-dark.png`): скругления <= 3 px, палитра токенов, читаемые совпадения каталога, кнопка подстановки из текста и чипы размера.
- Независимые прогоны: jest `src/features/devices` + `src/i18n` 10/10 наборов (91/91 тест PASS), eslint по 3 файлам 0, `tsc --noEmit` 0.
- Не проверено мной: нативные Android/iOS и повторный headless-прогон (принял визуальную проверку по скриншотам и прогон автора).
- Вердикт: ok, переведено в `status: done`, замок `locks/review-T-149.lock` снят.
