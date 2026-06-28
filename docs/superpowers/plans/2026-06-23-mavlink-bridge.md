# MAVLink-мост (`services/mavlink-bridge`) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Поднять Python-сервис-мост, который переводит MAVLink-телеметрию (через MAVSDK-Python) во внутренний контракт проекта и отдаёт её в `ingestion /ws`, а команды принимает из RabbitMQ и исполняет высокоуровневыми вызовами MAVSDK.

**Architecture:** Отдельный сервис `services/mavlink-bridge` (Python, `uv`). Тяжёлый MAVLink-IO держит `mavsdk_server` (C++, отдельный контейнер); bridge — gRPC-клиент к нему через MAVSDK-Python. Телеметрия: MAVSDK → чистый `mapper` → WS-клиент `egress` → `ingestion /ws` → `telemetry.raw`. Команды: RabbitMQ `commands.mavlink` → `commands` → вызовы `mavsdk_client`. `ingestion`/`worker` не меняются.

**Tech Stack:** Python 3.11, uv, MAVSDK-Python 3.15.3, aio-pika 9.5.4, websockets 14.1, pytest 8.3.4.

## Global Constraints

- **Python 3.11**, ставится через `uv`, `pyproject.toml` с `[tool.uv] package = false`, `pythonpath = ["."]`, `testpaths = ["tests"]` — как `services/worker`.
- **Пины зависимостей точные:** `mavsdk==3.15.3`, `aio-pika==9.5.4`, `websockets==14.1`; dev: `pytest==8.3.4`.
- **Стиль комментариев (строго, по корневому `CLAUDE.md`):** над каждой функцией/методом — комментарий 1–3 слова по-русски; внутри каждого класса — один UPPERCASE-докстринг 3–5 слов по-русски; в конце каждого класса — пример использования. Других комментариев нет.
- **Внутренний контракт телеметрии** (выдаёт `mapper`, потребляет `worker`):
  `aircraft_id:str, ts:float, baro_alt:float, radar_alt:float, heading_imu:float, speed_imu:float, gnss_available:bool, gnss:{lat,lon}|null, truth:{lat,lon}|null`.
- **GNSS-denied пороги — в env:** `GNSS_MIN_FIX` (default `3` = FIX_3D), `GNSS_MIN_SATELLITES` (default `6`). MAVSDK `FixType`: NO_GPS=0, NO_FIX=1, FIX_2D=2, FIX_3D=3, FIX_DGPS=4, RTK_FLOAT=5, RTK_FIXED=6.
- **Имена очередей/эндпоинтов:** команды — `commands.mavlink` (durable); телеметрия наружу — WS `ingestion`; RabbitMQ default `amqp://bespilotki:bespilotki@rabbitmq:5672/`.
- **Git:** на момент написания каталог — не git-репозиторий. Если так и осталось, выполни `git init` перед Задачей 1; иначе шаги `commit` выполняй как есть.

---

## File Structure

```
services/mavlink-bridge/
  pyproject.toml         # зависимости, uv, pytest
  Dockerfile             # python:3.11-slim + uv (по образцу worker)
  config.py              # Config.from_env() — все настройки сервиса
  mapper.py              # ЧИСТЫЕ функции перевода (ядро, тестируется)
  commands.py            # Command + decode_command + dispatch
  mavsdk_client.py       # обёртка над MAVSDK System (телеметрия + команды)
  egress.py              # WS-клиент к ingestion /ws
  main.py                # оркестрация: телеметрия-петля + consumer команд
  tests/
    test_config.py
    test_mapper.py
    test_commands.py
    test_egress.py
    test_smoke.py
```

---

### Task 1: Скаффолд сервиса + конфиг

**Files:**
- Create: `services/mavlink-bridge/pyproject.toml`
- Create: `services/mavlink-bridge/Dockerfile`
- Create: `services/mavlink-bridge/config.py`
- Test: `services/mavlink-bridge/tests/test_config.py`

**Interfaces:**
- Produces: `Config` (frozen dataclass) с полями
  `mavsdk_server_url:str, mavsdk_server_port:int, system_address:str, ingestion_ws_url:str, rabbitmq_url:str, commands_queue:str, gnss_min_fix:int, gnss_min_satellites:int`
  и `Config.from_env() -> Config`.

- [ ] **Step 1: pyproject.toml**

Create `services/mavlink-bridge/pyproject.toml`:

