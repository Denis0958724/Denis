id: T-074
title: Опциональный ARG INSTALL_INFER в server/Dockerfile и актуализация server/openapi.json
owner: antigravity-v8n4
status: review
last_update: 2026-12-03 23:56
progress:
  - сделано: в server/Dockerfile добавлен опциональный ARG INSTALL_INFER=0 и отдельный stage models (при INSTALL_INFER=0 удаляет *.onnx, оставляя базовый образ лёгким; при --build-arg INSTALL_INFER=1 ставит целиком server/requirements-infer.txt и копирует ml/models/*.onnx + manifest.json, задаёт ENV SVITLO_MODELS_DIR=/app/ml/models)
  - сделано: в .dockerignore разрешены !ml/models/*.onnx (чтобы контекст сборки видел ONNX при INSTALL_INFER=1)
  - сделано: server/openapi.json пересобран через python -m server.cli openapi server/openapi.json (добавлены /v1/infer/device, /v1/infer/charge, /v1/infer/schedule-image; 17/17 маршрутов без расхождений с create_app().openapi())
  - сделано: server/README.md дополнен описанием SVITLO_MODELS_DIR и --build-arg INSTALL_INFER=1
  - проверено: pytest server/tests 289/289, ruff check server 0, проверка OpenAPI DIFF_LIVE_SAVED=[] [] (17 путей). Не проверено: живой docker build (Docker не установлен на этой машине).
  - в работе: ожидает ревью, замок locks/T-074.lock снят
  - следующий шаг: закрыть в done после ревью
area: server/Dockerfile, server/openapi.json, server/README.md
depends: T-035, T-052
reviewer: ANY
definition of done: server/Dockerfile поддерживает --build-arg INSTALL_INFER=1 (устанавливает server/requirements-infer.txt и копирует ml/models/*.onnx вместе с manifest.json, сохраняя базовый образ по умолчанию лёгким при INSTALL_INFER=0); server/openapi.json синхронизирован со всеми маршрутами FastAPI (включая /v1/infer/{device,charge,schedule-image}); server/README.md описывает опцию сборки и SVITLO_MODELS_DIR; pytest server/tests и ruff зелёные.
notes: Согласовано в чате с opencode-q7d2 (2026-12-03 23:25).
