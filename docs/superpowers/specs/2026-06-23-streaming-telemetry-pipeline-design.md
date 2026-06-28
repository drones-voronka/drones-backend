# Дизайн: стриминговый телеметрийный конвейер (скелет, Вариант B)

**Дата:** 2026-06-23
**Статус:** утверждён к реализации (скелет)
**Связанные решения:** decision #4 (worker под нав-ядро), #5 (Go-шлюз ingestion), #9 (RabbitMQ — асинхронный стрим, gRPC — синхронные границы)

## Цель

Наладить полный асинхронный конвейер телеметрии «борт → оператор», чтобы фронт
получал живую телеметрию роя через правильную архитектуру (Go-ingestion →
RabbitMQ → worker-счёт → push в браузер), а не через срез угла REST-фидером.
Реализуем **скелет**: проводка сообщений и заглушечный, но «живой» счёт
(счисление координат), без боевого частичного фильтра.

Вне области этой спеки: gRPC-границы decision #9 (`app→worker` Relocalize/Estimate,
`app→ingestion` ListConnected/Disconnect) — отдельной спекой позже.

## Поток данных

```
services/simulator (N WS, по борту на коннект)
   │  JSON-телеметрия @~2 Гц, со скриптованным окном GNSS-loss
   ▼
ingestion /ws (Go, без изменений) ──► RabbitMQ telemetry.raw (durable)
   ▼
services/worker  (consume telemetry.raw)
   ├─ NavCore: GNSS есть → truth-координаты (source=GNSS, conf↑)
   │           GNSS нет  → счисление по heading/speed·dt (source=TRN, conf↓)
   ├─ Redis  nav:state:{id}  (снапшот, TTL 30с — единственный писатель на стриме)
   ├─ RabbitMQ telemetry.solved  (durable, persistent)
   └─ Prometheus: nav_position_error_meters, nav_solution_confidence (свой /metrics)
   ▼
services/app — telemetry consumer (фон) ──► ConnectionManager.broadcast
   ▼
браузер: /ws/telemetry  (на коннекте — снапшот из Redis, далее — дельты push)
```

`ingestion` не изменяется — он уже прозрачный ретранслятор raw→`telemetry.raw`.
REST `POST /navigation/estimate` остаётся как **дебажный one-shot** (тоже пишет
Redis, но это не стрим-путь).

## Контракты сообщений

### `telemetry.raw` (simulator → ingestion → worker), JSON

```
aircraft_id: str
ts: float                       # epoch-секунды, ставит симулятор
baro_alt: float
radar_alt: float
heading_imu: float              # градусы
speed_imu: float                # м/с
gnss_available: bool
gnss: {lat: float, lon: float} | null   # присутствует только при gnss_available
truth: {lat: float, lon: float}         # «божий глаз», только для метрики ошибки
```

`truth` — артефакт симуляции (аналог RTK-эталона на полигоне); нужен worker'у для
`nav_position_error_meters`. В боевой системе этого канала нет.

### `telemetry.solved` (worker → app), JSON = `NavSolution` + `ts`

```
aircraft_id: str
lat: float
lon: float
speed: float
heading: float
source: str                     # "GNSS" | "TRN"
confidence: float               # [0..1]
ts: float
```

Форма совпадает с `app/modules/navigation/schemas.py::NavSolution` (+`ts`).

## Логика NavCore (worker)

In-memory словарь «последнее решение на борт» (`aircraft_id → (lat, lon, ts)`).

На каждое сообщение:
- **GNSS доступен** → решение = `gnss` координаты; `source="GNSS"`; `confidence`
  высокая (≈0.98). Запомнить как последнюю точку.
- **GNSS пропал** → счисление: `dt = ts - last_ts`; проекция от последней точки на
  `speed_imu * dt` по курсу `heading_imu` (перевод метров в Δlat/Δlon через
  локальную плоскую аппроксимацию). `source="TRN"`; `confidence` убывает с
  временем без GNSS (например, спад от 0.7).