```toml
[project]
name = "bespilotki-mavlink-bridge"
version = "0.1.0"
description = "MAVLink-мост: MAVSDK ↔ внутренний контракт телеметрии/команд"
requires-python = ">=3.11"
dependencies = [
    "mavsdk==3.15.3",
    "aio-pika==9.5.4",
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

- [ ] **Step 2: Dockerfile**

Create `services/mavlink-bridge/Dockerfile`:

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

- [ ] **Step 3: Write the failing test**

Create `services/mavlink-bridge/tests/test_config.py`:

```python
import os

from config import Config


# Дефолты
def test_from_env_defaults(monkeypatch) -> None:
    for key in (
        "MAVSDK_SERVER_URL", "MAVSDK_SERVER_PORT", "MAVLINK_SYSTEM_ADDRESS",
        "INGESTION_WS_URL", "RABBITMQ_URL", "COMMANDS_QUEUE",
        "GNSS_MIN_FIX", "GNSS_MIN_SATELLITES",
    ):
        monkeypatch.delenv(key, raising=False)
    cfg = Config.from_env()
    assert cfg.mavsdk_server_port == 50051
    assert cfg.commands_queue == "commands.mavlink"
    assert cfg.gnss_min_fix == 3
    assert cfg.gnss_min_satellites == 6


# Переопределение
def test_from_env_overrides(monkeypatch) -> None:
    monkeypatch.setenv("GNSS_MIN_SATELLITES", "9")
    monkeypatch.setenv("MAVSDK_SERVER_PORT", "50060")
    cfg = Config.from_env()
    assert cfg.gnss_min_satellites == 9
    assert cfg.mavsdk_server_port == 50060
```

- [ ] **Step 4: Run test to verify it fails**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_config.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'config'`

- [ ] **Step 5: Implement config.py**

Create `services/mavlink-bridge/config.py`:

```python
import os
from dataclasses import dataclass


# Чтение env
def _env(key: str, fallback: str) -> str:
    value = os.environ.get(key)
    return value if value else fallback


@dataclass(frozen=True)
class Config:
    """НАСТРОЙКИ MAVLINK-МОСТА"""

    mavsdk_server_url: str
    mavsdk_server_port: int
    system_address: str
    ingestion_ws_url: str
    rabbitmq_url: str
    commands_queue: str
    gnss_min_fix: int
    gnss_min_satellites: int

    # Сборка из окружения
    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            mavsdk_server_url=_env("MAVSDK_SERVER_URL", "mavsdk_server"),
            mavsdk_server_port=int(_env("MAVSDK_SERVER_PORT", "50051")),
            system_address=_env("MAVLINK_SYSTEM_ADDRESS", "udpin://0.0.0.0:14540"),
            ingestion_ws_url=_env("INGESTION_WS_URL", "ws://ingestion:8080/ws"),
            rabbitmq_url=_env("RABBITMQ_URL", "amqp://bespilotki:bespilotki@rabbitmq:5672/"),
            commands_queue=_env("COMMANDS_QUEUE", "commands.mavlink"),
            gnss_min_fix=int(_env("GNSS_MIN_FIX", "3")),
            gnss_min_satellites=int(_env("GNSS_MIN_SATELLITES", "6")),
        )


# Пример использования
cfg = Config.from_env()
print(cfg.ingestion_ws_url)
```

- [ ] **Step 6: Run test to verify it passes**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_config.py -v`
Expected: PASS (2 passed)

- [ ] **Step 7: Commit**

```bash
git add services/mavlink-bridge/pyproject.toml services/mavlink-bridge/Dockerfile services/mavlink-bridge/config.py services/mavlink-bridge/tests/test_config.py
git commit -m "feat(mavlink-bridge): скаффолд сервиса и конфиг из env"
```

---

### Task 2: `mapper` — GNSS-denied решение (ядро)

**Files:**
- Create: `services/mavlink-bridge/mapper.py`
- Test: `services/mavlink-bridge/tests/test_mapper.py`

**Interfaces:**
- Produces: `gnss_state(fix_type:int, num_satellites:int, lat:float, lon:float, *, min_fix:int, min_satellites:int) -> tuple[bool, dict | None]` — возвращает `(True, {"lat":lat,"lon":lon})` при достаточном качестве фикса, иначе `(False, None)`.

- [ ] **Step 1: Write the failing test**

Create `services/mavlink-bridge/tests/test_mapper.py`:

```python
from mapper import gnss_state


# 3D-фикс достаточен
def test_gnss_available_on_3d_fix() -> None:
    available, gnss = gnss_state(3, 8, 61.0, 69.0, min_fix=3, min_satellites=6)
    assert available is True
    assert gnss == {"lat": 61.0, "lon": 69.0}


