FROM python:3.10-slim

WORKDIR /app

# Установка системных утилит для сборки C-расширений (cryptg/tgcrypto)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    python3-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Отключаем буферизацию вывода, чтобы логи сразу появлялись в Railway
ENV PYTHONUNBUFFERED=1

CMD ["python", "main.py"]
