# syntax=docker/dockerfile:1
# Installs hash-pinned requirements exported from backend/uv.lock
# (regenerate with: cd backend && uv export --frozen --no-dev --no-emit-project -o requirements.txt).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY backend/requirements.txt backend/requirements-dev.txt ./

ARG INSTALL_DEV=false
# Optional build secret "extra_ca": a CA bundle for building behind a TLS-intercepting proxy.
RUN --mount=type=secret,id=extra_ca,required=false \
    if [ -s /run/secrets/extra_ca ]; then export PIP_CERT=/run/secrets/extra_ca; fi \
    && pip install --require-hashes -r requirements.txt \
    && if [ "$INSTALL_DEV" = "true" ]; then pip install --require-hashes -r requirements-dev.txt; fi

COPY backend/ ./

# Volumes mounted here start with these owners (uploads, collected static files).
RUN useradd --system --uid 1000 --create-home sehati \
    && mkdir -p /app/staticfiles /data/media \
    && chown -R sehati /app /data
USER sehati

EXPOSE 8000
# ASGI (HTTP + WebSockets): gunicorn manages uvicorn workers.
CMD ["gunicorn", "config.asgi:application", "-k", "uvicorn_worker.UvicornWorker", "--bind", "0.0.0.0:8000", "--workers", "3", "--access-logfile", "-"]
