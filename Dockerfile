FROM python:3.12-slim

# Системные зависимости
RUN apt-get update && apt-get install -y \
    libpq-dev gcc libjpeg-dev libwebp-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Зависимости Python (кэшируются отдельным слоем)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Код проекта
COPY . .

# Создаём директории для медиа/статики
RUN mkdir -p /app/media /app/staticfiles

# Непривилегированный пользователь
RUN adduser --disabled-password --gecos '' appuser && chown -R appuser /app
USER appuser

EXPOSE 8000
