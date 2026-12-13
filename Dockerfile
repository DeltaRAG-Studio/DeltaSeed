# --- Stage 1: build the SPA -------------------------------------------------
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/pnpm-lock.yaml frontend/pnpm-workspace.yaml ./
RUN corepack enable && pnpm install --frozen-lockfile
COPY frontend/ ./
RUN pnpm build

# --- Stage 2: runtime -------------------------------------------------------
FROM python:3.12-slim AS runtime
ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    STACKSPROUT_HOST=0.0.0.0 \
    STACKSPROUT_PORT=8000 \
    STACKSPROUT_STORAGE_BACKEND=sqlite \
    STACKSPROUT_SQLITE_PATH=/data/stacksprout.db \
    STACKSPROUT_CAS_DIR=/data/blobs
WORKDIR /app

COPY pyproject.toml README.md ./
COPY src/ ./src/
RUN pip install --no-cache-dir .

# Built SPA is served by the API on the same origin.
COPY --from=web /web/dist ./frontend/dist

RUN mkdir -p /data && useradd -m -u 10001 appuser && chown -R appuser /data /app
USER appuser
VOLUME ["/data"]
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/system/health').status==200 else 1)"

CMD ["stacksprout-api"]
