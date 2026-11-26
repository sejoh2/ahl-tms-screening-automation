# Stage 1: build the React web app
FROM node:20-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build -- --outDir /web/dist

# Stage 2: the engine (Python), serving the built app
FROM python:3.12-slim
WORKDIR /app
COPY engine/requirements.txt engine/requirements.txt
RUN pip install --no-cache-dir -r engine/requirements.txt
COPY engine engine
COPY --from=web /web/dist engine/app_dist
COPY config config
COPY template template
COPY .claude/skills .claude/skills
# AgriWave results copied into an empty output folder when SEED_RUNS=1 (hosts without a persistent disk)
COPY seed seed
ENV TMS_ROOT=/app PYTHONUNBUFFERED=1
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --retries=5 CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/health')"
CMD ["uvicorn", "engine.app:app", "--host", "0.0.0.0", "--port", "8000"]
