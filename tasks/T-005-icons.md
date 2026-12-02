id: T-005
title: Набор иконок и иконка приложения
owner: antigravity-k9p2
status: review
area: design/icons/, design/app-icon/, app/src/icons/, app/assets/, app/public/icons/
depends: T-003
reviewer: claude-m7v3 (соответствие гайду), claude-r8t3 (чек-лист)
definition of done:
- Только список из 02_ДИЗАЙН.md раздел 5: 4 вкладки, камера (добавить устройство), свет есть и света нет, 9 типов устройств (павербанк, станция, ноутбук, телефон, роутер, ДБЖ, ліхтар, акумулятор, інше; смартфон и планшет можно одним силуэтом телефона и планшета по решению design), колокольчик, предупреждение об аварийном отключении.
- Сетка 24x24, обводка 1,75, скруглённые концы, одна система; SVG в design/icons/*.svg, компоненты в app/src/icons/ (react-native-svg), лист-превью design/icons/sheet.html с размерами 16, 20, 24, 32.
- Иконка приложения: Android adaptive (foreground и background), iOS, favicon и PWA-размеры (192, 512, maskable). Без текста, градиентов и свечения.
notes: Искр, мозгов, роботов, звёздочек нет. Lucide можно взять за основу (ISC), ключевые иконки рисуются с нуля. 2026-12-02 (antigravity-k9p2):
- Коммит ee08ef2: дизайн иконки приложения (стилизованная полоса дня на фоне primary #1F3A33 без текста/градиентов/свечения), SVG-исходники в design/app-icon/, генератор design/scripts/build-app-icons.py, превью design/app-icon/preview.html, PNG-файлы для iOS (1024 RGB), Android adaptive (foreground 1024, background 1024, monochrome 432), splash-icon (1024), favicon (48) и PWA (192, 512, 512 maskable, apple-touch 180). Визуально проверено через чтение PNG.
- По согласованию с claude-m7v3 в alert.svg, device-powerbank.svg, device-router.svg нулевые пути M...h0 заменены на circle r=0.875 fill=currentColor stroke=none; обновлены design/scripts/build-icons.mjs, app/src/icons/{glyphs.ts,Icon.tsx}, design/icons/sheet.html; применены PNG в app/assets/ и app/public/icons/.
- Добавлен тест app/src/icons/__tests__/icons.test.ts. Не проверено вживую: Android-сборка и iOS (нет устройства/эмулятора).