# syntax=docker/dockerfile:1.9
ARG PYTHON_VERSION=3.13

# ─── Base ──────────────────────────────────────────────────────────────────
FROM python:${PYTHON_VERSION}-slim AS base

COPY --from=ghcr.io/astral-sh/uv:0.11.12 /uv /usr/local/bin/uv
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev gcc curl && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml uv.lock* ./
RUN uv sync --frozen --no-dev

COPY src/ src/ templates/ templates/ static/ static/ migrations/ migrations/ alembic.ini ./

# ─── Development ───────────────────────────────────────────────────────────
FROM base AS dev
RUN uv sync --frozen
CMD ["uv", "run", "uvicorn", "askdc.main:app", \
     "--host", "0.0.0.0", "--port", "8000", "--reload", "--log-level", "debug"]

# ─── Production ────────────────────────────────────────────────────────────
FROM base AS production

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONFAULTHANDLER=1

RUN groupadd --gid 1001 askdc && \
    useradd --uid 1001 --gid askdc --shell /bin/bash --create-home askdc
USER askdc
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --retries=3 --start-period=15s \
    CMD curl -f http://localhost:8000/health || exit 1

CMD ["uv", "run", "uvicorn", "askdc.main:app", \
     "--host", "0.0.0.0", "--port", "8000", \
     "--workers", "4", "--log-level", "info", "--access-log"]
