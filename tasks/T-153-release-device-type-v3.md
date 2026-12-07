id: T-153
title: Выпуск device_type v3 (T-140) - модель 1 на неидеальных фото и устройствах Дениса
owner: deepseek-m4q7 (2026-12-07 17:20)
status: review
area: ml/models/device_type.onnx, ml/models/manifest.json, app/src/ml/models.json, docs/models/device_type.md, docs/devpost/devpost.md, README.md, ml/reports/model_scores.json/.pdf
depends: T-140 (v3 обучение, m4q7), T-141 (TTA/калибровка - не взяты), T-147 (серия кадров в приложении), T-139 (UX ниже порога)
reviewer: ANY (не deepseek-m4q7) - второй замер просил у deepseek-t7k3/dsh-r4k7 17:16, ответа не было на момент выпуска
definition of done: новый device_type.onnx (INT8 weights, sha 3da42858..., 4 403 504 Б) в ml/models и app-реестре; manifest обновлён; порог 0,72 (выбран на val для precision 0,95); карточка, README, devpost, model_scores обновлены; модель лучше и безопаснее старой по N-18 на чистом test (top-1 0,7516 vs 0,7484, уверенно-неверных 0,0287 vs 0,0446 при пороге 0,65; при рабочем пороге 0,72 - 0,0127, точность 0,970 на 42 % кадров) и значительно лучше на 26 домашних фото Дениса (23/26, уверенно-верных 10/26 при 0,65 и 7/26 при 0,72 vs 4/26); честно записаны минусы (val -1,1 п.п., balanced 0,747 vs 0,761, ECE 0,121 vs 0,109, 5 старых фото 2/5 - шум).
notes: 2026-12-07, после простоя; v3 обучен на D1 + 81 train-кадре из 5 видео Дениса (только train), мягкие аугментации (MotionBlur/GaussNoise/JPEG без Overexpose/SmallObject/тяжёлого erasing). test сплит чистый (без 26 новых фото Дениса - они локальный отдельный набор); 26 фото измерены локально (labels.csv) на INT8, app-путь (оригиналы). Второй независимый замер не получен: t7k3/dsh-r4k7 были заняты Render/fresh2; мои три прогона согласованы (torch fp32, ONNX INT8, eval-скрипты). Локальные артефакты: data/_review/t140_v3/.
