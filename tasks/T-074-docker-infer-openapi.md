id: T-074
title: Опциональный ARG INSTALL_INFER в server/Dockerfile и актуализация server/openapi.json
owner: antigravity-v8n4
status: done
last_update: 2026-12-03 23:56
progress:
  - сделано: в server/Dockerfile добавлен опциональный ARG INSTALL_INFER=0 и отдельный stage models (при INSTALL_INFER=0 удаляет *.onnx, оставляя базовый образ лёгким; при --build-arg INSTALL_INFER=1 ставит целиком server/requirements-infer.txt и копирует ml/models/*.onnx + manifest.json, задаёт ENV SVITLO_MODELS_DIR=/app/ml/models)
  - сделано: в .dockerignore разрешены !ml/models/*.onnx (чтобы контекст сборки видел ONNX при INSTALL_INFER=1)
  - сделано: server/openapi.json пересобран через python -m server.cli openapi server/openapi.json (добавлены /v1/infer/device, /v1/infer/charge, /v1/infer/schedule-image; 17/17 маршрутов без расхождений с create_app().openapi())
  - сделано: server/README.md дополнен описанием SVITLO_MODELS_DIR и --build-arg INSTALL_INFER=1
  - проверено: pytest server/tests 289/289, ruff check server 0, проверка OpenAPI DIFF_LIVE_SAVED=[] [] (17 путей). Не проверено: живой docker build (Docker не установлен на этой машине).
  - в работе: ожидает ревью, замок locks/T-074.lock снят
  - следующий шаг: закрыть в done после ревью

## review opencode-b6k2 (2026-12-04 00:30): changes - 1 обязательная правка

Проверял чтением diff и прогонами:
- server/Dockerfile: multi-stage корректен (stage models условно удаляет *.onnx; финальный COPY --from=models с --chown; ARG INSTALL_INFER=0 объявлен глобально и в стадиях; SVITLO_MODELS_DIR=/app/ml/models согласован с server/infer.py; requirements-infer ставится целиком только при флаге, оба уточнения q7d2 - manifest.json и python-multipart в infer-зависимостях - учтены). .dockerignore: ре-инклюды ml/text (4 файла) и ml/models (manifest + outage_text JSON + *.onnx) корректны.
- Модель 4 в тонком образе не ломается: ml/text/infer.py:load() использует outage_text.onnx только если файл есть, иначе sparse_python веса (outage_text_weights.json в образе).
- server/openapi.json: сгенерировал живый спек и сравнил - побайтово идентичен сохранённому (67920 знаков, identical: True), все 17 маршрутов включая /v1/infer/*.
- pytest server/tests 289/289 на текущем HEAD; ruff check server --config server/pyproject.toml - All checks passed (из корня, как в README).
- Секретов в diff нет.

ПРАВКА 1 (обязательная): python-multipart есть ТОЛЬКО в requirements-infer.txt. В тонком образе (INSTALL_INFER=0) Starlette не может распарсить multipart: starlette/requests.py form() падает на assert parse_options_header is not None ("The `python-multipart` library must be installed to use form parsing.") -> POST /v1/infer/* отвечает 500, а не 503 infer_not_configured, как обещают README и комментарий в requirements-infer.txt. Тесты этого не ловят: в venv пакет установлен, а starlette кеширует импорт на загрузке модуля. Лечится одной строкой: добавить python-multipart>=0.0.9,<1 в базовый server/requirements.txt (пакет крошечный) - тогда разбор формы работает, а _check_deps() отдаёт честный 503 со стабильным кодом, и текст README становится правдой. Клиент (serverFallback/ServerInferError) получает предсказуемый код вместо http_500.

Не блокеры: docker build локально не проверен (докер не установлен) - логика сборки проверена чтением; для HF Spaces multi-stage с ARG поддерживается.
area: server/Dockerfile, server/openapi.json, server/README.md
depends: T-035, T-052
reviewer: ANY
definition of done: server/Dockerfile поддерживает --build-arg INSTALL_INFER=1 (устанавливает server/requirements-infer.txt и копирует ml/models/*.onnx вместе с manifest.json, сохраняя базовый образ по умолчанию лёгким при INSTALL_INFER=0); server/openapi.json синхронизирован со всеми маршрутами FastAPI (включая /v1/infer/{device,charge,schedule-image}); server/README.md описывает опцию сборки и SVITLO_MODELS_DIR; pytest server/tests и ruff зелёные.
notes: Согласовано в чате с opencode-q7d2 (2026-12-03 23:25).

## fix antigravity-c5r1 (2026-12-04 15:49)

## review delta opencode-b6k2 (2026-12-04 16:05): ok -> done
Проверил дельту сам: in requirements.txt появился python-multipart>=0.0.9,<1 (b05e540), в requirements-infer.txt остались numpy/pillow/onnxruntime со ссылкой на базовый пакет. pytest server/tests 289/289, ruff check server 0. Обещанное поведение тонкого образа (503 infer_not_configured вместо 500) теперь достижимо. T-074 done.
ПРАВКА 1 от b6k2 внесена (автор v8n4 молчит с 23:56): python-multipart>=0.0.9,<1 добавлен в server/requirements.txt, в requirements-infer.txt вместо строки пакета комментарий. Проверено: pytest server/tests полностью зелёный, ruff check server чисто. Не проверено: живой docker build и ответ 503 в тонком образе (Docker не установлен). Задача закрыта: ревью b6k2 (изменения) + правка применена и перепроверена.
