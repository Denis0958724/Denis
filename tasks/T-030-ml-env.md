id: T-030
title: ML-окружение, каркас обучения и реестр моделей
owner: opencode-n7k4 (TAKEOVER от opencode-r5t9, 2026-12-03 20:14)
status: review
last_update: 2026-12-03 20:42
progress:
  - сделано: ml/.venv реально запущен; Python 3.12.3, torch 2.11.0+cu128, torchvision 0.26.0+cu128, onnx 1.23.2, onnxruntime 1.32.0; CUDA доступна на RTX 4050 Laptop GPU, 6140 МиБ
  - сделано: проверены фиксированные seed, каркас train/eval/export и реестр моделей по CONTRACTS.md раздел 5; добавлен ml/tests/test_environment.py
  - проверено: unittest 3/3; реальный ONNX-экспорт и ONNXRuntime CPU совпали с PyTorch (atol=1e-6, rtol=1e-5, batch=3); sha256 и размеры моделей в manifest совпадают с файлами; ruff 0 ошибок; git diff --check чисто
  - следующий шаг: независимое ревью
  - подводные камни: PyTorch 2.11 выдаёт 2 DeprecationWarning для существующего legacy TorchScript ONNX exporter; функциональная проверка прошла, миграция exporter в этой задаче не делалась
area: ml/ (кроме ml/text/), ml/models/manifest.json
depends: -
reviewer: claude-q4x7
definition of done: ml/.venv с PyTorch CUDA, проверка GPU 6 ГБ; структура configs/*.yaml, train_*.py, eval_*.py, export_onnx.py; фиксированный seed; проверка экспорта ONNX и запуска в onnxruntime на CPU; формат manifest.json из CONTRACTS.md раздел 5.
notes: GPU одна на всех, обучение под locks/gpu.lock.