# Нет фикса — недоступно
def test_gnss_unavailable_no_fix() -> None:
    available, gnss = gnss_state(1, 12, 61.0, 69.0, min_fix=3, min_satellites=6)
    assert available is False
    assert gnss is None


# Фикс есть, но мало спутников
def test_gnss_unavailable_few_satellites() -> None:
    available, gnss = gnss_state(3, 4, 61.0, 69.0, min_fix=3, min_satellites=6)
    assert available is False
    assert gnss is None


# Граница по спутникам
def test_gnss_boundary_satellites() -> None:
    available, _ = gnss_state(3, 6, 61.0, 69.0, min_fix=3, min_satellites=6)
    assert available is True
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_mapper.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'mapper'`

- [ ] **Step 3: Implement gnss_state in mapper.py**

Create `services/mavlink-bridge/mapper.py`:

```python
# Решение по GNSS
def gnss_state(
    fix_type: int,
    num_satellites: int,
    lat: float,
    lon: float,
    *,
    min_fix: int,
    min_satellites: int,
) -> tuple[bool, dict | None]:
    available = fix_type >= min_fix and num_satellites >= min_satellites
    if available:
        return True, {"lat": lat, "lon": lon}
    return False, None
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_mapper.py -v`
Expected: PASS (4 passed)

- [ ] **Step 5: Commit**

```bash
git add services/mavlink-bridge/mapper.py services/mavlink-bridge/tests/test_mapper.py
git commit -m "feat(mavlink-bridge): mapper.gnss_state — GNSS-denied решение"
```

---

### Task 3: `mapper` — сборка внутренней телеметрии

**Files:**
- Modify: `services/mavlink-bridge/mapper.py`
- Test: `services/mavlink-bridge/tests/test_mapper.py`

**Interfaces:**
- Consumes: `gnss_state(...)` из Task 2.
- Produces: `build_telemetry(*, aircraft_id:str, ts:float, baro_alt:float, radar_alt:float, heading_imu:float, speed_imu:float, gnss_available:bool, gnss:dict|None, truth:dict|None=None) -> dict` — собирает словарь внутреннего контракта.

- [ ] **Step 1: Write the failing test**

Append to `services/mavlink-bridge/tests/test_mapper.py`:

```python
from mapper import build_telemetry


# Полный кадр с GNSS
def test_build_telemetry_with_gnss() -> None:
    msg = build_telemetry(
        aircraft_id="uav-1", ts=12.5, baro_alt=120.0, radar_alt=98.0,
        heading_imu=90.0, speed_imu=14.0, gnss_available=True,
        gnss={"lat": 61.0, "lon": 69.0}, truth={"lat": 61.0, "lon": 69.0},
    )
    assert msg["aircraft_id"] == "uav-1"
    assert msg["gnss_available"] is True
    assert msg["gnss"] == {"lat": 61.0, "lon": 69.0}
    assert msg["radar_alt"] == 98.0
    assert set(msg) == {
        "aircraft_id", "ts", "baro_alt", "radar_alt", "heading_imu",
        "speed_imu", "gnss_available", "gnss", "truth",
    }


