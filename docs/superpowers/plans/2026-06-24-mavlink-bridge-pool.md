# Много-дроновый пул в mavlink-bridge (фаза 3B) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Превратить одно-дроновый mavlink-bridge в много-дроновый: реестр `aircraft_id → дрон`, маршрутизация команд и fan-out телеметрии по `aircraft_id`, изоляция отказов, метрика подключённости.

**Architecture:** Новый `pool.py` (`MavsdkPool`) держит per-board supervised-таски (коннект с ретраем, телеметрия в общий `Egress`), маршрутизирует команды по `aircraft_id`. Состав роя — из конфига (`MAVLINK_BOARDS`) через seam `Discovery`. Каждый `System()` — свой gRPC-порт. Метрики — минимальный prometheus-экспортёр. `MavsdkClient`/`Egress`/`commands`/`mapper` почти не меняются.

**Tech Stack:** Python 3.11, MAVSDK-Python 3.15.3, aio-pika, websockets, prometheus-client, pytest 8.3.4 (без pytest-asyncio — async-тесты через `asyncio.run`).

## Global Constraints

- **Python 3.11**, через `uv`; тесты — `cd services/mavlink-bridge && uv run pytest`.
- **Стиль комментариев (строго, корневой `CLAUDE.md`):** над каждой функцией/методом — 1–3 слова по-русски; внутри каждого класса — один UPPERCASE-докстринг 3–5 слов по-русски; в конце каждого класса — пример использования (строка-комментарий допустима); других комментариев нет. Type hints обязательны.
- **Async-тесты — через `asyncio.run(...)`** (в мосте НЕТ pytest-asyncio; см. `tests/test_commands.py`). Не использовать `async def test_...`.
- **Тех-ограничение:** каждый `System()` поднимает bundled `mavsdk_server` на своём порту — пул раздаёт `server_port = base + index` (1-based); legacy один борт → `base` сам.
- **Список дронов:** env `MAVLINK_BOARDS` = `id@system_address` через запятую; пусто → legacy `[BoardInfo("1", MAVLINK_SYSTEM_ADDRESS, base)]`.
- **Маршрутизация:** команда по `aircraft_id`; нет борта / не подключён → drop + лог + `routing_miss()`, сообщение **ack** (вызывающий игнорирует `False`).
- **Метрики:** `mavlink_board_connected{aircraft_id}` (0/1), `mavlink_routing_misses_total`; порт `METRICS_PORT` дефолт `9100` (как `worker`).
- **Тело очереди неизменно:** `{aircraft_id, command, params}` (`commands.decode_command`).
- **Обратная совместимость:** пустой `MAVLINK_BOARDS` оставляет поведение одного борта `"1"`.

---

## File Structure

```
services/mavlink-bridge/
  discovery.py      # НОВЫЙ: BoardInfo + Discovery(Protocol) + StaticDiscovery
  pool.py           # НОВЫЙ: BoardSlot + MavsdkPool (реестр/serve/route) — ядро
  metrics.py        # НОВЫЙ: BridgeMetrics + start_metrics_server
  config.py         # МОДИФ: +boards/base_port/metrics_port, _parse_boards
  mavsdk_client.py  # МОДИФ: connect(..., system_address, server_port) → System(port=...)
  main.py           # МОДИФ: discovery+pool+metrics, петля команд через pool.route
  CLAUDE.md         # МОДИФ
  pyproject.toml    # МОДИФ: +prometheus-client
docker-compose.yml          # МОДИФ: MAVLINK_BOARDS, MAVSDK_SERVER_BASE_PORT, METRICS_PORT
infra/prometheus/prometheus.yml  # МОДИФ: scrape-джоба mavlink-bridge
```

---

### Task 1: `discovery.py` — состав роя

**Files:**
- Create: `services/mavlink-bridge/discovery.py`
- Test: `services/mavlink-bridge/tests/test_discovery.py`

**Interfaces:**
- Produces:
  - `BoardInfo(aircraft_id: str, system_address: str, server_port: int)` (frozen dataclass);
  - `Discovery` (Protocol) с методом `boards(self) -> AsyncIterator[BoardInfo]`;
  - `StaticDiscovery(boards: list[BoardInfo])` с async-методом `boards()`.

- [ ] **Step 1: Написать падающий тест**

Create `services/mavlink-bridge/tests/test_discovery.py`:

