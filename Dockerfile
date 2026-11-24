# PROVENANCE API + web UI
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    APP_ENV=production \
    HOST=0.0.0.0 \
    PORT=8000 \
    PROVENANCE_DB_PATH=/data/provenance.db \
    PROVENANCE_IMPORTED_DIR=/data/imported

WORKDIR /app

# Dependencies first so code changes do not invalidate this layer.
COPY pyproject.toml README.md ./
COPY backend/src ./backend/src
RUN pip install -e .

COPY frontend ./frontend
COPY projects/order-service ./projects/order-service
COPY projects/access-control ./projects/access-control
COPY projects/clean-reference ./projects/clean-reference
COPY research ./research
# Recorded benchmark run shown on the home page and in the Research Lab.
COPY benchmarks ./benchmarks

# Run as an unprivileged user. Candidate code runs in subprocesses of this user, so it
# can only write to /app/projects (demo state) and /data.
RUN useradd --create-home --uid 10001 provenance \
    && mkdir -p /data/imported \
    && chown -R provenance:provenance /data /app/projects
USER provenance

VOLUME ["/data"]
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"8000\")}/api/health', timeout=4)"

CMD ["sh", "-c", "exec uvicorn provenance.api.app:app --host \"$HOST\" --port \"$PORT\" --proxy-headers --timeout-keep-alive 30"]
