# Полёт вслепую

Наземная станция управления (GCS) роем БПЛА с навигацией по рельефу (**TRN**, Terrain-Referenced Navigation) — определение координат, скорости и курса аппарата по радиовысотомеру и цифровой модели рельефа (DEM), когда спутниковая навигация (GNSS) недоступна или подавлена.

## Стек

| Слой | Технологии |
|---|---|
| Бэкенд | Python 3.11, FastAPI, `uv` |
| Шлюз приёма телеметрии | Go |
| Навигационное ядро (TRN) | NumPy/SciPy, частичный фильтр, DEM (rasterio), Qdrant (релокализация) |
| Интеграция с бортами | MAVSDK-Python (MAVLink) |
| Хранилища | PostgreSQL (схема-на-модуль), Redis, RabbitMQ, Qdrant |
| Наблюдаемость | Prometheus, Grafana, Loki |

## Архитектура

Модульный монолит на Python/FastAPI плюс отдельный Go-шлюз приёма. Каждый модуль изолирован: своя схема в PostgreSQL и свой Postgres-роль (schema-per-module + role isolation). Связь между сервисами — RabbitMQ (асинхронный стрим телеметрии) и gRPC (синхронные control-границы).

```
борт / симулятор ─┐
                  ├─► ingestion (Go, WebSocket) ─► RabbitMQ telemetry.raw ─► worker (TRN-ядро)
 MAVLink-борт  ───┘         (mavlink-bridge)                                      │
                                                                                  ▼
                                          Redis / telemetry.solved ◄──── оценка позиции (DEM + ИНС)
                                                       │
                                                       ▼
                                        app (FastAPI) ─► панель оператора
```

## Сервисы

| Сервис | Язык | Назначение |
|---|---|---|
| `services/app` | Python | Модульный монолит FastAPI: API, бизнес-логика, push телеметрии в панель оператора |
| `services/ingestion` | Go | Высоконагруженный шлюз приёма телеметрии (тысячи WS-соединений) → RabbitMQ |
| `services/worker` | Python | CPU-bound навигационное ядро: расчёт позиции по DEM + ИНС (TRN, частичный фильтр) |
| `services/mavlink-bridge` | Python | Мост MAVLink ↔ внутренний контракт через MAVSDK-Python (телеметрия + команды) |
| `services/simulator` | Python | Симуляция движения и телеметрии роя (в т.ч. окна потери GNSS) |

Инфраструктура (PostgreSQL, Redis, RabbitMQ, Qdrant, Prometheus, Grafana, Loki) поднимается из `docker-compose.yml` в общей сети `bespilotki_net`.

## Запуск

```bash
docker compose up
```

Порты, креды и поднятие стека по шагам — в [`docs/runbook.md`](docs/runbook.md).

## Документация

Кураторская база знаний — в [`docs/`](docs/):

- [`docs/architecture.md`](docs/architecture.md) — модульный монолит, schema-per-module, разделение Go/Python;
- [`docs/domain.md`](docs/domain.md) — TRN, частичный фильтр, Qdrant, глоссарий;
- [`docs/runbook.md`](docs/runbook.md) — поднятие стека, порты, креды;
- [`docs/decisions.md`](docs/decisions.md) — журнал архитектурных решений.

Каждый сервис содержит собственный `CLAUDE.md` с кратким описанием того, что в нём происходит.
