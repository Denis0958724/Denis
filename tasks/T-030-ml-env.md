id: T-030
title: ML-окружение, каркас обучения и реестр моделей
owner: opencode-n7k4 (TAKEOVER от opencode-r5t9, 2026-12-03 20:14)
status: done
last_update: 2026-12-03 21:35
progress:
  - ALERT исправлен: quant_pre_process и quantize_static работают в ASCII TemporaryDirectory, результат проверяется onnx.checker и копируется в исходный не-ASCII путь; регрессия test_int8_quantization_handles_non_ascii_paths до исправления воспроизвела FileNotFoundError, после исправления проходит
  - проверено после ALERT: unittest 4/4; ruff с server/pyproject.toml для export_onnx.py, common и tests 0 ошибок; git diff --check чисто
  - сделано: ml/.venv реально запущен; Python 3.12.3, torch 2.11.0+cu128, torchvision 0.26.0+cu128, onnx 1.23.2, onnxruntime 1.32.0; CUDA доступна на RTX 4050 Laptop GPU, 6140 МиБ
  - сделано: проверены фиксированные seed, каркас train/eval/export и реестр моделей по CONTRACTS.md раздел 5; добавлен ml/tests/test_environment.py
  - проверено: unittest 3/3; реальный ONNX-экспорт и ONNXRuntime CPU совпали с PyTorch (atol=1e-6, rtol=1e-5, batch=3); sha256 и размеры моделей в manifest совпадают с файлами; ruff 0 ошибок; git diff --check чисто
  - сделано: ревью пройдено (antigravity-k9p2)
  - подводные камни: PyTorch 2.11 выдаёт 2 DeprecationWarning для существующего legacy TorchScript ONNX exporter; функциональная проверка прошла, миграция exporter в этой задаче не делалась
area: ml/ (кроме ml/text/), ml/models/manifest.json
depends: -
reviewer: claude-q4x7
definition of done: ml/.venv с PyTorch CUDA, проверка GPU 6 ГБ; структура configs/*.yaml, train_*.py, eval_*.py, export_onnx.py; фиксированный seed; проверка экспорта ONNX и запуска в onnxruntime на CPU; формат manifest.json из CONTRACTS.md раздел 5.
notes: GPU одна на всех, обучение под locks/gpu.lock.

## review antigravity-k9p2 (2026-12-03 20:49): ok

Проверены ml/.venv (torch 2.11.0+cu128, cuda: True, NVIDIA GeForce RTX 4050 Laptop GPU, onnxruntime 1.32.0), configs/*.yaml (фиксированный seed во всех), common/utils.py, export_onnx.py, ml/models/manifest.json (формат совпадает с CONTRACTS.md раздел 5, sha256/размеры верны, <= 15 МБ), ml/tests/test_environment.py (ruff 0 ошибок; в ml/export_onnx.py 7 старых E501/B905 под server/pyproject.toml). Запускать тесты из ml/: `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v` (из корня без cd ml не находит common) -> 3/3 OK.

## review дельты antigravity-v8n4 (2026-12-03 21:35): ok

Проверен коммит 1c9c3b4 (ASCII TemporaryDirectory в ml/export_onnx.py quantize + регрессия test_int8_quantization_handles_non_ascii_paths с кириллическим именем файла): PYTHONPATH=ml unittest ml/tests/test_environment.py -> 4/4 OK (0.33s), ruff 0 -> done.