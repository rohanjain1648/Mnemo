# Mnemo — single-image build (frontend build + FastAPI backend).
# Suitable for Alibaba Cloud ECS, Function Compute, or Serverless App Engine.

# ---- stage 1: build the React/Vite frontend ----
FROM node:20-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm install
COPY frontend/ ./
RUN npm run build            # emits /web/dist

# ---- stage 2: python backend that serves the built frontend ----
FROM python:3.12-slim
WORKDIR /app

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend/ ./backend/
# place the built SPA where main.py expects it (frontend/dist)
COPY --from=web /web/dist ./frontend/dist

ENV HOST=0.0.0.0 PORT=8000
EXPOSE 8000
WORKDIR /app/backend
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
