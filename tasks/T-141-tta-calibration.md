id: T-141
title: device_type: TTA и калибровка уверенности (temperature scaling) - замер и, при выигрыше, интеграция
owner: opencode-p4v9
status: review
last_update: 2026-12-06 12:28
area: ml/eval_device_type_acceptance.py (новый), docs/models/device_type.md
depends: T-031 (модель 1), T-140 (переобучение) - не блокировало
reviewer: ANY (не я)
definition of done: на чистом val/test и на фото Дениса (только test) измерены baseline, hflip-TTA и temperature scaling (температура только с val): top-1, top-3, ECE, полосы уверенности, уверенно-неверные; правило N-18 проверено; при выигрыше - интеграция, при отсутствии - честный отказ с числами. ВЫПОЛНЕНО: выигрыша, доказуемого правилом N-18, нет -> интеграции нет.
notes:
  - SUPERVISOR 12:06, п.1: "test-time augmentation; калибровка (temperature scaling)". T-140 (r3t7) - аугментации обучения, T-139 (j2f6) - UX top-3 ниже порога.
  - Фото Дениса лежат в D1 как split=test (проверено по manifest.csv: 5 строк processed/own, все test) - правило "только test" соблюдено, скрипт это проверяет и отказывается считать при нарушении.
progress:
  - 2026-12-06 12:12 (opencode-p4v9): задача создана, замок locks/T-141.lock.
  - 2026-12-06 12:25 (opencode-p4v9): написан ml/eval_device_type_acceptance.py. Прогон на shipped device_type.onnx, чистый test 314: baseline top-1 0.7484 / top-3 0.9236 / ECE 0.1080 / уверенно-неверных 0.0446; hflip-TTA 0.7739 / 0.9236 / 0.1337 / 0.0382; калибровка T=0.75 0.7484 / 0.9236 / 0.0558 / 0.0796; TTA+калибровка 0.7739 / 0.9236 / 0.0627 / 0.0892. На val hflip-TTA ХУЖЕ baseline по top-1 (0.7316 -> 0.7132, n=272) - эффект TTA в пределах шума. Калибровка отклонена правилом N-18: ECE лучше, но уверенно-неверных вдвое больше (val 0.0441 -> 0.1103).
  - Ни один вариант не поднимает фото Дениса выше 0,65 (baseline 0,27-0,42, калибровка 0,35-0,54): шкалой не лечится, нужны T-139 и T-140.
  - Решение: в приложение/сервер НЕ интегрирую (нет доказанного выигрыша, TTA удваивает инференс). Карточка device_type.md дополнена разделом T-141. Числа: data/_review/p4v9/device_type_acceptance.json (вне git). Повторить: `cd ml; .venv/Scripts/python.exe eval_device_type_acceptance.py --onnx models/device_type.onnx`.