```python
import asyncio

from discovery import BoardInfo, StaticDiscovery


# Дескриптор неизменяем
def test_board_info_fields() -> None:
    info = BoardInfo("1", "udpin://0.0.0.0:14540", 50052)
    assert info.aircraft_id == "1"
    assert info.system_address == "udpin://0.0.0.0:14540"
    assert info.server_port == 50052


# Статика отдаёт seed
def test_static_discovery_yields_seed() -> None:
    seed = [BoardInfo("1", "a", 50052), BoardInfo("2", "b", 50053)]
    disc = StaticDiscovery(seed)

    async def _collect() -> list[BoardInfo]:
        return [info async for info in disc.boards()]

    assert asyncio.run(_collect()) == seed


# Пустой seed
def test_static_discovery_empty() -> None:
    async def _collect() -> list[BoardInfo]:
        return [info async for info in StaticDiscovery([]).boards()]

    assert asyncio.run(_collect()) == []
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_discovery.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'discovery'`

- [ ] **Step 3: Реализовать `discovery.py`**

Create `services/mavlink-bridge/discovery.py`:

```python
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class BoardInfo:
    """ДЕСКРИПТОР БОРТА РОЯ"""

    aircraft_id: str
    system_address: str
    server_port: int


# Пример использования
# info = BoardInfo("1", "udpin://0.0.0.0:14540", 50052)


class Discovery(Protocol):
    """ИСТОЧНИК СОСТАВА РОЯ"""

    # Перебор бортов
    def boards(self) -> AsyncIterator[BoardInfo]: ...


# Пример использования
# async for info in discovery.boards():
#     ...


class StaticDiscovery:
    """СТАТИЧЕСКИЙ СОСТАВ РОЯ"""

    def __init__(self, boards: list[BoardInfo]) -> None:
        self._boards = boards

    # Перебор бортов
    async def boards(self) -> AsyncIterator[BoardInfo]:
        for info in self._boards:
            yield info


# Пример использования
# disc = StaticDiscovery([BoardInfo("1", "udpin://0.0.0.0:14540", 50052)])
```

- [ ] **Step 4: Запустить тест — убедиться, что проходит**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_discovery.py -q`
Expected: PASS (3 passed)

- [ ] **Step 5: Commit**

```bash
git add services/mavlink-bridge/discovery.py services/mavlink-bridge/tests/test_discovery.py
git commit -m "feat(mavlink-bridge): BoardInfo + Discovery + StaticDiscovery"
```

---

### Task 2: `config.py` — состав роя из env

**Files:**
- Modify: `services/mavlink-bridge/config.py`
- Test: `services/mavlink-bridge/tests/test_config.py`

**Interfaces:**
- Consumes: `BoardInfo` (Task 1).
- Produces: поля `Config.boards: list[BoardInfo]`, `Config.mavsdk_server_base_port: int`, `Config.metrics_port: int`; функция `_parse_boards`.

- [ ] **Step 1: Дописать падающий тест**

Добавить в конец `services/mavlink-bridge/tests/test_config.py`:

```python
from discovery import BoardInfo


# Пустой список → legacy один борт
def test_boards_legacy_fallback(monkeypatch) -> None:
    monkeypatch.delenv("MAVLINK_BOARDS", raising=False)
    monkeypatch.delenv("MAVSDK_SERVER_BASE_PORT", raising=False)
    monkeypatch.setenv("MAVLINK_SYSTEM_ADDRESS", "udpin://0.0.0.0:14540")
    cfg = Config.from_env()
    assert cfg.boards == [BoardInfo("1", "udpin://0.0.0.0:14540", 50051)]


# Список бортов с портами base+i
def test_boards_parsed(monkeypatch) -> None:
    monkeypatch.setenv("MAVLINK_BOARDS", "1@udpin://0.0.0.0:14540,2@udpin://0.0.0.0:14541")
    monkeypatch.delenv("MAVSDK_SERVER_BASE_PORT", raising=False)
    cfg = Config.from_env()
    assert cfg.boards == [
        BoardInfo("1", "udpin://0.0.0.0:14540", 50052),
        BoardInfo("2", "udpin://0.0.0.0:14541", 50053),
    ]


# Метрик-порт по умолчанию и override
def test_metrics_port(monkeypatch) -> None:
    monkeypatch.delenv("METRICS_PORT", raising=False)
    assert Config.from_env().metrics_port == 9100
    monkeypatch.setenv("METRICS_PORT", "9111")
    assert Config.from_env().metrics_port == 9111
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_config.py -q`
Expected: FAIL with `AttributeError`/`TypeError` (нет `cfg.boards`/новых полей)

- [ ] **Step 3: Реализовать изменения в `config.py`**

Заменить содержимое `services/mavlink-bridge/config.py` на:

```python
import os
from dataclasses import dataclass

from discovery import BoardInfo


# Чтение env
def _env(key: str, fallback: str) -> str:
    value = os.environ.get(key)
    return value if value else fallback


