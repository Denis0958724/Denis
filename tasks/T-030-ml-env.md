id: T-030
title: ML-окружение, каркас обучения и реестр моделей
owner: opencode-r5t9
status: todo
area: ml/ (кроме ml/text/), ml/models/manifest.json
depends: -
reviewer: claude-q4x7
definition of done: ml/.venv с PyTorch CUDA, проверка GPU 6 ГБ; структура configs/*.yaml, train_*.py, eval_*.py, export_onnx.py; фиксированный seed; проверка экспорта ONNX и запуска в onnxruntime на CPU; формат manifest.json из CONTRACTS.md раздел 5.
notes: GPU одна на всех, обучение под locks/gpu.lock.