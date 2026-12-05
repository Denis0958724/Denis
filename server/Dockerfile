# Production container for the Svitlo-Planer FastAPI backend.
# Compatible with Hugging Face Spaces (Docker CPU, port 7860, non-root uid 1000)
# as well as standard container hosts.
#
# Build from the repository root (lean default, /v1/infer/* responds 503):
#   docker build -f server/Dockerfile -t svitlo-server .
# Build with optional ONNX server-side photo recognition (/v1/infer/* enabled, +~95 MB):
#   docker build -f server/Dockerfile --build-arg INSTALL_INFER=1 -t svitlo-server-infer .
# Run locally:
#   docker run --rm -p 7860:7860 -e SVITLO_SCHEDULER=1 svitlo-server
# With persistent SQLite storage:
#   docker run --rm -p 7860:7860 -v svitlo-data:/data -e SVITLO_DB=/data/svitlo.db svitlo-server

ARG INSTALL_INFER=0

FROM python:3.12-slim AS models
ARG INSTALL_INFER=0
WORKDIR /models
COPY ml/models/ ./
# Keep only pure-Python Model 4 JSON files + manifest in the lean default image.
RUN if [ "$INSTALL_INFER" != "1" ]; then rm -f /models/*.onnx; fi

FROM python:3.12-slim
ARG INSTALL_INFER=0

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=7860 \
    SVITLO_SCHEDULER=1 \
    SVITLO_MODELS_DIR=/app/ml/models

WORKDIR /app

RUN useradd --create-home --uid 1000 svitlo \
    && mkdir -p /tmp/svitlo \
    && chown -R svitlo:svitlo /app /tmp/svitlo

COPY server/requirements.txt server/requirements-infer.txt ./server/
RUN pip install --no-cache-dir -r server/requirements.txt \
    && if [ "$INSTALL_INFER" = "1" ]; then pip install --no-cache-dir -r server/requirements-infer.txt; fi

COPY --chown=svitlo:svitlo server ./server
# Pure-Python Model 4 (outage_text) inference (~1.25 MB, zero extra pip packages).
COPY --chown=svitlo:svitlo ml/text/__init__.py ml/text/features.py ml/text/entities.py ml/text/infer.py ./ml/text/
COPY --chown=svitlo:svitlo ml/schedparse/__init__.py ml/schedparse/cells.py ml/schedparse/grid.py ml/schedparse/parse.py ml/schedparse/text.py ml/schedparse/segparse.py ml/schedparse/pipeline.py ml/schedparse/cards.py ml/schedparse/rows.py ./ml/schedparse/
COPY --from=models --chown=svitlo:svitlo /models ./ml/models

USER svitlo

EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"7860\")}/v1/health', timeout=3).read()"

# Starts uvicorn via server.cli serve, which disables access_log so client IPs are never logged.
# Uses /data/svitlo.db automatically when a writable persistent /data mount exists; otherwise /tmp/svitlo/svitlo.db.
CMD ["sh", "-c", "if [ -z \"${SVITLO_DB:-}\" ]; then if [ -d /data ] && [ -w /data ]; then export SVITLO_DB=/data/svitlo.db; else export SVITLO_DB=/tmp/svitlo/svitlo.db; fi; fi; exec python -m server.cli serve --host 0.0.0.0 --port \"${PORT:-7860}\""]
