# Production container for the Svitlo-Planer FastAPI backend.
# Compatible with Hugging Face Spaces (Docker CPU, port 7860, non-root uid 1000)
# as well as standard container hosts.
#
# Build from the repository root:
#   docker build -f server/Dockerfile -t svitlo-server .
# Run locally:
#   docker run --rm -p 7860:7860 -e SVITLO_SCHEDULER=1 svitlo-server
# With persistent SQLite storage:
#   docker run --rm -p 7860:7860 -v svitlo-data:/data -e SVITLO_DB=/data/svitlo.db svitlo-server

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=7860 \
    SVITLO_SCHEDULER=1

WORKDIR /app

RUN useradd --create-home --uid 1000 svitlo \
    && mkdir -p /tmp/svitlo \
    && chown -R svitlo:svitlo /app /tmp/svitlo

COPY server/requirements.txt ./server/requirements.txt
RUN pip install --no-cache-dir -r server/requirements.txt

COPY --chown=svitlo:svitlo server ./server
# Pure-Python Model 4 (outage_text) inference (~1.25 MB, zero extra pip packages).
COPY --chown=svitlo:svitlo ml/text/__init__.py ml/text/features.py ml/text/entities.py ml/text/infer.py ./ml/text/
COPY --chown=svitlo:svitlo ml/models/outage_text_vocab.json ml/models/outage_text_weights.json ml/models/manifest.json ./ml/models/

USER svitlo

EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"7860\")}/v1/health', timeout=3).read()"

# Starts uvicorn via server.cli serve, which disables access_log so client IPs are never logged.
# Uses /data/svitlo.db automatically when a writable persistent /data mount exists; otherwise /tmp/svitlo/svitlo.db.
CMD ["sh", "-c", "if [ -z \"${SVITLO_DB:-}\" ]; then if [ -d /data ] && [ -w /data ]; then export SVITLO_DB=/data/svitlo.db; else export SVITLO_DB=/tmp/svitlo/svitlo.db; fi; fi; exec python -m server.cli serve --host 0.0.0.0 --port \"${PORT:-7860}\""]
