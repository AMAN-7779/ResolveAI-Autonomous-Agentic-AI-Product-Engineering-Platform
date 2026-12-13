FROM node:24-alpine AS ui
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ .
RUN npm run build
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend backend
COPY docs/EvaluationResults.json docs/EvaluationResults.json
COPY --from=ui /ui/dist frontend/dist
EXPOSE 8000
CMD ["python","-m","uvicorn","workspace_api:app","--app-dir","backend","--host","0.0.0.0","--port","8000"]
