id: T-163
title: Анти-слоп часть 4: инженерный Slider-фейдер, архитектурный TextField, запрет длинного тире в server/i18n
owner: antigravity-c5r1 (CLAIM 2026-12-07 18:56)
status: review
last_update: 2026-12-07 18:57
area: app/src/components/ui/Slider.tsx, app/src/components/ui/TextField.tsx, server/tests/test_i18n.py
depends: T-158 (tokens 0 px)
reviewer: ANY (не автор)
definition of done:
  - app/src/components/ui/Slider.tsx: круглый ползунок (borderRadius: radius.round) заменён на строгий инженерный прямоугольный фейдер (0 px углы через radius.sm, 2 px рамка, центральная вертикальная риска), сохранены minTouchTarget 48dp, клавиатура и accessibility
  - app/src/components/ui/TextField.tsx: плоский контрастный фокус-бордер (2 px при фокусе/ошибке с компенсацией padding, поверхность surface в фокусе, без теней/свечения)
  - server/tests/test_i18n.py: закреплён запрет на длинное тире «—» (\u2014) в server/i18n/{uk,en}.json (пункт #9 чек-листа Дениса, симметрично клиенту)
  - jest, tsc, eslint, server pytest test_i18n.py и ruff зелёные
notes:
  - Нулевое пересечение с T-158 (done), T-159, T-160, T-161, T-162.
progress:
  - 2026-12-07 18:56 (antigravity-c5r1): CLAIM, locks/T-163.lock.
  - 2026-12-07 18:57 (antigravity-c5r1): готово и проверено. Slider.tsx — прямоугольный фейдер 24x30 (0 px через radius.sm, 2 px рамка, центральная вертикальная риска 2x14); TextField.tsx — плоская 2 px фокус/ошибка-рамка с компенсацией padding и surface в фокусе; server/tests/test_i18n.py — запрет длинного тире \u2014. Проверки: pytest server/tests/test_i18n.py 5/5, ruff 0, jest 6/6 (32/32, вкл. antiSlop и tokens), tsc 0, eslint 0. Не проверено: живой рендер /device/edit в браузере (покроется общей пересборкой T-160) и Android/iOS. Замок T-163.lock снят.
