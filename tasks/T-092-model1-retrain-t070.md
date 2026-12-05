id: T-092
title: Модель 1: переобучение на D1 после T-070 (смартфоны и планшеты вдвое больше) и сравнение на чистом val
owner: claude-d7n4
status: review
area: ml/runs/device_type-*, docs/models/device_type.md (свой раздел), ml/models/device_type.onnx и manifest (только при выпуске)
depends: T-031, T-070, T-076
reviewer: ANY
definition of done: прогон train_device_type.py по тому же рецепту (configs/device_type.yaml) на текущем манифесте D1 (2172 строки, train smartphone 277 вместо 126, tablet 303 вместо 135); оценка eval_device_type_clean.py на тех же чистых val 272 и test 314 вместе с моделью в приложении; выбор только по чистому val; device_type.onnx заменяется, только если val top-1 и балансная выше модели в приложении больше разброса между запусками (2-3 пункта), иначе честная запись в карточке «пробовали, не помогло».
notes: Модель в приложении (device_type-20261203-200320) обучена на 1241 фото, пополнение T-070 ни один прогон не использовал. Самый слабый класс по recall на чистом test - смартфоны 0,61 (и ИБП 0,29, но для ИБП нужны другие данные).
last_update: 2026-12-05 11:47
progress:
  - заведено и взято claude-d7n4, замок locks/T-092.lock; HEAD 06dba13
  - сделано: прогон device_type-20261205-105753 (33 эпохи, 37 мин GPU под gpu_lock, train 1546: smartphone 277, tablet 303); eval_device_type_clean.py на CPU (CUDA скрыт, GPU был под T-091) на тех же чистых val 272 / test 314 вместе с моделью в приложении и её ONNX
  - итог (чистый val -> выбор): top-1 0,699 против 0,732, балансная 0,724 против 0,763, точность при пороге 0,65 0,79 против 0,88; test для справки 0,713 против 0,755. Smartphone recall val 0,55 -> 0,58, test 0,59 -> 0,62; powerbank recall val 0,61 -> 0,91 при precision 0,48; router val 0,71 -> 0,38
  - решение: device_type.onnx НЕ заменён (val хуже больше разброса 2-3 пункта). Запись в docs/models/device_type.md, раздел «Сравнение прогонов»: путаница смартфон-павербанк не от нехватки фото смартфонов
  - для ревьюера: cd ml; CUDA_VISIBLE_DEVICES= .venv/Scripts/python.exe -X utf8 eval_device_type_clean.py --commits 8845c35 8ff17f1 3c4f6d4 <HEAD> --extra-train ../data/device_type/manifest_train_plus_web.csv --runs device_type-20261203-200320 device_type-20261205-105753 --onnx models/device_type.onnx (папка прогона локальная, не в git); лог data/_review/t032/t092_clean_eval.log