# Разбор состава роя
def _parse_boards(raw: str, base_port: int, fallback_address: str) -> list[BoardInfo]:
    raw = raw.strip()
    if not raw:
        return [BoardInfo("1", fallback_address, base_port)]
    boards: list[BoardInfo] = []
    for index, item in enumerate(raw.split(","), start=1):
        aircraft_id, _, address = item.strip().partition("@")
        boards.append(BoardInfo(aircraft_id.strip(), address.strip(), base_port + index))
    return boards


@dataclass(frozen=True)
class Config:
    """НАСТРОЙКИ MAVLINK-МОСТА"""

    system_address: str
    ingestion_ws_url: str
    rabbitmq_url: str
    commands_queue: str
    gnss_min_fix: int
    gnss_min_satellites: int
    egress_buffer_size: int
    egress_backoff_base: float
    egress_backoff_max: float
    boards: list[BoardInfo]
    mavsdk_server_base_port: int
    metrics_port: int

    # Сборка из окружения
    @classmethod
    def from_env(cls) -> "Config":
        system_address = _env("MAVLINK_SYSTEM_ADDRESS", "udpin://0.0.0.0:14540")
        base_port = int(_env("MAVSDK_SERVER_BASE_PORT", "50051"))
        return cls(
            system_address=system_address,
            ingestion_ws_url=_env("INGESTION_WS_URL", "ws://ingestion:8080/ws"),
            rabbitmq_url=_env("RABBITMQ_URL", "amqp://bespilotki:bespilotki@rabbitmq:5672/"),
            commands_queue=_env("COMMANDS_QUEUE", "commands.mavlink"),
            gnss_min_fix=int(_env("GNSS_MIN_FIX", "3")),
            gnss_min_satellites=int(_env("GNSS_MIN_SATELLITES", "6")),
            egress_buffer_size=int(_env("EGRESS_BUFFER_SIZE", "1000")),
            egress_backoff_base=float(_env("EGRESS_BACKOFF_BASE", "0.5")),
            egress_backoff_max=float(_env("EGRESS_BACKOFF_MAX", "30.0")),
            boards=_parse_boards(os.environ.get("MAVLINK_BOARDS", ""), base_port, system_address),
            mavsdk_server_base_port=base_port,
            metrics_port=int(_env("METRICS_PORT", "9100")),
        )


# Пример использования
cfg = Config.from_env()
print(cfg.ingestion_ws_url)
```

- [ ] **Step 4: Запустить тесты — убедиться, что проходят**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_config.py -q`
Expected: PASS (7 passed)

- [ ] **Step 5: Commit**

```bash
git add services/mavlink-bridge/config.py services/mavlink-bridge/tests/test_config.py
git commit -m "feat(mavlink-bridge): парсинг MAVLINK_BOARDS + порты сервера/метрик"
```

---

### Task 3: `metrics.py` — prometheus-экспортёр

**Files:**
- Create: `services/mavlink-bridge/metrics.py`
- Modify: `services/mavlink-bridge/pyproject.toml`
- Test: `services/mavlink-bridge/tests/test_metrics.py`

**Interfaces:**
- Produces:
  - `BridgeMetrics(registry=None)` с методами `set_connected(aircraft_id: str, connected: bool) -> None` и `routing_miss() -> None`;
  - `start_metrics_server(port: int) -> None`.

- [ ] **Step 1: Добавить зависимость**

В `services/mavlink-bridge/pyproject.toml` в список `dependencies` добавить строку (после `websockets`):

```toml
    "prometheus-client==0.21.1",
```

Затем установить: `cd services/mavlink-bridge && uv sync`

- [ ] **Step 2: Написать падающий тест**

Create `services/mavlink-bridge/tests/test_metrics.py`:

```python
from prometheus_client import CollectorRegistry

from metrics import BridgeMetrics


# Статус борта 1/0
def test_set_connected() -> None:
    reg = CollectorRegistry()
    metrics = BridgeMetrics(reg)
    metrics.set_connected("1", True)
    assert reg.get_sample_value("mavlink_board_connected", {"aircraft_id": "1"}) == 1.0
    metrics.set_connected("1", False)
    assert reg.get_sample_value("mavlink_board_connected", {"aircraft_id": "1"}) == 0.0


# Счётчик промахов
def test_routing_miss() -> None:
    reg = CollectorRegistry()
    metrics = BridgeMetrics(reg)
    metrics.routing_miss()
    metrics.routing_miss()
    assert reg.get_sample_value("mavlink_routing_misses_total") == 2.0
```

- [ ] **Step 3: Запустить тест — убедиться, что падает**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_metrics.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'metrics'`

- [ ] **Step 4: Реализовать `metrics.py`**

Create `services/mavlink-bridge/metrics.py`:

```python
from prometheus_client import CollectorRegistry, Counter, Gauge, start_http_server


