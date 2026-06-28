# CLAUDE.md — сервис worker

**Назначение.** Отдельный CPU-bound процесс под тяжёлый счёт навигационного ядра (TRN, DEM, частичный фильтр), вынесенный из веб-процесса, чтобы не блокировать event loop FastAPI.

**Расположение.** `services/worker/` (`main.py`, `pyproject.toml`, `Dockerfile`).

**RabbitMQ.** Потребляет очередь `telemetry.raw` (durable). Сейчас — логирующая заглушка (печатает первые 120 байт сообщения).

**Окружение.** `RABBITMQ_URL` (используется), `DATABASE_URL`/`REDIS_URL`/`QDRANT_URL` (зарезервированы, не задействованы).

**Куда растёт.** Приём `telemetry.raw` от `ingestion` → расчёт позиции по DEM + ИНС → результат обратно (в БД/Redis/WebSocket телеметрии). Тяжёлые либы (numpy/scipy/rasterio) подключать здесь, не в `app`.

**Стиль.** Python 3.11, ставится через `uv`. Комментарии — по корневому `CLAUDE.md`.
