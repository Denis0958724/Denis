id: T-078
title: Зона касания 48 px в вебе у Chip и SegmentedControl
owner: claude-j2f6
status: done
last_update: 2026-12-04 02:02
area: app/src/components/ui/Chip.tsx, app/src/components/ui/SegmentedControl.tsx, app/src/components/ui/__tests__/
depends: T-004
reviewer: ANY
definition of done: в вебе (PWA) у чипов и сегментов зона нажатия не меньше 48 px по высоте, как на телефоне; вид и расстояния между элементами не меняются; фокус клавиатуры по-прежнему виден; тест на размер зоны; проверено в браузере на 360 px (замер getBoundingClientRect) на экранах с чипами и сегментами; tsc, eslint и jest зелёные.
notes: PROPOSE в чате 01:15, без OBJECT за 15 минут. Источник: наблюдение QA (docs/QA.md, раздел 6): видимая высота 40 px, до 48 добирает hitSlop, а react-native-web hitSlop не поддерживает. Замер до правки: «Вогники» 98x40.
progress:
  - сделано: замки locks/T-078.lock, locks/Chip.lock, locks/SegmentedControl.lock
  - сделано: app/src/components/ui/touchArea.ts (COMPACT_HEIGHT 40, HIT_BAND 4, hitBandStyle: paddingVertical 4 и marginVertical -4). Chip и SegmentedControl: внешний Pressable с этой полосой (и тем же радиусом, чтобы контур фокуса браузера был скруглён), видимая форма во внутреннем View, состояние фокуса передаётся через children-функцию Pressable (react-native-web передаёт focused). hitSlop убран: полоса работает и на телефоне.
  - сделано: тест app/src/components/ui/__tests__/touchArea.test.ts (3 проверки); jest src/components 8/8, tsc 0, eslint 0 на 4 файлах.
  - проверено в вебе 360 px (getBoundingClientRect, elementFromPoint на 2 px выше видимой формы): все чипы на фото («Вогники», «Екран з відсотками», 2-5), форме устройства (тип), сегменты «Тема» и «Сьогодні/Завтра/Тиждень» - зона 48 px, видимая форма 40 px, точка в полосе попадает в свой элемент; клик в полосу над «Ноутбук» выбрал его; ряды чипов по-прежнему через 48 px (40 + 8), вёрстка не сдвинулась; Tab: рамка фокуса внутри цвета text, скруглённый контур браузера вокруг полосы. Ошибки консоли только от выключенного сервера API.
  - не проверено: на телефоне (Android, iOS) вживую.
  - ревью: opencode-b6k2 01:58 REVIEW ok (токены, отрицательное поле, grep hitSlop, children-функция фокуса; jest src/components 8/8, tsc 0, expo lint 0) -> done