# Кадр без GNSS и без truth
def test_build_telemetry_gnss_denied() -> None:
    msg = build_telemetry(
        aircraft_id="uav-2", ts=1.0, baro_alt=0.0, radar_alt=0.0,
        heading_imu=0.0, speed_imu=0.0, gnss_available=False, gnss=None,
    )
    assert msg["gnss"] is None
    assert msg["truth"] is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_mapper.py -v`
Expected: FAIL with `ImportError: cannot import name 'build_telemetry'`

- [ ] **Step 3: Implement build_telemetry in mapper.py**

Append to `services/mavlink-bridge/mapper.py` (перед примером использования, если добавишь его; класса в модуле нет — пример не требуется):

```python
# Сборка телеметрии
def build_telemetry(
    *,
    aircraft_id: str,
    ts: float,
    baro_alt: float,
    radar_alt: float,
    heading_imu: float,
    speed_imu: float,
    gnss_available: bool,
    gnss: dict | None,
    truth: dict | None = None,
) -> dict:
    return {
        "aircraft_id": aircraft_id,
        "ts": ts,
        "baro_alt": baro_alt,
        "radar_alt": radar_alt,
        "heading_imu": heading_imu,
        "speed_imu": speed_imu,
        "gnss_available": gnss_available,
        "gnss": gnss,
        "truth": truth,
    }
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_mapper.py -v`
Expected: PASS (6 passed)

- [ ] **Step 5: Commit**

```bash
git add services/mavlink-bridge/mapper.py services/mavlink-bridge/tests/test_mapper.py
git commit -m "feat(mavlink-bridge): mapper.build_telemetry — внутренний контракт"
```

---

### Task 4: `commands` — декод и диспетчеризация команд

**Files:**
- Create: `services/mavlink-bridge/commands.py`
- Test: `services/mavlink-bridge/tests/test_commands.py`

**Interfaces:**
- Consumes: объект-клиент с async-методами `arm()/disarm()/takeoff()/land()/return_to_launch()/goto(lat,lon,alt,yaw)` (реализуется в Task 5 как `MavsdkClient`).
- Produces:
  - `Command` (frozen dataclass): `aircraft_id:str, name:str, params:dict`.
  - `decode_command(body:bytes) -> Command | None`.
  - `async dispatch(client, cmd:Command) -> bool`.

Примечание: у MAVSDK-Python нет общего `set_flight_mode`; смена режима идёт конкретными вызовами Action (`takeoff/land/return_to_launch`). Поэтому скелет диспетчеризует именно их — это и есть «mode» из спеки, реализованный идиоматично.

- [ ] **Step 1: Write the failing test**

Create `services/mavlink-bridge/tests/test_commands.py`:

```python
import asyncio
import json

from commands import Command, decode_command, dispatch


class FakeClient:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    async def arm(self) -> None:
        self.calls.append(("arm",))

    async def goto(self, lat: float, lon: float, alt: float, yaw: float) -> None:
        self.calls.append(("goto", lat, lon, alt, yaw))


# Валидное тело
def test_decode_valid() -> None:
    body = json.dumps({"aircraft_id": "1", "command": "arm", "params": {}}).encode()
    cmd = decode_command(body)
    assert cmd == Command("1", "arm", {})


# Битый JSON
def test_decode_bad_json() -> None:
    assert decode_command(b"not-json") is None


# Нет обязательных полей
def test_decode_missing_fields() -> None:
    assert decode_command(b'{"command": "arm"}') is None


# arm роутится в клиент
def test_dispatch_arm() -> None:
    client = FakeClient()
    ok = asyncio.run(dispatch(client, Command("1", "arm", {})))
    assert ok is True
    assert client.calls == [("arm",)]


# goto прокидывает параметры
def test_dispatch_goto() -> None:
    client = FakeClient()
    params = {"lat": 61.0, "lon": 69.0, "alt": 100.0, "yaw": 0.0}
    ok = asyncio.run(dispatch(client, Command("1", "goto", params)))
    assert ok is True
    assert client.calls == [("goto", 61.0, 69.0, 100.0, 0.0)]


# Неизвестная команда
def test_dispatch_unknown() -> None:
    client = FakeClient()
    ok = asyncio.run(dispatch(client, Command("1", "explode", {})))
    assert ok is False
    assert client.calls == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_commands.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'commands'`

- [ ] **Step 3: Implement commands.py**

Create `services/mavlink-bridge/commands.py`:

```python
import json
from dataclasses import dataclass


@dataclass(frozen=True)
class Command:
    """КОМАНДА ОПЕРАТОРА БОРТУ"""

    aircraft_id: str
    name: str
    params: dict


# Команда → вызов
async def _arm(client, _params: dict) -> None:
    await client.arm()


async def _disarm(client, _params: dict) -> None:
    await client.disarm()


async def _takeoff(client, _params: dict) -> None:
    await client.takeoff()


async def _land(client, _params: dict) -> None:
    await client.land()


async def _return(client, _params: dict) -> None:
    await client.return_to_launch()


async def _goto(client, params: dict) -> None:
    await client.goto(params["lat"], params["lon"], params["alt"], params["yaw"])


_HANDLERS = {
    "arm": _arm,
    "disarm": _disarm,
    "takeoff": _takeoff,
    "land": _land,
    "return": _return,
    "goto": _goto,
}


# Декод тела
def decode_command(body: bytes) -> Command | None:
    try:
        raw = json.loads(body)
    except (ValueError, TypeError):
        return None
    if not isinstance(raw, dict) or "aircraft_id" not in raw or "command" not in raw:
        return None
    return Command(str(raw["aircraft_id"]), str(raw["command"]), raw.get("params") or {})