class BridgeMetrics:
    """МЕТРИКИ ПУЛА МОСТА"""

    def __init__(self, registry: CollectorRegistry | None = None) -> None:
        self._connected = Gauge(
            "mavlink_board_connected",
            "Подключён ли борт",
            ["aircraft_id"],
            registry=registry,
        )
        self._misses = Counter(
            "mavlink_routing_misses_total",
            "Промахи маршрутизации команд",
            registry=registry,
        )

    # Статус подключения
    def set_connected(self, aircraft_id: str, connected: bool) -> None:
        self._connected.labels(aircraft_id=aircraft_id).set(1.0 if connected else 0.0)

    # Промах маршрута
    def routing_miss(self) -> None:
        self._misses.inc()


# Пример использования
# metrics = BridgeMetrics()
# metrics.set_connected("1", True)


# Старт экспортёра
def start_metrics_server(port: int) -> None:
    start_http_server(port)
```

Примечание: `Gauge(..., registry=None)` регистрирует в дефолтном `REGISTRY` (прод-путь); в тестах передаётся изолированный `CollectorRegistry`, поэтому повторное создание не конфликтует.

- [ ] **Step 5: Запустить тест — убедиться, что проходит**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_metrics.py -q`
Expected: PASS (2 passed)

- [ ] **Step 6: Commit**

```bash
git add services/mavlink-bridge/metrics.py services/mavlink-bridge/tests/test_metrics.py services/mavlink-bridge/pyproject.toml services/mavlink-bridge/uv.lock
git commit -m "feat(mavlink-bridge): BridgeMetrics + prometheus-экспортёр"
```

---

### Task 4: `pool.py` — реестр, обслуживание, маршрутизация

**Files:**
- Create: `services/mavlink-bridge/pool.py`
- Test: `services/mavlink-bridge/tests/test_pool.py`

**Interfaces:**
- Consumes: `BoardInfo`/`Discovery` (Task 1), `Config` (Task 2), `Egress`/`backoff_delay` (`egress`), `commands.dispatch`/`commands.Command`.
- Produces:
  - `BoardSlot(info: BoardInfo)` с полями `info`, `client`, `connected`, `task`;
  - `MavsdkPool(connect_factory, egress, metrics, cfg)` с методами `add_board(info) -> BoardSlot`, `async _serve_once(slot) -> None`, `async _serve_board(slot) -> None`, `async run(discovery) -> None`, `stop() -> None`, `async route(cmd) -> bool`.
  - `connect_factory` — `async (BoardInfo) -> client`; `metrics` — объект с `set_connected(aircraft_id, bool)` и `routing_miss()`.

- [ ] **Step 1: Написать падающий тест**

Create `services/mavlink-bridge/tests/test_pool.py`:

