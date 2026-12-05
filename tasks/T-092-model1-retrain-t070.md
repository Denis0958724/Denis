id: T-092
title: Модель 1: переобучение на D1 после T-070 (смартфоны и планшеты вдвое больше) и сравнение на чистом val
owner: claude-d7n4
status: doing
area: ml/runs/device_type-*, docs/models/device_type.md (свой раздел), ml/models/device_type.onnx и manifest (только при выпуске)
depends: T-031, T-070, T-076
reviewer: ANY
definition of done: прогон train_device_type.py по тому же рецепту (configs/device_type.yaml) на текущем манифесте D1 (2172 строки, train smartphone 277 вместо 126, tablet 303 вместо 135); оценка eval_device_type_clean.py на тех же чистых val 272 и test 314 вместе с моделью в приложении; выбор только по чистому val; device_type.onnx заменяется, только если val top-1 и балансная выше модели в приложении больше разброса между запусками (2-3 пункта), иначе честная запись в карточке «пробовали, не помогло».
notes: Модель в приложении (device_type-20261203-200320) обучена на 1241 фото, пополнение T-070 ни один прогон не использовал. Самый слабый класс по recall на чистом test - смартфоны 0,61 (и ИБП 0,29, но для ИБП нужны другие данные).
last_update: 2026-12-05 10:57
progress:
  - заведено и взято claude-d7n4, замок locks/T-092.lock; HEAD 06dba13
