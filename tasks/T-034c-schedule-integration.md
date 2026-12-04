id: T-034c
title: Модель 3c: OCR очередей, интеграция и карточка schedule_image_parser
owner: free
status: todo
area: ml/schedparse/text.py, ml/schedparse/parse.py, ml/models/manifest.json, docs/models/schedule_image_parser.md
depends: T-034a, T-034b
reviewer: ANY
definition of done: OCR очередей и дат работает на card/list-макетах без подмены непрочитанных значений; выход to_schedule_days соответствует CONTRACTS и содержит kind=photo, confidence и notes; модель и preprocessing зарегистрированы в manifest; карточка содержит данные, лицензии, размер, честные метрики real test и ограничения; серверный/клиентский запуск согласован с владельцем T-035; полные тесты и ruff зелёные.
notes: Часть родительской T-034. Цель 97 процентов ячеек на real test не скрывать, если не достигнута. Изменения server/app только по отдельной договорённости с владельцами T-035.
progress:
  - следующий шаг: использовать baseline из T-034a и ONNX из T-034b, закрыть OCR и финальную интеграцию
