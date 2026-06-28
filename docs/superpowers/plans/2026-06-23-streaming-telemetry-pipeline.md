# Streaming Telemetry Pipeline — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Наладить полный асинхронный конвейер телеметрии «борт → оператор» (Вариант B) скелетом: симулятор роя → Go-ingestion → RabbitMQ → worker-счёт → push в браузер.

**Architecture:** Симулятор открывает по WS-коннекту на борт к `ingestion`, тот публикует raw в `telemetry.raw`. `worker` потребляет, считает позицию (GNSS-проброс / счисление при потере GNSS), пишет снапшот в Redis и публикует `telemetry.solved`. `app` потребляет `telemetry.solved` и рассылает (fan-out) подключённым WebSocket-операторам; Redis даёт снапшот новым клиентам.

**Tech Stack:** Python 3.11 (uv), FastAPI, aio-pika, redis.asyncio, prometheus-client, websockets; Go-ingestion не меняется; RabbitMQ, Redis, Prometheus/Grafana.

## Global Constraints

- Python 3.11, type hints обязательны, PEP 8 + ruff.
- Зависимости пинуются точной версией (как в существующих `pyproject.toml`).
- Стиль строгий (корневой `CLAUDE.md`): русские комментарии **1–3 слова** над каждой функцией/методом; один **UPPERCASE-докстринг 3–5 слов** в каждом классе; **пример использования** в конце каждого класса. Других комментариев нет.
- Сервисы независимы: общий код между `app`/`worker`/`simulator` не вводим; контракт сообщений и имена метрик дублируются осознанно (decision #5).
- Стрим-путь — единственный писатель Redis `nav:state:{id}` — это `worker`. REST `/navigation/estimate` остаётся дебажным.
- Имена очередей: `telemetry.raw` (есть), `telemetry.solved` (новая). Ключ Redis: `nav:state:{aircraft_id}`, TTL 30с.
- **Git:** репозиторий пока НЕ под git. Шаги «Commit» выполнять только если предварительно сделан `git init`; иначе трактовать их как чекпоинт-точку обзора (ничего не коммитить).

---

## File Structure

- `services/worker/navcore.py` (новый) — чистый счёт позиции `NavCore` + `position_error_m`.
- `services/worker/metrics.py` (новый) — Prometheus-метрики worker.
- `services/worker/pipeline.py` (новый) — `process_message` (parse → solve → метрики).
- `services/worker/main.py` (переписать) — проводка: consume `telemetry.raw` → Redis + publish `telemetry.solved` + `/metrics`.
- `services/worker/pyproject.toml` (изменить) — зависимости + pytest.
- `services/worker/tests/test_navcore.py`, `test_pipeline.py` (новые).
- `services/app/app/core/messaging.py` (изменить) — добавить `Consumer`.
- `services/app/app/modules/telemetry/manager.py` (новый) — `ConnectionManager`.
- `services/app/app/modules/telemetry/consumer.py` (новый) — `broadcast_solved` + `consume_solved`.
- `services/app/app/modules/telemetry/router.py` (переписать) — push вместо поллинга.
- `services/app/app/main.py` (изменить) — старт/стоп фонового consumer'а в lifespan.
- `services/app/tests/test_telemetry_manager.py`, `test_telemetry_consumer.py` (новые).
- `services/simulator/{track.py,main.py,pyproject.toml,Dockerfile}` (новые), `tests/test_track.py`.
- `docker-compose.yml` (изменить) — сервис `simulator`, env worker.
- `infra/prometheus/prometheus.yml` (изменить) — scrape `worker:9100`.

---

## Task 1: worker NavCore (чистый счёт позиции)

**Files:**
- Create: `services/worker/navcore.py`
- Create: `services/worker/tests/test_navcore.py`
- Modify: `services/worker/pyproject.toml`

**Interfaces:**
- Produces:
  - `class NavCore` с методом `solve(msg: dict) -> dict`. Вход `msg`: `aircraft_id:str, ts:float, gnss_available:bool, gnss:{lat,lon}|None, heading_imu:float, speed_imu:float`. Выход: `{aircraft_id, lat, lon, speed, heading, source("GNSS"|"TRN"), confidence, ts}`.
  - `position_error_m(lat: float, lon: float, truth_lat: float, truth_lon: float) -> float` (гаверсинус, метры).

- [ ] **Step 1: Добавить зависимости и pytest в worker `pyproject.toml`**

Заменить содержимое `services/worker/pyproject.toml` на:

```toml
[project]
name = "bespilotki-worker"
version = "0.1.0"
description = "Воркер обработки телеметрии: навигационное ядро (CPU-bound)"
requires-python = ">=3.11"
dependencies = [
    "aio-pika==9.5.4",
    "redis==5.2.1",
    "prometheus-client==0.21.1",
    # сюда дальше: numpy, scipy, rasterio, qdrant-client — для TRN
]

[dependency-groups]
dev = [
    "pytest==8.3.4",
]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]

[tool.uv]
package = false
```

- [ ] **Step 2: Написать падающий тест** `services/worker/tests/test_navcore.py`

```python
from navcore import NavCore, position_error_m


# Сообщение GNSS
def _gnss(ts: float, lat: float, lon: float) -> dict:
    return {
        "aircraft_id": "uav-1", "ts": ts, "gnss_available": True,
        "gnss": {"lat": lat, "lon": lon}, "truth": {"lat": lat, "lon": lon},
        "heading_imu": 0.0, "speed_imu": 0.0,
    }


# Сообщение без GNSS
def _trn(ts: float, heading: float, speed: float) -> dict:
    return {
        "aircraft_id": "uav-1", "ts": ts, "gnss_available": False, "gnss": None,
        "truth": {"lat": 0.0, "lon": 0.0}, "heading_imu": heading, "speed_imu": speed,
    }


def test_gnss_passthrough() -> None:
    sol = NavCore().solve(_gnss(0.0, 61.0, 69.0))
    assert sol["source"] == "GNSS"
    assert sol["lat"] == 61.0 and sol["lon"] == 69.0
    assert sol["confidence"] == 0.98


def test_dead_reckoning_moves_north() -> None:
    core = NavCore()
    core.solve(_gnss(0.0, 61.0, 69.0))
    sol = core.solve(_trn(1.0, 0.0, 100.0))
    assert sol["source"] == "TRN"
    assert abs(sol["lat"] - (61.0 + 100.0 / 111_111.0)) < 1e-6
    assert abs(sol["lon"] - 69.0) < 1e-6


def test_confidence_drops_on_gnss_loss() -> None:
    core = NavCore()
    core.solve(_gnss(0.0, 61.0, 69.0))
    sol = core.solve(_trn(1.0, 0.0, 10.0))
    assert abs(sol["confidence"] - 0.65) < 1e-9


def test_no_history_returns_zero() -> None:
    sol = NavCore().solve(_trn(0.0, 90.0, 50.0))
    assert sol["lat"] == 0.0 and sol["lon"] == 0.0
    assert sol["source"] == "TRN"
    assert sol["confidence"] == 0.3


def test_position_error_zero_when_equal() -> None:
    assert position_error_m(61.0, 69.0, 61.0, 69.0) < 1e-6
```

- [ ] **Step 3: Запустить тест — убедиться, что падает**

Run: `cd services/worker && uv run pytest tests/test_navcore.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'navcore'`.

- [ ] **Step 4: Реализовать `services/worker/navcore.py`**

```python
import math
import time

_EARTH_M_PER_DEG = 111_111.0
_GNSS_CONF = 0.98
_TRN_START_CONF = 0.7
_TRN_DECAY = 0.05
_TRN_MIN_CONF = 0.2
_NO_FIX_CONF = 0.3


class NavCore:
    """СЧЁТ ПОЗИЦИИ БЕЗ ГНСС"""

    def __init__(self) -> None:
        self._last: dict[str, dict] = {}

    # Решение по борту
    def solve(self, msg: dict) -> dict:
        aircraft_id = msg["aircraft_id"]
        ts = float(msg.get("ts", time.time()))
        if msg.get("gnss_available") and msg.get("gnss"):
            lat = float(msg["gnss"]["lat"])
            lon = float(msg["gnss"]["lon"])
            source, confidence = "GNSS", _GNSS_CONF
        else:
            lat, lon, source, confidence = self._dead_reckon(aircraft_id, msg, ts)
        self._last[aircraft_id] = {"lat": lat, "lon": lon, "ts": ts, "conf": confidence}
        return {
            "aircraft_id": aircraft_id,
            "lat": lat,
            "lon": lon,
            "speed": float(msg.get("speed_imu", 0.0)),
            "heading": float(msg.get("heading_imu", 0.0)),
            "source": source,
            "confidence": confidence,
            "ts": ts,
        }

    # Счисление пути
    def _dead_reckon(
        self, aircraft_id: str, msg: dict, ts: float
    ) -> tuple[float, float, str, float]:
        prev = self._last.get(aircraft_id)
        if prev is None:
            return 0.0, 0.0, "TRN", _NO_FIX_CONF
        dt = max(0.0, ts - prev["ts"])
        distance = float(msg.get("speed_imu", 0.0)) * dt
        heading = math.radians(float(msg.get("heading_imu", 0.0)))
        dlat = distance * math.cos(heading) / _EARTH_M_PER_DEG
        dlon = distance * math.sin(heading) / (
            _EARTH_M_PER_DEG * math.cos(math.radians(prev["lat"]))
        )
        base = min(prev["conf"], _TRN_START_CONF)
        confidence = max(_TRN_MIN_CONF, base - _TRN_DECAY)
        return prev["lat"] + dlat, prev["lon"] + dlon, "TRN", confidence


# Дистанция гаверсинуса
def position_error_m(lat: float, lon: float, truth_lat: float, truth_lon: float) -> float:
    radius = 6_371_000.0
    p1, p2 = math.radians(lat), math.radians(truth_lat)
    dphi = math.radians(truth_lat - lat)
    dlmb = math.radians(truth_lon - lon)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


# Пример использования
# core = NavCore()
# solved = core.solve(
#     {"aircraft_id": "uav-1", "ts": 0.0, "gnss_available": True,
#      "gnss": {"lat": 61.0, "lon": 69.0}, "heading_imu": 90.0, "speed_imu": 40.0}
# )
```

- [ ] **Step 5: Запустить тест — убедиться, что проходит**

Run: `cd services/worker && uv run pytest tests/test_navcore.py -v`
Expected: PASS (5 passed).

- [ ] **Step 6: Commit**

```bash
git add services/worker/navcore.py services/worker/tests/test_navcore.py services/worker/pyproject.toml
git commit -m "feat(worker): NavCore — GNSS-проброс и счисление при потере ГНСС"
```

---

## Task 2: worker метрики и обработка сообщения

**Files:**
- Create: `services/worker/metrics.py`
- Create: `services/worker/pipeline.py`
- Create: `services/worker/tests/test_pipeline.py`

**Interfaces:**
- Consumes: `NavCore`, `position_error_m` из Task 1.
- Produces: `process_message(navcore: NavCore, body: bytes) -> dict | None` — парсит JSON-тело, считает решение, выставляет метрики `nav_solution_confidence` и (если есть `truth`) `nav_position_error_meters`; возвращает solved-dict или `None` при битом JSON.

- [ ] **Step 1: Написать падающий тест** `services/worker/tests/test_pipeline.py`

```python
import json

from navcore import NavCore
from pipeline import process_message


def test_process_valid_message() -> None:
    msg = {
        "aircraft_id": "uav-1", "ts": 0.0, "gnss_available": True,
        "gnss": {"lat": 61.0, "lon": 69.0}, "truth": {"lat": 61.0, "lon": 69.0},
        "heading_imu": 0.0, "speed_imu": 0.0,
    }
    solved = process_message(NavCore(), json.dumps(msg).encode())
    assert solved is not None
    assert solved["source"] == "GNSS"
    assert solved["aircraft_id"] == "uav-1"


def test_process_bad_json_returns_none() -> None:
    assert process_message(NavCore(), b"not-json") is None
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/worker && uv run pytest tests/test_pipeline.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'pipeline'`.

- [ ] **Step 3: Реализовать `services/worker/metrics.py`**

```python
from prometheus_client import Gauge

nav_position_error_m = Gauge(
    "nav_position_error_meters",
    "Ошибка оценки координат (оценка vs истина), метры",
    ["aircraft"],
)
nav_confidence = Gauge(
    "nav_solution_confidence",
    "Уверенность навигационного решения [0..1]",
    ["aircraft"],
)
```

- [ ] **Step 4: Реализовать `services/worker/pipeline.py`**

```python
import json

from metrics import nav_confidence, nav_position_error_m
from navcore import NavCore, position_error_m


# Обработка сообщения
def process_message(navcore: NavCore, body: bytes) -> dict | None:
    try:
        msg = json.loads(body)
    except (ValueError, TypeError):
        return None
    solved = navcore.solve(msg)
    aircraft_id = solved["aircraft_id"]
    nav_confidence.labels(aircraft=aircraft_id).set(solved["confidence"])
    truth = msg.get("truth")
    if truth:
        error = position_error_m(
            solved["lat"], solved["lon"], float(truth["lat"]), float(truth["lon"])
        )
        nav_position_error_m.labels(aircraft=aircraft_id).set(error)
    return solved
```

- [ ] **Step 5: Запустить тест — убедиться, что проходит**

Run: `cd services/worker && uv run pytest tests/test_pipeline.py -v`
Expected: PASS (2 passed).

- [ ] **Step 6: Commit**

```bash
git add services/worker/metrics.py services/worker/pipeline.py services/worker/tests/test_pipeline.py
git commit -m "feat(worker): метрики + process_message (parse → solve → Prometheus)"
```

---

## Task 3: worker проводка (consume → Redis + publish)

**Files:**
- Modify: `services/worker/main.py`

**Interfaces:**
- Consumes: `NavCore` (Task 1), `process_message` (Task 2).
- Produces: процесс worker — потребляет `telemetry.raw`, на каждое валидное сообщение пишет Redis `nav:state:{id}` (TTL 30) и публикует JSON в `telemetry.solved`; экспортит Prometheus `/metrics` на `:9100`.

- [ ] **Step 1: Переписать `services/worker/main.py`**

```python
import asyncio
import json
import os

import aio_pika
import redis.asyncio as aioredis
from prometheus_client import start_http_server

from navcore import NavCore
from pipeline import process_message

RABBITMQ_URL = os.environ.get("RABBITMQ_URL", "amqp://bespilotki:bespilotki@rabbitmq:5672/")
REDIS_URL = os.environ.get("REDIS_URL", "redis://redis:6379/0")
METRICS_PORT = int(os.environ.get("METRICS_PORT", "9100"))
RAW_QUEUE = "telemetry.raw"
SOLVED_QUEUE = "telemetry.solved"
_STATE_PREFIX = "nav:state:"
_TTL_SECONDS = 30


# Публикация решения
async def _publish_solution(
    channel: aio_pika.abc.AbstractChannel,
    redis_client: aioredis.Redis,
    solved: dict,
) -> None:
    body = json.dumps(solved)
    await redis_client.set(f"{_STATE_PREFIX}{solved['aircraft_id']}", body, ex=_TTL_SECONDS)
    await channel.default_exchange.publish(
        aio_pika.Message(
            body.encode(),
            content_type="application/json",
            delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
        ),
        routing_key=SOLVED_QUEUE,
    )


# Цикл обработки
async def main() -> None:
    start_http_server(METRICS_PORT)
    navcore = NavCore()
    redis_client = aioredis.from_url(REDIS_URL, decode_responses=True)

    connection = await aio_pika.connect_robust(RABBITMQ_URL)
    channel = await connection.channel()
    raw_queue = await channel.declare_queue(RAW_QUEUE, durable=True)
    await channel.declare_queue(SOLVED_QUEUE, durable=True)

    print(f"[worker] слушаю '{RAW_QUEUE}', метрики на :{METRICS_PORT}", flush=True)

    async with raw_queue.iterator() as it:
        async for message in it:
            async with message.process():
                solved = process_message(navcore, message.body)
                if solved is not None:
                    await _publish_solution(channel, redis_client, solved)


if __name__ == "__main__":
    asyncio.run(main())
```

- [ ] **Step 2: Проверить, что модуль импортируется (синтаксис/импорты)**

Run: `cd services/worker && uv run python -c "import main; print('ok')"`
Expected: вывод `ok` без traceback. (Живой прогон конвейера — в Task 7.)

- [ ] **Step 3: Прогнать все тесты worker**

Run: `cd services/worker && uv run pytest -v`
Expected: PASS (7 passed: navcore + pipeline).

- [ ] **Step 4: Commit**

```bash
git add services/worker/main.py
git commit -m "feat(worker): consume telemetry.raw → Redis + publish telemetry.solved + /metrics"
```

---

## Task 4: app ConnectionManager (fan-out реестр)

**Files:**
- Create: `services/app/app/modules/telemetry/manager.py`
- Create: `services/app/tests/test_telemetry_manager.py`

**Interfaces:**
- Produces:
  - `class ConnectionManager` — `register(ws)`, `unregister(ws)`, свойство `count -> int`, `async broadcast(payload) -> None` (шлёт `send_json`, мёртвый сокет снимает с реестра).
  - Модульный синглтон `manager = ConnectionManager()`.

- [ ] **Step 1: Написать падающий тест** `services/app/tests/test_telemetry_manager.py`

```python
import pytest

from app.modules.telemetry.manager import ConnectionManager


class _FakeWS:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.sent: list = []

    async def send_json(self, payload: object) -> None:
        if self.fail:
            raise RuntimeError("сокет закрыт")
        self.sent.append(payload)


@pytest.mark.asyncio
async def test_broadcast_reaches_all() -> None:
    manager = ConnectionManager()
    a, b = _FakeWS(), _FakeWS()
    manager.register(a)
    manager.register(b)
    await manager.broadcast({"x": 1})
    assert a.sent == [{"x": 1}]
    assert b.sent == [{"x": 1}]


@pytest.mark.asyncio
async def test_dead_socket_dropped() -> None:
    manager = ConnectionManager()
    good, dead = _FakeWS(), _FakeWS(fail=True)
    manager.register(good)
    manager.register(dead)
    await manager.broadcast({"x": 1})
    assert manager.count == 1
    assert good.sent == [{"x": 1}]
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/app && uv run pytest tests/test_telemetry_manager.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.modules.telemetry.manager'`.

- [ ] **Step 3: Реализовать `services/app/app/modules/telemetry/manager.py`**

```python
from fastapi import WebSocket


class ConnectionManager:
    """РЕЕСТР WS-ПОДКЛЮЧЕНИЙ ОПЕРАТОРОВ"""

    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()

    # Регистрация сокета
    def register(self, ws: WebSocket) -> None:
        self._connections.add(ws)

    # Снятие сокета
    def unregister(self, ws: WebSocket) -> None:
        self._connections.discard(ws)

    # Число подключений
    @property
    def count(self) -> int:
        return len(self._connections)

    # Рассылка всем
    async def broadcast(self, payload: object) -> None:
        for ws in list(self._connections):
            try:
                await ws.send_json(payload)
            except Exception:
                self.unregister(ws)


# Пример использования
manager = ConnectionManager()
# manager.register(ws); await manager.broadcast({"aircraft_id": "uav-1"})
```

- [ ] **Step 4: Запустить тест — убедиться, что проходит**

Run: `cd services/app && uv run pytest tests/test_telemetry_manager.py -v`
Expected: PASS (2 passed).

- [ ] **Step 5: Commit**

```bash
git add services/app/app/modules/telemetry/manager.py services/app/tests/test_telemetry_manager.py
git commit -m "feat(app): ConnectionManager — fan-out телеметрии операторам"
```

---

## Task 5: app Consumer + push-телеметрия в браузер

**Files:**
- Modify: `services/app/app/core/messaging.py`
- Create: `services/app/app/modules/telemetry/consumer.py`
- Modify: `services/app/app/modules/telemetry/router.py`
- Modify: `services/app/app/main.py`
- Create: `services/app/tests/test_telemetry_consumer.py`

**Interfaces:**
- Consumes: `manager` (Task 4).
- Produces:
  - `class Consumer` в `core/messaging.py` (синглтон `consumer`): `async connect()`, `async consume(queue_name: str, handler) -> None` (handler — `async (body: bytes) -> None`), `async close()`.
  - `broadcast_solved(body: bytes) -> None` и `consume_solved() -> None` в `telemetry/consumer.py`.
  - `/ws/telemetry`: на коннекте шлёт снапшот (`list[dict]` из Redis), регистрируется в `manager`, далее получает push-дельты (одиночные solved-`dict`).

- [ ] **Step 1: Написать падающий тест** `services/app/tests/test_telemetry_consumer.py`

```python
import json

import pytest

from app.modules.telemetry.consumer import broadcast_solved
from app.modules.telemetry.manager import manager


class _FakeWS:
    def __init__(self) -> None:
        self.sent: list = []

    async def send_json(self, payload: object) -> None:
        self.sent.append(payload)


@pytest.mark.asyncio
async def test_broadcast_solved_pushes_to_clients() -> None:
    ws = _FakeWS()
    manager.register(ws)
    try:
        await broadcast_solved(json.dumps({"aircraft_id": "uav-1"}).encode())
        assert ws.sent == [{"aircraft_id": "uav-1"}]
    finally:
        manager.unregister(ws)


@pytest.mark.asyncio
async def test_broadcast_solved_ignores_bad_json() -> None:
    ws = _FakeWS()
    manager.register(ws)
    try:
        await broadcast_solved(b"nope")
        assert ws.sent == []
    finally:
        manager.unregister(ws)
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/app && uv run pytest tests/test_telemetry_consumer.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.modules.telemetry.consumer'`.

- [ ] **Step 3: Добавить `Consumer` в `services/app/app/core/messaging.py`**

Добавить в конец файла (после `publisher = Publisher()`):

```python
class Consumer:
    """ПОТРЕБЛЕНИЕ СООБЩЕНИЙ ИЗ RABBITMQ"""

    def __init__(self) -> None:
        self._connection: aio_pika.abc.AbstractRobustConnection | None = None
        self._channel: aio_pika.abc.AbstractChannel | None = None

    # Подключение
    async def connect(self) -> None:
        self._connection = await aio_pika.connect_robust(settings.rabbitmq_url)
        self._channel = await self._connection.channel()

    # Потребление очереди
    async def consume(self, queue_name: str, handler) -> None:
        assert self._channel is not None, "Consumer не подключён"
        queue = await self._channel.declare_queue(queue_name, durable=True)
        async with queue.iterator() as it:
            async for message in it:
                async with message.process():
                    await handler(message.body)

    # Закрытие соединения
    async def close(self) -> None:
        if self._connection is not None:
            await self._connection.close()


# Пример использования
consumer = Consumer()
# await consumer.connect(); await consumer.consume("telemetry.solved", handler)
```

- [ ] **Step 4: Реализовать `services/app/app/modules/telemetry/consumer.py`**

```python
import json

from app.core.messaging import consumer
from app.modules.telemetry.manager import manager


# Рассылка решения
async def broadcast_solved(body: bytes) -> None:
    try:
        solution = json.loads(body)
    except (ValueError, TypeError):
        return
    await manager.broadcast(solution)


# Потребление решений
async def consume_solved() -> None:
    await consumer.connect()
    await consumer.consume("telemetry.solved", broadcast_solved)
```

- [ ] **Step 5: Запустить тест — убедиться, что проходит**

Run: `cd services/app && uv run pytest tests/test_telemetry_consumer.py -v`
Expected: PASS (2 passed).

- [ ] **Step 6: Переписать `services/app/app/modules/telemetry/router.py` на push**

```python
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.cache import state_cache
from app.modules.telemetry.manager import manager

router = APIRouter(tags=["telemetry"])


# Снимок состояний
async def snapshot() -> list[dict]:
    return await state_cache.list_states()


# Поток телеметрии
@router.websocket("/ws/telemetry")
async def telemetry_stream(ws: WebSocket) -> None:
    await ws.accept()
    await ws.send_json(await snapshot())
    manager.register(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        manager.unregister(ws)
```

- [ ] **Step 7: Подключить фоновый consumer в `services/app/app/main.py`**

Добавить импорт `asyncio` первой строкой и импорт consumer'а рядом с прочими core-импортами:

```python
import asyncio
```

```python
from app.core.messaging import consumer, publisher
from app.modules.telemetry.consumer import consume_solved
```

(Заменить существующую строку `from app.core.messaging import publisher` на вариант с `consumer, publisher`.)

Заменить функцию `lifespan` на:

```python
# Жизненный цикл
@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db()
    await publisher.connect()
    await state_cache.connect()
    await weather_cache.connect()
    await terrain_index.build_demo()
    telemetry_task = asyncio.create_task(consume_solved())
    yield
    telemetry_task.cancel()
    await consumer.close()
    await weather_cache.close()
    await state_cache.close()
    await terrain_index.close()
    await publisher.close()
    await dispose_db()
```

- [ ] **Step 8: Прогнать все тесты app (регрессия)**

Run: `cd services/app && uv run pytest -v`
Expected: PASS; существующий `tests/test_telemetry.py::test_snapshot_reflects_cache` зелёный (skip без redis), новые manager/consumer-тесты зелёные.

- [ ] **Step 9: Commit**

```bash
git add services/app/app/core/messaging.py services/app/app/modules/telemetry/consumer.py services/app/app/modules/telemetry/router.py services/app/app/main.py services/app/tests/test_telemetry_consumer.py
git commit -m "feat(app): push телеметрии — Consumer telemetry.solved → fan-out в WS"
```

---

## Task 6: simulator (источник IRL-телеметрии)

**Files:**
- Create: `services/simulator/track.py`
- Create: `services/simulator/main.py`
- Create: `services/simulator/pyproject.toml`
- Create: `services/simulator/Dockerfile`
- Create: `services/simulator/tests/test_track.py`

**Interfaces:**
- Produces:
  - `class Track` — `step(dt: float) -> None` (двигает позицию по курсу), `message(ts: float, gnss_available: bool) -> dict` (телеметрия в формате `telemetry.raw`; `gnss` = None при потере, `truth` всегда).
  - процесс simulator — N бортов, по WS-коннекту на борт к `ingestion`, скриптованное окно GNSS-loss, реконнект с backoff.

- [ ] **Step 1: Создать `services/simulator/pyproject.toml`**

```toml
[project]
name = "bespilotki-simulator"
version = "0.1.0"
description = "Симулятор роя БПЛА: поток телеметрии в ingestion для IRL-демо"
requires-python = ">=3.11"
dependencies = [
    "websockets==14.1",
]

[dependency-groups]
dev = [
    "pytest==8.3.4",
]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]

[tool.uv]
package = false
```

- [ ] **Step 2: Написать падающий тест** `services/simulator/tests/test_track.py`

```python
from track import Track


def test_step_moves_east() -> None:
    track = Track("uav-1", 0.0, 0.0, 90.0, 100.0)
    track.step(1.0)
    assert abs(track.lat) < 1e-9
    assert track.lon > 0.0


def test_message_hides_gnss_on_loss() -> None:
    track = Track("uav-1", 61.0, 69.0, 0.0, 10.0)
    msg = track.message(5.0, gnss_available=False)
    assert msg["gnss"] is None
    assert msg["gnss_available"] is False
    assert msg["truth"] == {"lat": 61.0, "lon": 69.0}


def test_message_includes_gnss_when_available() -> None:
    track = Track("uav-1", 61.0, 69.0, 0.0, 10.0)
    msg = track.message(0.0, gnss_available=True)
    assert msg["gnss"] == {"lat": 61.0, "lon": 69.0}
    assert msg["aircraft_id"] == "uav-1"
```

- [ ] **Step 3: Запустить тест — убедиться, что падает**

Run: `cd services/simulator && uv run pytest tests/test_track.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'track'`.

- [ ] **Step 4: Реализовать `services/simulator/track.py`**

```python
import math

_EARTH_M_PER_DEG = 111_111.0


class Track:
    """ГЕНЕРАТОР ТРЕКА ОДНОГО БОРТА"""

    def __init__(
        self, aircraft_id: str, lat: float, lon: float, heading: float, speed: float
    ) -> None:
        self.aircraft_id = aircraft_id
        self.lat = lat
        self.lon = lon
        self.heading = heading
        self.speed = speed

    # Шаг трека
    def step(self, dt: float) -> None:
        distance = self.speed * dt
        heading = math.radians(self.heading)
        self.lat += distance * math.cos(heading) / _EARTH_M_PER_DEG
        self.lon += distance * math.sin(heading) / (
            _EARTH_M_PER_DEG * math.cos(math.radians(self.lat))
        )

    # Сообщение телеметрии
    def message(self, ts: float, gnss_available: bool) -> dict:
        return {
            "aircraft_id": self.aircraft_id,
            "ts": ts,
            "baro_alt": 1200.0,
            "radar_alt": 300.0,
            "heading_imu": self.heading,
            "speed_imu": self.speed,
            "gnss_available": gnss_available,
            "gnss": {"lat": self.lat, "lon": self.lon} if gnss_available else None,
            "truth": {"lat": self.lat, "lon": self.lon},
        }


# Пример использования
# track = Track("uav-1", 61.0, 69.0, 90.0, 40.0)
# track.step(1.0)
# msg = track.message(1.0, gnss_available=True)
```

- [ ] **Step 5: Запустить тест — убедиться, что проходит**

Run: `cd services/simulator && uv run pytest tests/test_track.py -v`
Expected: PASS (3 passed).

- [ ] **Step 6: Реализовать `services/simulator/main.py`**

```python
import asyncio
import json
import os
import time

import websockets

from track import Track

INGESTION_WS_URL = os.environ.get("INGESTION_WS_URL", "ws://ingestion:8080/ws")
FLEET_SIZE = int(os.environ.get("FLEET_SIZE", "3"))
TICK_HZ = float(os.environ.get("TICK_HZ", "2"))
GNSS_LOSS_START = float(os.environ.get("GNSS_LOSS_START", "15"))
GNSS_LOSS_END = float(os.environ.get("GNSS_LOSS_END", "35"))


# Полёт борта
async def fly(track: Track) -> None:
    dt = 1.0 / TICK_HZ
    started = time.time()
    while True:
        try:
            async with websockets.connect(INGESTION_WS_URL) as ws:
                while True:
                    now = time.time()
                    elapsed = now - started
                    gnss = not (GNSS_LOSS_START <= elapsed <= GNSS_LOSS_END)
                    track.step(dt)
                    await ws.send(json.dumps(track.message(now, gnss)))
                    await asyncio.sleep(dt)
        except Exception as exc:
            print(f"[simulator] {track.aircraft_id} реконнект: {exc}", flush=True)
            await asyncio.sleep(2)


# Запуск роя
async def main() -> None:
    tracks = [
        Track(f"uav-{i}", 61.0 + i * 0.05, 69.0 + i * 0.05, 90.0, 40.0)
        for i in range(FLEET_SIZE)
    ]
    print(f"[simulator] {FLEET_SIZE} бортов → {INGESTION_WS_URL}", flush=True)
    await asyncio.gather(*(fly(track) for track in tracks))


if __name__ == "__main__":
    asyncio.run(main())
```

- [ ] **Step 7: Создать `services/simulator/Dockerfile`**

```dockerfile
# Python 3.11 + uv
FROM python:3.11-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /app

COPY pyproject.toml ./
RUN uv sync

COPY . .

CMD ["uv", "run", "python", "main.py"]
```

- [ ] **Step 8: Commit**

```bash
git add services/simulator/
git commit -m "feat(simulator): источник телеметрии роя с окном GNSS-loss"
```

---

## Task 7: инфраструктура и сквозная проверка

**Files:**
- Modify: `docker-compose.yml`
- Modify: `infra/prometheus/prometheus.yml`

**Interfaces:**
- Consumes: образы worker/simulator/app (Tasks 1–6).
- Produces: запущенный конвейер; Prometheus скрейпит `worker:9100`.

- [ ] **Step 1: Добавить сервис `simulator` и env worker в `docker-compose.yml`**

Добавить в блок `worker.environment` строку:

```yaml
      METRICS_PORT: "9100"
```

Добавить новый сервис после блока `worker` (перед `# ─── Хранилища ───`):

```yaml
  # Симулятор роя: поток телеметрии в ingestion (IRL-демо конвейера)
  simulator:
    <<: *common
    build:
      context: ./services/simulator
    container_name: simulator
    environment:
      INGESTION_WS_URL: ws://ingestion:8080/ws
      FLEET_SIZE: "3"
      TICK_HZ: "2"
      GNSS_LOSS_START: "15"
      GNSS_LOSS_END: "35"
    depends_on:
      ingestion:
        condition: service_started
      rabbitmq:
        condition: service_healthy
```

- [ ] **Step 2: Включить scrape worker в `infra/prometheus/prometheus.yml`**

Заменить закомментированный блок worker на активный:

```yaml
  # Воркер обработки телеметрии: экспортит /metrics на 9100
  - job_name: worker
    static_configs:
      - targets: ["worker:9100"]
```

- [ ] **Step 3: Поднять стек**

Run: `docker compose up -d --build`
Expected: контейнеры `app`, `ingestion`, `worker`, `simulator`, `rabbitmq`, `redis`, `prometheus`, `grafana` поднялись (`docker compose ps` — все `Up`).

- [ ] **Step 4: Проверить, что worker считает**

Run: `docker compose logs --tail=20 worker`
Expected: строка `[worker] слушаю 'telemetry.raw', метрики на :9100`, без traceback.

- [ ] **Step 5: Проверить push в браузерный WS**

Run: `docker run --rm --network bespilotki_net solsson/websocat -n1 ws://app:8000/ws/telemetry`
(или локально: `websocat ws://localhost:8000/ws/telemetry`)
Expected: первая строка — JSON-массив снапшота; далее — одиночные JSON-объекты `NavSolution` с растущими `lat/lon`. В окне 15–35 c после старта симулятора у бортов `"source": "TRN"` и убывающий `confidence`.

- [ ] **Step 6: Проверить метрики worker в Prometheus**

Открыть `http://localhost:9090/targets` → таргет `worker` в состоянии `UP`.
Открыть `http://localhost:9090/graph` и выполнить `nav_solution_confidence` — есть серии по `aircraft`; `nav_position_error_meters` — ненулевое в окне GNSS-loss.

- [ ] **Step 7: Прогнать все юнит-тесты обоих сервисов (финальная регрессия)**

Run: `cd services/worker && uv run pytest -v && cd ../app && uv run pytest -v && cd ../simulator && uv run pytest -v`
Expected: всё PASS.

- [ ] **Step 8: Commit**

```bash
git add docker-compose.yml infra/prometheus/prometheus.yml
git commit -m "chore(infra): simulator-сервис + scrape worker:9100"
```

---

## Self-Review (выполнено автором плана)

- **Покрытие спеки:** симулятор (Task 6) · ingestion (без изменений) · worker-счёт GNSS/dead-reckon + Redis + telemetry.solved + метрики (Tasks 1–3) · Consumer + ConnectionManager + push WS (Tasks 4–5) · docker-compose/prometheus (Task 7). Контракты `telemetry.raw`/`telemetry.solved` зашиты в Track/NavCore. Все разделы спеки имеют задачу.
- **Placeholder-скан:** TBD/«обработать ошибки» отсутствуют — весь код приведён целиком.
- **Согласованность типов:** `NavCore.solve`/`process_message`/`broadcast_solved`/`manager.broadcast`/`Track.message` — имена и формы сообщений совпадают между задачами; имена метрик (`nav_position_error_meters`, `nav_solution_confidence`) совпадают с `app/core/metrics.py`.
- **Осознанные заглушки:** боевого частичного фильтра/DEM-корреляции нет (только счисление); `nav_position_error` из truth-канала; gRPC-границы decision #9 — вне плана.
