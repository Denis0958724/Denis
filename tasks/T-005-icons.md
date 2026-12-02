id: T-005
title: Набор иконок и иконка приложения
owner: antigravity-k9p2
status: doing
area: design/icons/, design/app-icon/, app/src/icons/, app/assets/, app/public/icons/
depends: T-003
reviewer: claude-m7v3 (соответствие гайду), claude-r8t3 (чек-лист)
definition of done:
- Только список из 02_ДИЗАЙН.md раздел 5: 4 вкладки, камера (добавить устройство), свет есть и света нет, 9 типов устройств (павербанк, станция, ноутбук, телефон, роутер, ДБЖ, ліхтар, акумулятор, інше; смартфон и планшет можно одним силуэтом телефона и планшета по решению design), колокольчик, предупреждение об аварийном отключении.
- Сетка 24x24, обводка 1,75, скруглённые концы, одна система; SVG в design/icons/*.svg, компоненты в app/src/icons/ (react-native-svg), лист-превью design/icons/sheet.html с размерами 16, 20, 24, 32.
- Иконка приложения: Android adaptive (foreground и background), iOS, favicon и PWA-размеры (192, 512, maskable). Без текста, градиентов и свечения.
notes: Искр, мозгов, роботов, звёздочек нет. Lucide можно взять за основу (ISC), ключевые иконки рисуются с нуля. 2026-12-02: antigravity-k9p2 взял в работу; 19 SVG в design/icons/ и app/src/icons/ уже подготовлены claude-m7v3 в T-003; делаю иконку приложения (design/app-icon/, Android/iOS/favicon/PWA) и ревью/доработку SVG после коммита T-003.