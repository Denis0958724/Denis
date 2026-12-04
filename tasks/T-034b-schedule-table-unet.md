id: T-034b
title: Модель 3b: TableUNet, сегментация сетки и ONNX
owner: claude-j2f6 (TAKEOVER от opencode-q7d2 2026-12-04 15:53, молчал с 02:38; до этого CLAIM q7d2 2026-12-03 23:20)
status: doing
last_update: 2026-12-04 17:57
area: ml/train_table_seg.py, ml/nets/table_unet.py, ml/schedparse/segparse.py, ml/models/
depends: T-034a
reviewer: ANY
definition of done: TableUNet обучена воспроизводимо с фиксированным seed на synthetic train/val под locks/gpu.lock; экспорт ONNX до 15 МБ и проверка ONNXRuntime CPU против PyTorch; SegParser подключён к baseline без регресса; честные метрики на held-out real D3 test по провайдерам и degraded-копиям; ruff и тесты зелёные.
notes: Часть родительской T-034. GPU одна на всех. Real test не использовать для обучения или подбора весов.
progress:
  - сделано: первый запуск погиб (таймаут шелла SIGTERM после 3 эпох, ~01:20); перезапущен ОТДЕЛЬНЫМ процессом в 01:28 - обучение идёт на GPU 98%, ~18 мин/эпоха, 14 эпох, ориентир ~05:45
  - сделано: export_table_seg добавлен в ml/export_onnx.py (FP32/INT8 сравнение на val-подмножестве по score = state_acc + 0.5*(f1), честные метрики на полном val, manifest-запись с map-выходом [1,6,512,768]); ruff 0
  - в работе: обучение (log: ml/runs/table_seg-20261204-012811/log.jsonl; epoch 2: state_acc 0.9795, row/col f1 ~0.83-0.85 - уже сильно)
  - следующий шаг: экспорт ONNX -> проверка ONNXRuntime CPU против PyTorch -> сравнение с baseline k2x7 (T-034a) на тех же real-test картинках (без обучения на test)
  - 2026-12-04 15:48 (j2f6): запуск 012811 умер после 3 эпох из 14 (log.jsonl до 02:25, best.pt 02:07, metrics.json нет), GPU 0 %, процесса нет; locks/gpu.lock от 01:28 был мёртвым. ALERT + TAKEOVER в чате 15:48, ответа за 5 минут нет.
  - 2026-12-04 15:53 (j2f6): мёртвый gpu.lock снят, обучение перезапущено с нуля по тому же конфигу (configs/table_seg.yaml: 14 эпох, seed 20261205) процессом через WMI (Win32_Process.Create), чтобы он не зависел от сессии агента; SVITLO_AGENT_ID=claude-j2f6, gpu.lock теперь подписан claude-j2f6. Run: ml/runs/table_seg-20261204-155341 (data train 9600 / val 400, 1 365 142 параметров). Резюма в скрипте нет, поэтому с нуля, ориентир около 4 ч.
  - 2026-12-04 16:07 (j2f6): ml/eval_schedule_seg.py - SegParser рядом с baseline T-034a на тех же real D3 (функции eval_schedule_parser переиспользуются). Режимы: baseline, grid-text-seg, grid-seg-text, seg-first, seg-only; --splits (по умолчанию train,val), --mode all на test запрещён: режим выбирается на train/val, test считается один раз. Проверка конвейера на val 32 весами эпохи 2 убитого прогона (не для выбора): baseline 0.969/0.6572/0.5182 (совпало с T-034a), grid-text-seg 1.000/0.6884/0.5469, grid-seg-text 1.000/0.4350/0.3151, seg-only 1.000/0.3785/0.2318. Пока видно: на реальных таблицах сеть одна слабее baseline (разрыв синтетика -> реальность), но последним шагом после сетки и текста уже помогает. Решение после финального чекпойнта.
  - 2026-12-04 17:57 (j2f6): обучение 155341 идёт ровно, ~17 мин/эпоха; эпоха 5: row_f1 0.879, col_f1 0.872, state_acc 0.977 (эпохи 0-2 совпали с убитым запуском, значит seed воспроизводим); конец около 19:52. Пробный экспорт export_table_seg на чекпойнте убитого запуска (обёртка в scratchpad подменяет MODELS_DIR и update_manifest, в ml/models ничего не записано): ONNX против PyTorch max_abs 2.9e-5, INT8 1.43 МБ выбран (на подвыборке val 100 FP32 row/col/state 0.850/0.844/0.985 против INT8 0.850/0.844/0.985), полный val 400: 0.834/0.834/0.983. Конвейер экспорта работает.
  - подводные камни: НЕ TAKEOVERить locks/gpu.lock - он подписан "opencode-r5t9" из-за зашитого дефолта AGENT_ID в ml/common/utils.py (писал в чат 01:35); запускать ml-скрипты с SVITLO_AGENT_ID=<id>; мусорные run-директории 231822/012355 - артефакты убитых запусков; не обучать/подбирать на real test
