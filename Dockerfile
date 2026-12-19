# Обновляем Node.js до актуальной LTS-ветки 22
FROM node:22-alpine AS frontend

WORKDIR /app

COPY package.json ./
RUN npm install --legacy-peer-deps --no-audit --no-fund

# Копируем все исходники фронтенда, включая папку src/
COPY . .
RUN npm run build

# Переходим на Python 3.12 (поддерживает самые свежие библиотеки и имеет готовые wheels для PyQt5)
FROM python:3.12-slim

WORKDIR /app

# Системные зависимости для PyQt5 (нужен для opentele)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    python3-dev \
    libglib2.0-0 \
    libgl1 \
    libxkbcommon0 \
    libdbus-1-3 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
# Обновляем pip и ставим пакеты с приоритетом готовых бинарных сборок (--prefer-binary)
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir --prefer-binary -r requirements.txt

COPY . .
RUN rm -rf ./dist
COPY --from=frontend /app/dist ./dist

ENV PYTHONUNBUFFERED=1

CMD ["python", "main.py"]