```python
import asyncio

from commands import Command
from config import Config
from discovery import BoardInfo
from pool import MavsdkPool


def _cfg(backoff_base: float = 0.5, backoff_max: float = 30.0) -> Config:
    return Config(
        system_address="udpin://0.0.0.0:14540",
        ingestion_ws_url="ws://x/ws",
        rabbitmq_url="amqp://x",
        commands_queue="commands.mavlink",
        gnss_min_fix=3,
        gnss_min_satellites=6,
        egress_buffer_size=1000,
        egress_backoff_base=backoff_base,
        egress_backoff_max=backoff_max,
        boards=[],
        mavsdk_server_base_port=50051,
        metrics_port=9100,
    )


class FakeEgress:
    def __init__(self) -> None:
        self.sent: list = []

    async def send(self, payload) -> None:
        self.sent.append(payload)


class FakeMetrics:
    def __init__(self) -> None:
        self.events: list = []
        self.misses = 0

    def set_connected(self, aircraft_id: str, connected: bool) -> None:
        self.events.append((aircraft_id, connected))

    def routing_miss(self) -> None:
        self.misses += 1


class FakeClient:
    def __init__(self) -> None:
        self.calls: list = []

    async def arm(self) -> None:
        self.calls.append(("arm",))


class StreamingClient:
    def __init__(self, frames: list) -> None:
        self._frames = frames

    async def telemetry(self, cfg):
        for frame in self._frames:
            yield frame


class StoppingClient:
    def __init__(self, frames: list, pool: "MavsdkPool") -> None:
        self._frames = frames
        self._pool = pool

    async def telemetry(self, cfg):
        for frame in self._frames:
            yield frame
        self._pool.stop()


# Команда уходит подключённому борту
def test_route_hits_connected_board() -> None:
    pool = MavsdkPool(None, FakeEgress(), FakeMetrics(), _cfg())
    slot = pool.add_board(BoardInfo("2", "addr", 50053))
    client = FakeClient()
    slot.client = client
    slot.connected = True
    ok = asyncio.run(pool.route(Command("2", "arm", {})))
    assert ok is True
    assert client.calls == [("arm",)]


# Неизвестный id — промах
def test_route_miss_unknown_id() -> None:
    metrics = FakeMetrics()
    pool = MavsdkPool(None, FakeEgress(), metrics, _cfg())
    ok = asyncio.run(pool.route(Command("99", "arm", {})))
    assert ok is False
    assert metrics.misses == 1


# Борт не подключён — промах
def test_route_miss_disconnected_board() -> None:
    metrics = FakeMetrics()
    pool = MavsdkPool(None, FakeEgress(), metrics, _cfg())
    pool.add_board(BoardInfo("2", "addr", 50053))
    ok = asyncio.run(pool.route(Command("2", "arm", {})))
    assert ok is False
    assert metrics.misses == 1


# Телеметрия льётся в egress
def test_serve_once_streams_to_egress() -> None:
    egress = FakeEgress()
    metrics = FakeMetrics()

    async def factory(info):
        return StreamingClient(["f1", "f2"])

    pool = MavsdkPool(factory, egress, metrics, _cfg())
    slot = pool.add_board(BoardInfo("1", "addr", 50052))
    asyncio.run(pool._serve_once(slot))
    assert egress.sent == ["f1", "f2"]
    assert metrics.events[0] == ("1", True)
    assert metrics.events[-1] == ("1", False)
    assert slot.connected is False


# Сбой коннекта не роняет
def test_serve_once_connect_failure() -> None:
    egress = FakeEgress()
    metrics = FakeMetrics()

    async def factory(info):
        raise OSError("борт выключен")

    pool = MavsdkPool(factory, egress, metrics, _cfg())
    slot = pool.add_board(BoardInfo("1", "addr", 50052))
    asyncio.run(pool._serve_once(slot))
    assert egress.sent == []
    assert slot.connected is False
    assert metrics.events[-1] == ("1", False)


# Hot-join: падение → ретрай → подключение
def test_serve_board_retries_until_connected() -> None:
    egress = FakeEgress()
    metrics = FakeMetrics()
    holder: dict = {}
    attempts = {"n": 0}

    async def factory(info):
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise OSError("борт выключен")
        return StoppingClient(["f1"], holder["pool"])

    pool = MavsdkPool(factory, egress, metrics, _cfg(backoff_base=0.0, backoff_max=0.0))
    holder["pool"] = pool
    slot = pool.add_board(BoardInfo("1", "addr", 50052))
    asyncio.run(pool._serve_board(slot))
    assert attempts["n"] == 2
    assert egress.sent == ["f1"]
    assert ("1", True) in metrics.events
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_pool.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'pool'`

- [ ] **Step 3: Реализовать `pool.py`**

Create `services/mavlink-bridge/pool.py`:

```python
import asyncio

import commands
from config import Config
from discovery import BoardInfo, Discovery
from egress import Egress, backoff_delay


class BoardSlot:
    """СЛОТ БОРТА В ПУЛЕ"""

    def __init__(self, info: BoardInfo) -> None:
        self.info = info
        self.client: object | None = None
        self.connected = False
        self.task: asyncio.Task[None] | None = None


# Пример использования
# slot = BoardSlot(BoardInfo("1", "udpin://0.0.0.0:14540", 50052))


class MavsdkPool:
    """ПУЛ ДРОНОВ ПО AIRCRAFT_ID"""

    def __init__(self, connect_factory, egress: Egress, metrics, cfg: Config) -> None:
        self._connect = connect_factory
        self._egress = egress
        self._metrics = metrics
        self._cfg = cfg
        self._boards: dict[str, BoardSlot] = {}
        self._running = True

    # Регистрация борта
    def add_board(self, info: BoardInfo) -> BoardSlot:
        slot = self._boards.get(info.aircraft_id)
        if slot is None:
            slot = BoardSlot(info)
            self._boards[info.aircraft_id] = slot
        return slot

    # Один цикл обслуживания
    async def _serve_once(self, slot: BoardSlot) -> None:
        try:
            slot.client = await self._connect(slot.info)
            slot.connected = True
            self._metrics.set_connected(slot.info.aircraft_id, True)
            print(f"[mavlink-bridge] борт {slot.info.aircraft_id} подключён", flush=True)
            async for frame in slot.client.telemetry(self._cfg):
                await self._egress.send(frame)
        except Exception as exc:
            print(f"[mavlink-bridge] борт {slot.info.aircraft_id} ошибка: {exc}", flush=True)
        finally:
            slot.connected = False
            self._metrics.set_connected(slot.info.aircraft_id, False)
            print(f"[mavlink-bridge] борт {slot.info.aircraft_id} отключён", flush=True)

    # Обслуживание борта
    async def _serve_board(self, slot: BoardSlot) -> None:
        attempt = 0
        while self._running:
            await self._serve_once(slot)
            if not self._running:
                break
            await asyncio.sleep(
                backoff_delay(attempt, self._cfg.egress_backoff_base, self._cfg.egress_backoff_max)
            )
            attempt += 1

    # Запуск пула
    async def run(self, discovery: Discovery) -> None:
        async for info in discovery.boards():
            slot = self.add_board(info)
            if slot.task is None:
                slot.task = asyncio.create_task(self._serve_board(slot))
        await asyncio.gather(*(s.task for s in self._boards.values() if s.task is not None))

    # Остановка
    def stop(self) -> None:
        self._running = False

    # Маршрутизация команды
    async def route(self, cmd: commands.Command) -> bool:
        slot = self._boards.get(cmd.aircraft_id)
        if slot is None or not slot.connected:
            print(f"[mavlink-bridge] нет борта {cmd.aircraft_id} для {cmd.name!r}", flush=True)
            self._metrics.routing_miss()
            return False
        return await commands.dispatch(slot.client, cmd)


# Пример использования
# pool = MavsdkPool(connect_factory, egress, metrics, cfg)
# await pool.run(StaticDiscovery(cfg.boards))
```

