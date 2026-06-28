# Runbook

## Поднять стек
```bash
docker compose up -d --build
```
Всё в одной сети `bespilotki_net`, сервисы общаются по именам (`postgres`, `rabbitmq`, `qdrant`, …).

## Порты (наружу)
| Сервис | Порт | Назначение |
|---|---|---|
| app (FastAPI) | 8000 | API + Swagger `/docs` + WS-консоль `/ws-docs` |
| ingestion (Go) | 18080 | `/healthz`, `/ws` (в контейнере 8080) |
| postgres | 5433 | БД (debug-доступ с хоста; в контейнере 5432) |
| rabbitmq | 5672 / 15672 | AMQP / Management UI |
| qdrant | 6333 / 6334 | REST / gRPC |
| prometheus | 9090 | метрики |
| grafana | 3000 | дашборды |
| loki | 3100 | логи |
| seaweedfs S3 | 18333 | S3 API (debug-доступ с хоста) |
| mediamtx RTSP | 8554 | RTSP-вход с бортов |
| mediamtx WebRTC/WHEP | 18889 | WebRTC/WHEP в браузер |
| mediamtx HLS | 18888 | HLS в браузер |

## Креды (dev-дефолты)
- **Grafana:** `admin` / `admin`.
- **RabbitMQ:** `bespilotki` / `bespilotki`.
- **Postgres роли:** пароль = базовое имя роли (`fleet_role` → `fleet`, `routes_role` → `routes`, …). Карта — в `infra/postgres/init.sql`.

## Smoke-тесты
```bash
curl -s localhost:8000/health            # {"status":"ok"}
curl -s localhost:8000/metrics | head    # prometheus-метрики
curl -s localhost:18080/healthz          # ok
xdg-open http://localhost:8000/docs      # Swagger
xdg-open http://localhost:8000/ws-docs   # WS-консоль (живой просмотр WebSocket-каналов)
xdg-open http://localhost:3000           # Grafana (admin/admin)
```

## Негативный тест изоляции схем (важный инвариант)
`fleet_role` НЕ должен видеть схему `routes`:
```bash
docker compose exec postgres \
  psql -U fleet_role -d bespilotki -c 'SELECT * FROM routes.route LIMIT 1;'
# Ожидаем: ERROR: permission denied for schema routes
```

## Проверка медиа-пайплайна
```bash
# 1. Поднять медиа-стек
docker compose up -d --build seaweedfs mediamtx app media-uploader simulator

# 2. Активные потоки (сразу)
curl -H "X-Access-Key: demo-key-mchs" http://localhost:8000/media/live

# 3. Через ~30с — появятся записи
curl -H "X-Access-Key: demo-key-mchs" "http://localhost:8000/media/recordings"

# 4. Снапшот борта
curl -X POST -H "X-Access-Key: demo-key-mchs" http://localhost:8000/media/snapshot/uav-0

```

5. Изоляция: ключом другой команды (`X-Access-Key`) записи/потоки чужого борта не видны — ожидаем пустой список.

## Заметки
- **Чужие docker volume не трогать** — на хосте БД других проектов. Только `bespilotki_*`. Никаких `docker volume prune`.
- Postgres-образ — PostGIS (geo-запросы по маршрутам/DEM в перспективе).
- MCP `postgres`/`grafana` оживают только после `docker compose up` (порты 5432/3000).

## Миграции БД (Alembic)

Схему БД ведёт Alembic, по модулю на ветку версий (schema-per-module + ролевая изоляция).
Конфиг — `services/app/alembic.ini` (секции `fleet/routes/commands/catalog`), env — `services/app/alembic/env.py` (DSN/роль/схема из `MODULE_DB`). Все команды — из `services/app`.

С хоста к dev-Postgres: `POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=5433`.

- Накатить всё (делает entrypoint контейнера автоматически):
  `for m in fleet routes commands catalog; do uv run alembic -n $m upgrade head; done`
- Новая миграция модуля (после правки модели):
  `uv run alembic -n <module> revision --autogenerate -m "что меняем"`
  Проверить сгенерированный файл, затем `uv run alembic -n <module> upgrade head`.
- Проверка дрейфа: `uv run alembic -n <module> check` → `No new upgrade operations detected.`
- Откат на шаг: `uv run alembic -n <module> downgrade -1`.

### Переход на персистентном/прод-томе
Если в БД уже есть таблицы, созданные прежним `create_all` (нет `alembic_version`):
один раз пометить базовую ревизию без повторного DDL —
`for m in fleet routes commands catalog; do uv run alembic -n $m stamp head; done`.
На свежем томе `init.sql` создаёт пустые схемы, и обычный `upgrade head` создаёт таблицы.

### Сид
Справочные данные каталога (`SEED_MODELS`) грузятся идемпотентным upsert'ом в lifespan приложения (`init_db` → `seed_models`), а не миграцией. DDL — миграции, данные — сид.