# Исполнение
async def dispatch(client, cmd: Command) -> bool:
    handler = _HANDLERS.get(cmd.name)
    if handler is None:
        return False
    await handler(client, cmd.params)
    return True


# Пример использования
example = Command("uav-1", "arm", {})
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_commands.py -v`
Expected: PASS (6 passed)

- [ ] **Step 5: Commit**

```bash
git add services/mavlink-bridge/commands.py services/mavlink-bridge/tests/test_commands.py
git commit -m "feat(mavlink-bridge): декод и диспетчеризация команд"
```

---

### Task 5: `mavsdk_client` — обёртка над MAVSDK System

**Files:**
- Create: `services/mavlink-bridge/mavsdk_client.py`
- Test: `services/mavlink-bridge/tests/test_smoke.py`

**Interfaces:**
- Consumes: `Config` (Task 1), `mapper.gnss_state`/`mapper.build_telemetry` (Tasks 2–3).
- Produces: `MavsdkClient` с async-методами `arm/disarm/takeoff/land/return_to_launch/goto(lat,lon,alt,yaw)` и `async telemetry(cfg) -> AsyncIterator[dict]`, плюс `async classmethod connect(cfg) -> MavsdkClient`.

Примечание: точную сигнатуру подключения к внешнему `mavsdk_server` сверь с доками MAVSDK-Python 3.15.3 (через MCP **context7**: `resolve-library-id "mavsdk python"` → `query-docs`), прежде чем реализовывать `connect`. Код ниже — идиоматичный каркас под эту версию.

- [ ] **Step 1: Write the failing smoke test**

Create `services/mavlink-bridge/tests/test_smoke.py`:

```python
import inspect

from mavsdk_client import MavsdkClient


# Контракт методов клиента
def test_client_exposes_command_methods() -> None:
    for name in ("arm", "disarm", "takeoff", "land", "return_to_launch", "goto", "telemetry"):
        assert hasattr(MavsdkClient, name)
        assert inspect.iscoroutinefunction(getattr(MavsdkClient, name)) or inspect.isasyncgenfunction(
            getattr(MavsdkClient, name)
        )
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_smoke.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'mavsdk_client'`

- [ ] **Step 3: Implement mavsdk_client.py**

Create `services/mavlink-bridge/mavsdk_client.py`:

```python
import asyncio
from collections.abc import AsyncIterator

from mavsdk import System

import mapper
from config import Config


class MavsdkClient:
    """КЛИЕНТ MAVSDK ДЛЯ БОРТА"""

    def __init__(self, system: System, aircraft_id: str, cfg: Config) -> None:
        self._system = system
        self._aircraft_id = aircraft_id
        self._cfg = cfg
        self._latest = {
            "baro_alt": 0.0, "radar_alt": 0.0, "heading_imu": 0.0,
            "speed_imu": 0.0, "fix_type": 0, "num_satellites": 0,
        }

    # Подключение к серверу
    @classmethod
    async def connect(cls, cfg: Config, aircraft_id: str = "1") -> "MavsdkClient":
        system = System(mavsdk_server_address=cfg.mavsdk_server_url, port=cfg.mavsdk_server_port)
        await system.connect(system_address=cfg.system_address)
        async for state in system.core.connection_state():
            if state.is_connected:
                break
        return cls(system, aircraft_id, cfg)

    # Завести моторы
    async def arm(self) -> None:
        await self._system.action.arm()

    # Снять моторы
    async def disarm(self) -> None:
        await self._system.action.disarm()

    # Взлёт
    async def takeoff(self) -> None:
        await self._system.action.takeoff()

    # Посадка
    async def land(self) -> None:
        await self._system.action.land()

    # Возврат домой
    async def return_to_launch(self) -> None:
        await self._system.action.return_to_launch()

    # Лететь в точку
    async def goto(self, lat: float, lon: float, alt: float, yaw: float) -> None:
        await self._system.action.goto_location(lat, lon, alt, yaw)

    # Фоновое обновление
    async def _track_extras(self) -> None:
        async def _heading() -> None:
            async for h in self._system.telemetry.heading():
                self._latest["heading_imu"] = h.heading_deg

        async def _velocity() -> None:
            async for v in self._system.telemetry.velocity_ned():
                self._latest["speed_imu"] = (v.north_m_s ** 2 + v.east_m_s ** 2) ** 0.5

        async def _gps() -> None:
            async for g in self._system.telemetry.gps_info():
                self._latest["fix_type"] = int(g.fix_type.value)
                self._latest["num_satellites"] = g.num_satellites

        await asyncio.gather(_heading(), _velocity(), _gps())

    # Поток телеметрии
    async def telemetry(self, cfg: Config) -> AsyncIterator[dict]:
        tracker = asyncio.create_task(self._track_extras())
        try:
            async for pos in self._system.telemetry.position():
                self._latest["baro_alt"] = pos.absolute_altitude_m
                self._latest["radar_alt"] = pos.relative_altitude_m
                available, gnss = mapper.gnss_state(
                    self._latest["fix_type"], self._latest["num_satellites"],
                    pos.latitude_deg, pos.longitude_deg,
                    min_fix=cfg.gnss_min_fix, min_satellites=cfg.gnss_min_satellites,
                )
                yield mapper.build_telemetry(
                    aircraft_id=self._aircraft_id,
                    ts=pos.timestamp_us / 1_000_000 if hasattr(pos, "timestamp_us") else 0.0,
                    baro_alt=self._latest["baro_alt"], radar_alt=self._latest["radar_alt"],
                    heading_imu=self._latest["heading_imu"], speed_imu=self._latest["speed_imu"],
                    gnss_available=available, gnss=gnss,
                )
        finally:
            tracker.cancel()