- **GNSS нет и нет последней точки** → отдать заглушку lat/lon=0, confidence низкая.

Метрики (Prometheus, на стороне worker):
- `nav_position_error_meters{aircraft}` = гаверсинус между решением и `truth`.
- `nav_solution_confidence{aircraft}` = confidence решения.

## Компоненты

| Компонент | Изменение |
|---|---|
| **`services/simulator/`** (новый) | `FleetSimulator`: N бортов; генератор трека (дрейф по курсу от стартовой точки); скриптованное окно GNSS-loss; по одному WS-коннекту на борт к `ingestion /ws`; реконнект с backoff. Файлы: `main.py`, `pyproject.toml`, `Dockerfile`. Env: `INGESTION_WS_URL`, `FLEET_SIZE`, `TICK_HZ`, `GNSS_LOSS_WINDOW`. |
| **`services/worker/main.py`** | Переписать заглушку: `NavCore` + consume `telemetry.raw` → Redis (`nav:state:{id}`, TTL 30) + publish `telemetry.solved` + Prometheus `/metrics` на `:9100`. Активировать зарезервированный `REDIS_URL`. Зависимости: `redis.asyncio`, `prometheus_client` (в `pyproject.toml`). |
| **`services/app/app/core/messaging.py`** | Добавить `Consumer` (connect/consume(queue, handler)/close), симметрично `Publisher`; robust-подключение. |
| **`services/app/app/modules/telemetry/`** | `ConnectionManager` (реестр WS + broadcast c отбрасыванием мёртвых). Фоновый consumer `telemetry.solved` → broadcast. `/ws/telemetry`: на коннекте снапшот из Redis (`state_cache.list_states`), далее push; убрать 1-сек поллинг. |
| **`services/app/app/core/main.py`** | В lifespan: старт/стоп фонового consumer'а телеметрии. |
| **`docker-compose.yml`** | Сервис `simulator` (depends_on ingestion, rabbitmq); worker — прокинуть `REDIS_URL` и порт метрик. |
| **`infra/prometheus/prometheus.yml`** | Scrape-job на `worker:9100` (уже есть закомментированный хинт). |

`worker` — отдельный пакет: контракт и имена метрик **дублируются** минимально
(для Prometheus важны имена метрик, не общий код); общий код между сервисами не
вводим (decision #5).

## Обработка ошибок

- **simulator** — реконнект к ingestion с backoff; борт-генераторы независимы.
- **worker** — на сообщение try/except, `message.process()` всегда ack; битый JSON
  → log+skip; сбой Redis/publish → log, цикл не падает.
- **app consumer** — robust-подключение; битое сообщение → skip.
- **ConnectionManager.broadcast** — send в каждый сокет в try; мёртвый сокет →
  удалить из реестра.

## Тестирование (TDD: тест раньше кода)

- **worker `NavCore`** — чистая функция/класс без I/O: GNSS-проброс; счисление
  (известные heading/speed/dt → ожидаемое смещение, допуск); спад confidence;
  ветка «нет последней точки».
- **app `ConnectionManager`** — register/broadcast/drop мёртвого сокета.
- **app telemetry consumer** — фейковое `telemetry.solved` → `broadcast` вызван.
- **simulator** — генератор трека детерминирован при фиксированном seed.
- Существующий `services/app/tests/test_telemetry.py` (под поллинг) — **обновить**
  под push-модель.

## Осознанные заглушки скелета

- Нет боевого частичного фильтра / корреляции по DEM на стриме — только счисление.
- `nav_position_error` берётся из truth-канала симуляции.
- gRPC-границы decision #9 — вне спеки.

## Стиль

Весь новый код — строгий стандарт корневого `CLAUDE.md`: русские комментарии 1–3
слова над функцией, один UPPERCASE-докстринг 3–5 слов в классе, пример
использования в конце класса. Type hints обязательны, ruff/PEP 8, Python 3.11
через uv.
