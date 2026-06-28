# Python 3.11 + uv
FROM python:3.11-slim

# uv из официального образа
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /app

# Системная либа для rasterio и ffmpeg для снапшотов
RUN apt-get update && apt-get install -y --no-install-recommends libexpat1 ffmpeg && rm -rf /var/lib/apt/lists/*

# Сначала зависимости (кэш-слой), потом код
COPY pyproject.toml ./
RUN uv sync

COPY . .

EXPOSE 8000

# Миграции перед стартом, затем uvicorn
RUN chmod +x docker-entrypoint.sh
ENTRYPOINT ["./docker-entrypoint.sh"]
CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