# Пример использования
# client = await MavsdkClient.connect(Config.from_env(), aircraft_id="1")
# async for frame in client.telemetry(Config.from_env()):
#     ...
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_smoke.py -v`
Expected: PASS (1 passed)

- [ ] **Step 5: Commit**

```bash
git add services/mavlink-bridge/mavsdk_client.py services/mavlink-bridge/tests/test_smoke.py
git commit -m "feat(mavlink-bridge): обёртка MavsdkClient над System"
```

---

### Task 6: `egress` — WS-клиент к `ingestion`

**Files:**
- Create: `services/mavlink-bridge/egress.py`
- Test: `services/mavlink-bridge/tests/test_egress.py`

**Interfaces:**
- Produces:
  - `encode(payload:dict) -> str` (чистая, тестируется).
  - `Egress` с `async connect()`, `async send(payload:dict)`, `async close()`.

- [ ] **Step 1: Write the failing test**

Create `services/mavlink-bridge/tests/test_egress.py`:

```python
import asyncio
import json

from egress import Egress, encode


# Сериализация
def test_encode_roundtrip() -> None:
    payload = {"aircraft_id": "1", "gnss": None}
    assert json.loads(encode(payload)) == payload


class FakeConn:
    def __init__(self) -> None:
        self.sent: list[str] = []

    async def send(self, data: str) -> None:
        self.sent.append(data)


# Отправка через соединение
def test_send_forwards_to_conn() -> None:
    eg = Egress("ws://ingestion:8080/ws")
    eg._conn = FakeConn()
    asyncio.run(eg.send({"aircraft_id": "1"}))
    assert json.loads(eg._conn.sent[0]) == {"aircraft_id": "1"}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_egress.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'egress'`

- [ ] **Step 3: Implement egress.py**

Create `services/mavlink-bridge/egress.py`:

```python
import json

import websockets


# Сериализация кадра
def encode(payload: dict) -> str:
    return json.dumps(payload)


class Egress:
    """ОТПРАВКА ТЕЛЕМЕТРИИ В INGESTION"""

    def __init__(self, url: str) -> None:
        self._url = url
        self._conn = None

    # Подключение
    async def connect(self) -> None:
        self._conn = await websockets.connect(self._url)

    # Отправка кадра
    async def send(self, payload: dict) -> None:
        if self._conn is None:
            await self.connect()
        await self._conn.send(encode(payload))

    # Закрытие
    async def close(self) -> None:
        if self._conn is not None:
            await self._conn.close()
            self._conn = None


# Пример использования
# eg = Egress("ws://ingestion:8080/ws")
# await eg.connect()
# await eg.send({"aircraft_id": "1"})
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_egress.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Commit**

```bash
git add services/mavlink-bridge/egress.py services/mavlink-bridge/tests/test_egress.py
git commit -m "feat(mavlink-bridge): WS-клиент egress к ingestion"
```

---

### Task 7: `main` — оркестрация (телеметрия + команды)

**Files:**
- Create: `services/mavlink-bridge/main.py`
- Test: `services/mavlink-bridge/tests/test_smoke.py` (дополнение)

**Interfaces:**
- Consumes: `Config`, `MavsdkClient`, `Egress`, `commands.decode_command`, `commands.dispatch`, `aio_pika`.
- Produces: `async def run_telemetry(client, egress, cfg)`, `async def run_commands(client, cfg)`, `async def main()`.

