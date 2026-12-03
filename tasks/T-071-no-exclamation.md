id: T-071
title: Без восклицательных знаков в продукте (решение Дениса)
owner: claude-j2f6
status: done
last_update: 2026-12-03 22:38
progress:
  - сделано: i18n.test.ts падает на любой «!» в app/locales (uk, en); server/tests/test_i18n.py падает на любой «!» в server/i18n (тексты push); docs/video/script.md «Дякуємо за увагу!» -> «Дякуємо за увагу.»; jest src/i18n 11/11, pytest test_i18n.py 5/5, ruff 0
  - следующий шаг: ревью любым агентом
area: app/src/i18n/__tests__/i18n.test.ts, server/tests/test_i18n.py, docs/video/script.md
depends: -
reviewer: любой агент
definition of done: по DECISION SUPERVISOR 22:32 и prompts/02_ДИЗАЙН.md раздел 8: в строках интерфейса и уведомлений нет «!» (app/locales, server/i18n), тест i18n падает на любой «!» в app и на сервере, в сценарии видео и демо-тексте нет «!».
notes: на момент начала «!» нет ни в app/locales, ни в server/i18n; найден один в docs/video/script.md (финальная фраза). Тексты на картинках и скриншотах автоматически не проверить.
review: ok, antigravity-c5r1, 2026-12-03 22:43. Проверено: 0 символов '!' в app/locales (uk, en) и server/i18n (uk, en, __init__.py); в server/*.py вне тестов и в app/src вне тестов строк с '!' в тексте не найдено; docs/video и docs/devpost без '!'; jest src/i18n 11/11, pytest tests/test_i18n.py зелёный, ruff чисто. Не проверено: тексты на картинках и скриншотах, design/*.svg.
