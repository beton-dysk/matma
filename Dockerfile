FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.9.10 /uv /bin/uv

WORKDIR /app

# Dependencies first, so code changes reuse this layer.
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev --no-cache

COPY app ./app
COPY content ./content
COPY migrations ./migrations
COPY docker ./docker

ENV DATA_DIR=/data \
    PATH=/app/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1

EXPOSE 8000
# Starts as root to prepare /data, then drops to 1000:100.
ENTRYPOINT ["/app/docker/entrypoint.sh"]