- [ ] **Step 1: Add failing smoke test**

Append to `services/mavlink-bridge/tests/test_smoke.py`:

```python
import inspect as _inspect

import main as bridge_main


# Точки входа оркестрации
def test_main_entrypoints_exist() -> None:
    for name in ("run_telemetry", "run_commands", "main"):
        assert _inspect.iscoroutinefunction(getattr(bridge_main, name))
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_smoke.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'main'`

- [ ] **Step 3: Implement main.py**

Create `services/mavlink-bridge/main.py`:

```python
import asyncio

import aio_pika

import commands
from config import Config
from egress import Egress
from mavsdk_client import MavsdkClient


# Петля телеметрии
async def run_telemetry(client: MavsdkClient, egress: Egress, cfg: Config) -> None:
    async for frame in client.telemetry(cfg):
        await egress.send(frame)


# Петля команд
async def run_commands(client: MavsdkClient, cfg: Config) -> None:
    connection = await aio_pika.connect_robust(cfg.rabbitmq_url)
    channel = await connection.channel()
    queue = await channel.declare_queue(cfg.commands_queue, durable=True)
    async with queue.iterator() as it:
        async for message in it:
            async with message.process():
                cmd = commands.decode_command(message.body)
                if cmd is not None:
                    await commands.dispatch(client, cmd)


# Запуск моста
async def main() -> None:
    cfg = Config.from_env()
    client = await MavsdkClient.connect(cfg)
    egress = Egress(cfg.ingestion_ws_url)
    await egress.connect()
    print("[mavlink-bridge] подключён, мост запущен", flush=True)
    await asyncio.gather(run_telemetry(client, egress, cfg), run_commands(client, cfg))


if __name__ == "__main__":
    asyncio.run(main())
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_smoke.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Run full suite**

Run: `cd services/mavlink-bridge && uv run pytest -v`
Expected: PASS (все тесты зелёные)

- [ ] **Step 6: Commit**

```bash
git add services/mavlink-bridge/main.py services/mavlink-bridge/tests/test_smoke.py
git commit -m "feat(mavlink-bridge): оркестрация телеметрии и команд"
```

---

### Task 8: Интеграция в инфраструктуру + документация

**Files:**
- Modify: `docker-compose.yml`
- Create: `services/mavlink-bridge/CLAUDE.md`
- Modify: `docs/decisions.md`

**Interfaces:**
- Consumes: готовый сервис из Tasks 1–7.

- [ ] **Step 1: Найти секции сервисов в compose**

Run: `grep -n "ingestion:\|mavsdk\|services:\|networks:\|bespilotki_net" docker-compose.yml`
Expected: видны блок `ingestion:` и сеть `bespilotki_net` — копируй их форму.

- [ ] **Step 2: Добавить сервисы в docker-compose.yml**

Добавь в раздел `services:` (выровняй отступы под существующие сервисы; имя сети сверь с выводом Step 1):

```yaml
  mavsdk_server:
    image: mavsdk/mavsdk-server:latest
    command: ["-p", "50051", "udpin://0.0.0.0:14540"]
    ports:
      - "14540:14540/udp"
    networks:
      - bespilotki_net

  mavlink-bridge:
    build: ./services/mavlink-bridge
    environment:
      MAVSDK_SERVER_URL: mavsdk_server
      MAVSDK_SERVER_PORT: "50051"
      INGESTION_WS_URL: ws://ingestion:8080/ws
      RABBITMQ_URL: amqp://bespilotki:bespilotki@rabbitmq:5672/
      COMMANDS_QUEUE: commands.mavlink
      GNSS_MIN_FIX: "3"
      GNSS_MIN_SATELLITES: "6"
    depends_on:
      - mavsdk_server
      - ingestion
      - rabbitmq
    networks:
      - bespilotki_net
```

- [ ] **Step 3: Проверить валидность compose**

Run: `docker compose config >/dev/null && echo OK`
Expected: `OK` (синтаксис валиден; имя сети совпадает)

- [ ] **Step 4: Создать модульный CLAUDE.md**

Create `services/mavlink-bridge/CLAUDE.md`:

```markdown
# CLAUDE.md — сервис mavlink-bridge (Python)

**Назначение.** Мост MAVLink ↔ внутренний контракт. Через MAVSDK-Python говорит с
`mavsdk_server` (gRPC), переводит телеметрию борта во внутренний JSON и шлёт в
`ingestion /ws`; команды берёт из RabbitMQ `commands.mavlink` и исполняет
высокоуровневыми вызовами MAVSDK (Action/…).