- [ ] **Step 4: Запустить тест — убедиться, что проходит**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_pool.py -q`
Expected: PASS (6 passed)

- [ ] **Step 5: Commit**

```bash
git add services/mavlink-bridge/pool.py services/mavlink-bridge/tests/test_pool.py
git commit -m "feat(mavlink-bridge): MavsdkPool — реестр, обслуживание, маршрутизация"
```

---

### Task 5: `main.py` + `mavsdk_client.py` — перешивка на пул

**Files:**
- Modify: `services/mavlink-bridge/main.py`
- Modify: `services/mavlink-bridge/mavsdk_client.py`
- Test: `services/mavlink-bridge/tests/test_main.py`

**Interfaces:**
- Consumes: `MavsdkPool` (Task 4), `StaticDiscovery` (Task 1), `BridgeMetrics`/`start_metrics_server` (Task 3), `Config` (Task 2), `commands.decode_command`.
- Produces: `async handle_message(pool, body: bytes) -> None` (декод + маршрут, всегда без исключения); `MavsdkClient.connect(cfg, aircraft_id, system_address, server_port)`.

- [ ] **Step 1: Написать падающий тест**

Create `services/mavlink-bridge/tests/test_main.py`:

```python
import asyncio
import json

from commands import Command
from main import handle_message


class FakePool:
    def __init__(self) -> None:
        self.routed: list = []

    async def route(self, cmd: Command) -> bool:
        self.routed.append(cmd)
        return True


# Валидная команда маршрутизируется
def test_handle_message_routes() -> None:
    pool = FakePool()
    body = json.dumps({"aircraft_id": "2", "command": "arm", "params": {}}).encode()
    asyncio.run(handle_message(pool, body))
    assert pool.routed == [Command("2", "arm", {})]


# Мусор игнорируется без падения
def test_handle_message_ignores_garbage() -> None:
    pool = FakePool()
    asyncio.run(handle_message(pool, b"not-json"))
    assert pool.routed == []
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_main.py -q`
Expected: FAIL with `ImportError: cannot import name 'handle_message' from 'main'`

- [ ] **Step 3: Обновить `mavsdk_client.py`**

В `services/mavlink-bridge/mavsdk_client.py` заменить метод `connect` (строки с `@classmethod ... return cls(system, aircraft_id, cfg)`) на:

```python
    # Подключение к серверу
    @classmethod
    async def connect(
        cls,
        cfg: Config,
        aircraft_id: str = "1",
        system_address: str | None = None,
        server_port: int = 50051,
    ) -> "MavsdkClient":
        address = system_address if system_address else cfg.system_address
        system = System(port=server_port)
        await system.connect(system_address=address)
        async for state in system.core.connection_state():
            if state.is_connected:
                break
        return cls(system, aircraft_id, cfg)
```

- [ ] **Step 4: Переписать `main.py`**

Заменить содержимое `services/mavlink-bridge/main.py` на:

```python
import asyncio

import aio_pika

import commands
from config import Config
from discovery import StaticDiscovery
from egress import Egress
from mavsdk_client import MavsdkClient
from metrics import BridgeMetrics, start_metrics_server
from pool import MavsdkPool


# Декод и маршрут
async def handle_message(pool: MavsdkPool, body: bytes) -> None:
    cmd = commands.decode_command(body)
    if cmd is not None:
        await pool.route(cmd)


