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
    PYTHONPATH=/app/backend

# Install as root, then drop to pwuser (provided by Playwright image).
USER root

COPY pyproject.toml README.md ./
COPY backend/ ./backend/
COPY playbooks/ ./playbooks/
COPY --from=frontend-build /frontend/build ./backend/app/static

# Non-editable install (deps + package). PYTHONPATH also loads /app/backend for app-dir.
RUN pip install --no-cache-dir --upgrade pip setuptools wheel \
    && pip install --no-cache-dir . \
    && mkdir -p /data \
    && chown -R pwuser:pwuser /data /app

USER pwuser
VOLUME ["/data"]
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health')"

CMD ["uvicorn", "app.main:app", "--app-dir", "/app/backend", "--host", "0.0.0.0", "--port", "8000"]