**Расположение.** `services/mavlink-bridge/` (Python 3.11, `uv`).

**Поток.** борт ↔ mavsdk_server ↔ bridge → ingestion /ws → telemetry.raw; и
commands.mavlink → bridge → mavsdk_server → борт.

**Ядро.** `mapper.py` — чистые функции перевода, главный объект тестов; GNSS-denied
решение (`gnss_state`) по `fix_type`/`num_satellites` — здесь.

**Окружение.** `MAVSDK_SERVER_URL/PORT`, `MAVLINK_SYSTEM_ADDRESS`, `INGESTION_WS_URL`,
`RABBITMQ_URL`, `COMMANDS_QUEUE`, `GNSS_MIN_FIX`, `GNSS_MIN_SATELLITES`.

**Куда растёт.** mission/offboard/params — швы на готовых плагинах MAVSDK; пул
`mavsdk_server` на рой (до 50 бортов демо) — отложено.

**Стиль.** Комментарии — по корневому `CLAUDE.md`.
```

- [ ] **Step 5: Занести решение в decisions.md**

Добавь новой записью сверху в `docs/decisions.md` (над `## 10.`):

```markdown
## 11. MAVLink-интеграция — отдельный мост на MAVSDK-Python

MAVLink добавляем не в ядро, а **входным/выходным адаптером** `services/mavlink-bridge`
(decision #5 — ingestion остаётся тупым пайпом). Язык — **Python** (MAVSDK-Python 3.15.3,
зрелый биндинг; MAVSDK-Go «work in progress» отвергнут). Тяжёлый MAVLink-IO держит
`mavsdk_server` (C++), bridge — gRPC-клиент. Телеметрия идёт через `ingestion /ws`
(единый продюсер `telemetry.raw`); команды — из очереди `commands.mavlink`. GNSS-denied
логика сохраняется: `gnss_available` решаем сами по `fix_type`/`num_satellites`
(`Telemetry.gps_info()`). Масштаб демо — до 50 бортов (один `mavsdk_server` на борт,
scale в compose); пул-оркестрация и боевые mission/offboard/params — отложены швами.
```

- [ ] **Step 6: Commit**

```bash
git add docker-compose.yml services/mavlink-bridge/CLAUDE.md docs/decisions.md
git commit -m "feat(mavlink-bridge): интеграция в compose + ADR #11 + модульный CLAUDE.md"
```

---

## Self-Review

**1. Spec coverage:**
- Сервис `services/mavlink-bridge` Python/MAVSDK-Python → Tasks 1–7. ✓
- Телеметрия через `ingestion /ws` → `egress` (Task 6) + `run_telemetry` (Task 7). ✓
- Команды из `commands.mavlink` → `commands` (Task 4) + `run_commands` (Task 7). ✓
- GNSS-denied (`fix_type`/`num_satellites`) → `mapper.gnss_state` (Task 2). ✓
- Контракт телеметрии (`baro_alt`/`radar_alt`/`truth`) → `mapper.build_telemetry` (Task 3). ✓
- Команды arm/goto + швы режимов → dispatch-таблица (Task 4). ✓
- `mavsdk_server` в compose, scale до 50 — один инстанс + заметка → Task 8. ✓
- Пороги GNSS в env → `Config` (Task 1). ✓
- Швы mission/offboard/params, пул серверов — отмечены отложенными (Task 8 ADR, CLAUDE.md). ✓

**2. Placeholder scan:** код приведён полностью в каждом шаге; «швы/TODO» — это сознательный отложенный scope в доках, а не дыры в задачах. Чисто.

**3. Type consistency:** `Config` поля и `from_env` совпадают между Task 1 и Tasks 5/7; `MavsdkClient` методы (`arm/disarm/takeoff/land/return_to_launch/goto/telemetry`) совпадают между Task 5, командной таблицей Task 4 и оркестрацией Task 7; `Command(aircraft_id,name,params)` и `decode_command/dispatch` едины в Tasks 4 и 7; `egress.send(dict)`/`encode` едины в Tasks 6 и 7. ✓

**Открытый момент для исполнителя:** сигнатуру `MavsdkClient.connect` к внешнему `mavsdk_server` и точные имена полей телеметрии (`position().timestamp_us`, `gps_info().fix_type`) свери с доками MAVSDK-Python 3.15.3 через context7 перед Task 5 — версия могла сместить детали API.
