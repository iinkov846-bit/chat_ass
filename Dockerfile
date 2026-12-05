FROM node:20-alpine AS frontend

WORKDIR /app

COPY package.json ./
RUN npm install --legacy-peer-deps --no-audit --no-fund

COPY index.html app.tsx app.css tsconfig.json vite.config.ts ./
RUN npm run build

FROM python:3.10-slim

WORKDIR /app

# Установка системных зависимостей для сборки и работы PyQt5 (нужен для opentele)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    python3-dev \
    libglib2.0-0 \
    libgl1 \
    libxkbcommon0 \
    libdbus-1-3 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN rm -rf ./dist
COPY --from=frontend /app/dist ./dist

ENV PYTHONUNBUFFERED=1

CMD ["python", "main.py"]
