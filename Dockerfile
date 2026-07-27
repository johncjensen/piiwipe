# syntax=docker/dockerfile:1

# ---------- Frontend build ----------
FROM node:22-alpine AS frontend-build
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci || npm install
COPY frontend/ ./
RUN npm run build

# ---------- Dev image (API only, hot reload) ----------
FROM python:3.12-slim-bookworm AS dev
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIIWIPE_DATA_DIR=/data \
    PIIWIPE_PLAYBOOKS_DIR=/app/playbooks

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md ./
COPY backend/ ./backend/
COPY playbooks/ ./playbooks/

RUN pip install --no-cache-dir --upgrade pip setuptools wheel \
    && pip install --no-cache-dir -e ".[dev]"

RUN mkdir -p /data && useradd --create-home --uid 1000 piiwipe \
    && chown -R piiwipe:piiwipe /data /app
USER piiwipe
VOLUME ["/data"]
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--app-dir", "/app/backend", "--host", "0.0.0.0", "--port", "8000", "--reload"]

# ---------- Production runtime ----------
# Browsers are preinstalled; Python on Jammy base is 3.10 (see requires-python).
FROM mcr.microsoft.com/playwright/python:v1.49.1-jammy AS production

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIIWIPE_DATA_DIR=/data \
    PIIWIPE_PLAYBOOKS_DIR=/app/playbooks \
    PIIWIPE_DEBUG=false \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    PYTHONPATH=/app/backend \
    TZ=UTC \
    DEBIAN_FRONTEND=noninteractive

# Stay root at runtime: Unraid bind-mounts /data with host ownership that
# image USER pwuser cannot write. Entrypoint fixes permissions on start.
USER root

COPY pyproject.toml README.md ./
COPY backend/ ./backend/
COPY playbooks/ ./playbooks/
COPY --from=frontend-build /frontend/build ./backend/app/static
COPY docker-entrypoint.sh /docker-entrypoint.sh

# Pre-seed tzdata so apt never waits for interactive "Geographic area:" prompts.
RUN ln -snf /usr/share/zoneinfo/UTC /etc/localtime \
    && echo UTC > /etc/timezone \
    && apt-get update \
    && apt-get install -y --no-install-recommends tzdata \
    && dpkg-reconfigure -f noninteractive tzdata \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir --upgrade pip setuptools wheel \
    && pip install --no-cache-dir . \
    && mkdir -p /data/evidence /data/logs \
    && chmod +x /docker-entrypoint.sh \
    && chmod -R a+rX /app

VOLUME ["/data"]
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health')"

ENTRYPOINT ["/docker-entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--app-dir", "/app/backend", "--host", "0.0.0.0", "--port", "8000"]
