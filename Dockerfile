FROM node:24-bookworm-slim AS ui
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ .
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 APP_ENV=production \
    AUTO_MIGRATE=false AUTO_SEED=false ENABLE_EVAL_API=false \
    FRONTEND_DIST_DIR=/srv/frontend/dist
WORKDIR /srv/backend
COPY backend/requirements.txt backend/requirements-postgres.txt ./
RUN pip install --no-cache-dir -r requirements-postgres.txt && useradd --system --uid 10001 --no-create-home brew
COPY backend/app/ ./app/
COPY backend/scripts/ ./scripts/
COPY backend/migrations/ ./migrations/
COPY backend/baseline.py ./
COPY config/ /srv/config/
COPY kb/ /srv/kb/
COPY --from=ui /build/dist /srv/frontend/dist
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health/ready', timeout=3).close()"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
