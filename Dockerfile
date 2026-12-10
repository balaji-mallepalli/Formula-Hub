# Formula Hub as one image: FastAPI serves the API and the built React site.
# Build:  docker build -t f1hub .
# Run:    docker run -p 8000:8000 -e DATABASE_URL=... -e GEMINI_API_KEY=... -e SECRET_KEY=... f1hub

# 1. Build the React site
FROM node:22-slim AS site
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# 2. The API, which also serves the site from /app/frontend/dist
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY --from=site /frontend/dist /app/frontend/dist

# Don't run as root; the API writes its caches under /app/backend/cache
RUN useradd --create-home f1hub && chown -R f1hub /app/backend
USER f1hub

EXPOSE 8000
# Render sets PORT. --proxy-headers: behind Render's proxy, read the visitor's real IP
# (Ask AI's per-visitor limit depends on it).
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
