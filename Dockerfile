# syntax=docker/dockerfile:1.7
# Multi-stage build: SPA bundle -> Python wheel install -> runtime.
# `--target development` keeps source mounted and reload enabled.

ARG NODE_VERSION=22
ARG PYTHON_VERSION=3.12

# --- Stage 1: build the SPA -------------------------------------------------
FROM node:${NODE_VERSION}-alpine AS frontend
WORKDIR /web
COPY frontend/package.json frontend/pnpm-lock.yaml frontend/pnpm-workspace.yaml ./
RUN corepack enable && pnpm install --frozen-lockfile
COPY frontend/ ./
RUN pnpm build

# --- Stage 2: install the backend with uv -----------------------------------
FROM python:${PYTHON_VERSION}-slim AS application
ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1

COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /usr/local/bin/uv

WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
# Dependency layer only: rebuilds whenever the lockfile changes.
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-install-project --no-dev --extra postgres --extra redis

COPY src/ ./src/
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --extra postgres --extra redis

ENV PATH="/app/.venv/bin:$PATH" \
    DELTASEED_HOST=0.0.0.0 \
    DELTASEED_PORT=8000 \
    DELTASEED_STORAGE_BACKEND=sqlite \
    DELTASEED_SQLITE_PATH=/data/deltaseed.db \
    DELTASEED_CAS_DIR=/data/blobs

# --- Stage 3: runtime -------------------------------------------------------
FROM application AS runtime
COPY --from=frontend /web/dist ./frontend/dist
RUN mkdir -p /data && useradd -m -u 10001 appuser && chown -R appuser /data /app
USER appuser
VOLUME ["/data"]
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/system/health').status==200 else 1)"

CMD ["deltaseed-api"]

# --- Stage 4: development ---------------------------------------------------
FROM application AS development
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --extra postgres --extra redis
ENV PATH="/app/.venv/bin:$PATH" DELTASEED_SQLITE_PATH=/app/data/deltaseed.db
EXPOSE 8000
CMD ["uvicorn", "deltaseed.interfaces.api:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
