FROM python:3.12-slim

WORKDIR /app

# Системные зависимости для PyMuPDF и компиляции
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libmupdf-dev \
    && rm -rf /var/lib/apt/lists/*

# Poetry
RUN pip install --no-cache-dir poetry==1.8.4

COPY pyproject.toml poetry.lock* ./

# --no-root: не устанавливать сам пакет; --no-dev: без dev-зависимостей
RUN poetry config virtualenvs.create false \
    && poetry install --no-interaction --no-ansi --no-root --without dev

COPY . .

# Создать директорию для загруженных файлов
RUN mkdir -p /app/uploads

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
