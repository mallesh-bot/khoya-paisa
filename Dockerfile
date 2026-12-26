FROM node:24-slim AS web
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend ./
COPY samples /app/samples
COPY backend/app/core/*.json /app/backend/app/core/
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt backend/
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/app backend/app
COPY samples samples
COPY --from=web /app/frontend/dist frontend/dist
ENV KP_DATA=/data
RUN useradd --create-home app && mkdir /data && chown app /data
USER app
EXPOSE 8000
# One worker on purpose: background reading and abuse limits live in memory.
CMD ["sh", "-c", "uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*' --no-access-log"]