# Петля команд
async def run_commands(pool: MavsdkPool, cfg: Config) -> None:
    connection = await aio_pika.connect_robust(cfg.rabbitmq_url)
    channel = await connection.channel()
    queue = await channel.declare_queue(cfg.commands_queue, durable=True)
    async with queue.iterator() as it:
        async for message in it:
            async with message.process():
                await handle_message(pool, message.body)


# Запуск моста
async def main() -> None:
    cfg = Config.from_env()
    metrics = BridgeMetrics()
    start_metrics_server(cfg.metrics_port)
    egress = Egress(
        cfg.ingestion_ws_url,
        buffer_size=cfg.egress_buffer_size,
        backoff_base=cfg.egress_backoff_base,
        backoff_max=cfg.egress_backoff_max,
    )
    await egress.connect()

    async def _connect(info):
        return await MavsdkClient.connect(cfg, info.aircraft_id, info.system_address, info.server_port)

    pool = MavsdkPool(_connect, egress, metrics, cfg)
    print("[mavlink-bridge] пул запущен", flush=True)
    await asyncio.gather(pool.run(StaticDiscovery(cfg.boards)), run_commands(pool, cfg))


if __name__ == "__main__":
    asyncio.run(main())
```

- [ ] **Step 5: Запустить тесты — убедиться, что проходят**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_main.py -q`
Expected: PASS (2 passed)

- [ ] **Step 6: Прогнать весь набор моста**

Run: `cd services/mavlink-bridge && uv run pytest -q`
Expected: PASS (все тесты зелёные, регрессий нет)

- [ ] **Step 7: Commit**

```bash
git add services/mavlink-bridge/main.py services/mavlink-bridge/mavsdk_client.py services/mavlink-bridge/tests/test_main.py
git commit -m "feat(mavlink-bridge): перешивка main на пул + per-board server_port"
```

---

### Task 6: compose, prometheus, документация

**Files:**
- Modify: `docker-compose.yml`
- Modify: `infra/prometheus/prometheus.yml`
- Modify: `services/mavlink-bridge/CLAUDE.md`

**Interfaces:**
- Consumes: env-контракт (Task 2), метрик-порт (Task 3).

- [ ] **Step 1: Обновить `docker-compose.yml`**

В сервисе `mavlink-bridge` (блок `environment:`) добавить три переменные (после `GNSS_MIN_SATELLITES`):

```yaml
      MAVLINK_BOARDS: "1@udpin://0.0.0.0:14540"
      MAVSDK_SERVER_BASE_PORT: "50051"
      METRICS_PORT: "9100"
```

(Один борт по умолчанию — обратная совместимость; для роя список расширяется, напр.
`"1@udpin://0.0.0.0:14540,2@udpin://0.0.0.0:14541"`.)

- [ ] **Step 2: Обновить `infra/prometheus/prometheus.yml`**

В `scrape_configs` добавить джобу (после блока `worker`):

```yaml
  # MAVLink-мост: подключённость бортов роя и промахи маршрутизации
  - job_name: mavlink-bridge
    static_configs:
      - targets: ["mavlink-bridge:9100"]
```

- [ ] **Step 3: Обновить `services/mavlink-bridge/CLAUDE.md`**

Заменить содержимое `services/mavlink-bridge/CLAUDE.md` на:

```markdown
# CLAUDE.md — сервис mavlink-bridge (Python)

**Назначение.** Мост MAVLink ↔ внутренний контракт. Через MAVSDK-Python говорит с
встроенным `mavsdk_server` (bundled, авто-старт), переводит телеметрию борта во
внутренний JSON и шлёт в `ingestion /ws`; команды берёт из RabbitMQ `commands.mavlink`
и исполняет высокоуровневыми вызовами MAVSDK (Action/…).

**Расположение.** `services/mavlink-bridge/` (Python 3.11, `uv`).

**Поток.** борт (UDP) → bridge (bundled mavsdk_server авто-старт, порт на борт) → ingestion /ws → telemetry.raw;
и commands.mavlink → bridge → нужный борт по `aircraft_id`.

**Ядро.** `mapper.py` — чистые функции перевода, главный объект тестов; GNSS-denied
решение (`gnss_state`) по `fix_type`/`num_satellites` — здесь. `pool.py` — реестр
`aircraft_id → дрон`, обслуживание и маршрутизация.

**Пул роя (фаза 3B).** `MavsdkPool` держит per-board supervised-таск: коннект с ретраем
(fail-soft, hot-join), телеметрия в общий `Egress`, маршрутизация команд по `aircraft_id`
(промах → drop+лог+метрика, ack). Состав роя — `MAVLINK_BOARDS` через seam `Discovery`
(`StaticDiscovery`). Каждый `System()` — свой gRPC-порт `base+i` (иначе коллизия на 50051).

**Окружение.** `MAVLINK_SYSTEM_ADDRESS` (legacy один борт, дефолт `udpin://0.0.0.0:14540`),
`MAVLINK_BOARDS` (`id@address` через запятую; пусто → legacy), `MAVSDK_SERVER_BASE_PORT`
(дефолт `50051`), `METRICS_PORT` (дефолт `9100`), `INGESTION_WS_URL`, `RABBITMQ_URL`,
`COMMANDS_QUEUE`, `GNSS_MIN_FIX`, `GNSS_MIN_SATELLITES`, `EGRESS_BUFFER_SIZE`,
`EGRESS_BACKOFF_BASE`, `EGRESS_BACKOFF_MAX`.

