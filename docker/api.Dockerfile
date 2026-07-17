# Build stage: resolve locked dependencies into a self-contained virtualenv.
FROM ghcr.io/astral-sh/uv:python3.14-bookworm-slim AS builder

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project

# Runtime stage: no build tooling, no lockfiles, non-root user.
FROM python:3.14-slim-bookworm AS runtime

RUN groupadd --system app && useradd --system --gid app --no-create-home app

WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
COPY backend/src /app/backend/src
COPY backend/alembic /app/backend/alembic
COPY alembic.ini /app/alembic.ini

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONPATH=/app/backend/src \
    PYTHONUNBUFFERED=1

USER app
EXPOSE 8000

# Apply pending migrations, then serve. Single-replica deployments only;
# split the migration step out before scaling horizontally.
CMD ["sh", "-c", "alembic -c /app/alembic.ini upgrade head && exec uvicorn cybersentinel_api.main:app --host 0.0.0.0 --port 8000"]
