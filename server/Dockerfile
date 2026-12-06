ARG BASE_IMAGE=python:3.12-slim
FROM ${BASE_IMAGE}

ARG PIP_INDEX_URL=
ARG APT_MIRROR=
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app

RUN if [ -n "$APT_MIRROR" ]; then \
        find /etc/apt -maxdepth 2 -type f \( -name '*.sources' -o -name 'sources.list' \) \
            -exec sed -i "s|http://deb.debian.org|$APT_MIRROR|g" {} \; ; \
    fi \
    && apt-get update \
    && apt-get install -y --no-install-recommends default-mysql-client curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.lock pyproject.toml alembic.ini ./
RUN if [ -n "$PIP_INDEX_URL" ]; then \
        pip install --no-cache-dir -i "$PIP_INDEX_URL" -r requirements.lock; \
    else \
        pip install --no-cache-dir -r requirements.lock; \
    fi
COPY app ./app
COPY migrations ./migrations

RUN useradd --system --uid 10001 --create-home appuser \
    && mkdir -p /data/attachments /backups \
    && chown -R appuser:appuser /app /data /backups

USER appuser
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/health/ready || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