**Метрики.** Prometheus-экспортёр на `METRICS_PORT`: `mavlink_board_connected{aircraft_id}`
(0/1), `mavlink_routing_misses_total`. Scrape-таргет `mavlink-bridge:9100`.

**Швы (готово, фаза 1).** Команды `mission_*`/`offboard_*`/`param_*` на плагинах MAVSDK;
`egress` — reconnect с бэкоффом + bounded buffer. Контракты — в `commands._HANDLERS`,
трансляция waypoints — в `mapper.build_mission_items`.

**Куда растёт (фазы 3A/4).** Реестр поддерживаемых моделей в БД (app-модуль `catalog` +
проверка в `fleet`); live sysid-autodiscovery за интерфейсом `Discovery`; боевые
mission/offboard стейт-машины с мониторингом `mission_progress`.

**Стиль.** Комментарии — по корневому `CLAUDE.md`.
```

- [ ] **Step 4: Прогнать весь набор моста (sanity)**

Run: `cd services/mavlink-bridge && uv run pytest -q`
Expected: PASS (без регрессий)

- [ ] **Step 5: Commit**

```bash
git add docker-compose.yml infra/prometheus/prometheus.yml services/mavlink-bridge/CLAUDE.md
git commit -m "chore(mavlink-bridge): MAVLINK_BOARDS + scrape метрик + CLAUDE.md"
```

---

## Self-Review

**1. Spec coverage:**
- Список дронов в env `MAVLINK_BOARDS` + legacy-fallback → Task 2 (`_parse_boards`). ✓
- Discovery seam (`Discovery`/`StaticDiscovery`) → Task 1. ✓
- Per-board server_port `base+i` → Task 2 (порт) + Task 5 (`System(port=...)`). ✓
- Реестр `aircraft_id → дрон`, обслуживание, маршрутизация → Task 4 (`MavsdkPool`). ✓
- Конкурентно, fail-soft, ретрай, hot-join, изоляция → Task 4 (`_serve_once`/`_serve_board`, catch-all). ✓
- Маршрутизация: промах → drop+лог+метрика, ack → Task 4 (`route` → `False`) + Task 5 (`handle_message` всегда ack). ✓
- Телеметрия в общий Egress (fan-out) → Task 4 (`_serve_once` → `egress.send`) + Task 5 (`run`). ✓
- Метрика gauge + counter + экспортёр → Task 3 (`BridgeMetrics`/`start_metrics_server`). ✓
- prometheus-client в зависимостях → Task 3. ✓
- compose env + scrape-таргет → Task 6. ✓
- Документация → Task 6. ✓
- Часть A (реестр моделей в БД) — вне scope, отдельная спека. ✓ (нет задачи — верно)

**2. Placeholder scan:** код приведён полностью в каждом шаге; плейсхолдеров нет. Чисто.

**3. Type consistency:**
- `BoardInfo(aircraft_id, system_address, server_port)` един между Task 1 (опр.), Task 2 (`_parse_boards`), Task 4/5 (использование). ✓
- `Config.boards/mavsdk_server_base_port/metrics_port` — Task 2 (опр.) → Task 4 (`_cfg` в тесте), Task 5 (`cfg.boards`, `cfg.metrics_port`). ✓
- `MavsdkPool(connect_factory, egress, metrics, cfg)` + `add_board/_serve_once/_serve_board/run/stop/route` — Task 4 (опр.) → Task 5 (`MavsdkPool(_connect, egress, metrics, cfg)`, `pool.run`, `pool.route`). ✓
- `BridgeMetrics.set_connected(aircraft_id, connected)`/`routing_miss()` — Task 3 (опр.) → Task 4 (фейк с теми же методами) → Task 5 (`BridgeMetrics()`). ✓
- `MavsdkClient.connect(cfg, aircraft_id, system_address, server_port)` — Task 5 (опр.) → Task 5 `_connect` (вызов с теми же 4 позиционными). ✓
- `handle_message(pool, body)` — Task 5 (опр.) → Task 5 (`run_commands` вызывает). ✓
- `backoff_delay(attempt, base, cap)` — существующий `egress`, использован в Task 4. ✓
```
