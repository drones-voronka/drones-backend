# MAVLink-мост: отложенные швы (фаза 1) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Закрыть отложенные швы скелета mavlink-bridge — команды `mission_*`/`offboard_*`/`param_*` на готовых плагинах MAVSDK и устойчивый `egress` (reconnect + bounded buffer).

**Architecture:** Дописываем в существующие границы скелета: новые обёртки в `MavsdkClient` поверх плагинов `mission`/`offboard`/`param`, новые записи в таблице `commands._HANDLERS`, единственная нетривиальная трансляция (waypoints → `MissionItem`) — чистой функцией в `mapper`. `egress` переписывается на deque-буфер с drop-oldest и фоновым reconnect с экспоненциальным бэкоффом. `ingestion`/`worker` не меняются.

**Tech Stack:** Python 3.11, uv, MAVSDK-Python 3.15.3 (`mavsdk.mission`/`mavsdk.offboard`/`mavsdk.param`), websockets 14.1, aio-pika 9.5.4, pytest 8.3.4.

## Global Constraints

- **Python 3.11**, через `uv`; запуск тестов — `cd services/mavlink-bridge && uv run pytest`.
- **Стиль комментариев (строго, по корневому `CLAUDE.md`):** над каждой функцией/методом — комментарий 1–3 слова по-русски; внутри каждого класса — один UPPERCASE-докстринг 3–5 слов по-русски; в конце каждого класса — пример использования. Других комментариев нет.
- **Сигнатуры MAVSDK-Python 3.15.3 (сверено через context7):**
  - `from mavsdk.mission import MissionItem, MissionPlan`; `MissionItem(latitude_deg, longitude_deg, relative_altitude_m, speed_m_s, is_fly_through, gimbal_pitch_deg, gimbal_yaw_deg, camera_action, loiter_time_s, camera_photo_interval_s, acceptance_radius_m, yaw_deg, camera_photo_distance_m, vehicle_action)` — 14 позиционных; enum `MissionItem.CameraAction.NONE`, `MissionItem.VehicleAction.NONE`; `MissionPlan(mission_items: list)`.
  - `system.mission.upload_mission(plan)`, `.start_mission()`, `.pause_mission()`, `.clear_mission()`.
  - `from mavsdk.offboard import PositionNedYaw, VelocityNedYaw`; `PositionNedYaw(north_m, east_m, down_m, yaw_deg)`, `VelocityNedYaw(north_m_s, east_m_s, down_m_s, yaw_deg)`; `system.offboard.set_position_ned(...)`, `.set_velocity_ned(...)`, `.start()`, `.stop()`.
  - `system.param.set_param_int(name, int)`, `.set_param_float(name, float)`, `.get_param_int(name)`, `.get_param_float(name)`, `.get_all_params()`.
- **Контракт команды:** тело очереди `commands.mavlink` — `{aircraft_id, command, params}`; `commands.dispatch` уже ловит исключения обёрток и логирует отказ.
- **Контракт телеметрии** (не меняется): `aircraft_id, ts, baro_alt, radar_alt, heading_imu, speed_imu, gnss_available, gnss, truth`.
- **Ветка:** `feat/mavlink-bridge-seams` (уже создана от `main`).

---

## File Structure

```
services/mavlink-bridge/
  config.py          # Modify: +EGRESS_BUFFER_SIZE/BACKOFF_BASE/BACKOFF_MAX
  mapper.py          # Modify: +build_mission_items (чистое ядро)
  commands.py        # Modify: +handlers mission/offboard/param в _HANDLERS
  mavsdk_client.py   # Modify: +обёртки mission/offboard/param
  egress.py          # Modify: переписать на deque-буфер + reconnect/backoff
  main.py            # Modify: прокинуть egress-настройки из cfg
  tests/
    test_config.py   # Modify: +новые env
    test_mapper.py   # Modify: +build_mission_items
    test_commands.py # Modify: +новые команды
    test_egress.py   # Modify: переписать под буфер/backoff
    test_smoke.py    # Modify: +новые методы клиента
```

Порядок задач: ядро → команды → клиент → egress → конфиг/проводка. Каждая задача — самостоятельный зелёный коммит.

---

### Task 1: `mapper.build_mission_items` — трансляция waypoints (чистое ядро)

**Files:**
- Modify: `services/mavlink-bridge/mapper.py`
- Test: `services/mavlink-bridge/tests/test_mapper.py`

**Interfaces:**
- Produces: `build_mission_items(waypoints: list[dict], *, default_speed: float = float("nan")) -> list[MissionItem]` — каждый dict `{lat, lon, alt, speed?}` → `MissionItem`; незначимые поля `float("nan")`, действия `NONE`.

- [ ] **Step 1: Написать падающий тест**

Append to `services/mavlink-bridge/tests/test_mapper.py`:

```python
import math

from mavsdk.mission import MissionItem

from mapper import build_mission_items


# Точки в MissionItem
def test_build_mission_items_fields() -> None:
    items = build_mission_items(
        [{"lat": 61.0, "lon": 69.0, "alt": 100.0, "speed": 12.0}]
    )
    assert len(items) == 1
    it = items[0]
    assert it.latitude_deg == 61.0
    assert it.longitude_deg == 69.0
    assert it.relative_altitude_m == 100.0
    assert it.speed_m_s == 12.0
    assert it.is_fly_through is True
    assert it.camera_action == MissionItem.CameraAction.NONE
    assert it.vehicle_action == MissionItem.VehicleAction.NONE
    assert math.isnan(it.yaw_deg)


# Скорость по умолчанию
def test_build_mission_items_default_speed() -> None:
    items = build_mission_items(
        [{"lat": 1.0, "lon": 2.0, "alt": 50.0}], default_speed=8.0
    )
    assert items[0].speed_m_s == 8.0


# Пустой список
def test_build_mission_items_empty() -> None:
    assert build_mission_items([]) == []
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_mapper.py::test_build_mission_items_fields -v`
Expected: FAIL with `ImportError: cannot import name 'build_mission_items'`

- [ ] **Step 3: Реализовать `build_mission_items`**

В начало `services/mavlink-bridge/mapper.py` добавить импорт, в конец файла — функцию:

```python
from mavsdk.mission import MissionItem
```

```python
# Сборка миссии
def build_mission_items(
    waypoints: list[dict], *, default_speed: float = float("nan")
) -> list[MissionItem]:
    nan = float("nan")
    return [
        MissionItem(
            wp["lat"],
            wp["lon"],
            wp["alt"],
            wp.get("speed", default_speed),
            True,
            nan,
            nan,
            MissionItem.CameraAction.NONE,
            nan,
            nan,
            nan,
            nan,
            nan,
            MissionItem.VehicleAction.NONE,
        )
        for wp in waypoints
    ]
```

- [ ] **Step 4: Запустить тест — убедиться, что проходит**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_mapper.py -v`
Expected: PASS (все тесты mapper зелёные)

- [ ] **Step 5: Commit**

```bash
git add services/mavlink-bridge/mapper.py services/mavlink-bridge/tests/test_mapper.py
git commit -m "feat(mavlink-bridge): mapper.build_mission_items — waypoints → MissionItem"
```

---

### Task 2: `MavsdkClient` — обёртки mission/offboard/param

**Files:**
- Modify: `services/mavlink-bridge/mavsdk_client.py`
- Test: `services/mavlink-bridge/tests/test_smoke.py`

**Interfaces:**
- Consumes: `mapper.build_mission_items` (Task 1); MAVSDK плагины `mission`/`offboard`/`param` (см. Global Constraints).
- Produces: на `MavsdkClient` async-методы:
  - `mission_upload(waypoints: list[dict]) -> None`, `mission_start() -> None`, `mission_pause() -> None`, `mission_clear() -> None`;
  - `offboard_start() -> None`, `offboard_stop() -> None`, `offboard_position(north: float, east: float, down: float, yaw: float) -> None`, `offboard_velocity(north: float, east: float, down: float, yaw: float) -> None`;
  - `param_set(name: str, value) -> None`, `param_get(name: str, kind: str = "float")`, `param_get_all()`.

- [ ] **Step 1: Дополнить smoke-тест (падающий)**

Append to `services/mavlink-bridge/tests/test_smoke.py`:

```python
# Контракт швов клиента
def test_client_exposes_seam_methods() -> None:
    import inspect as _i

    from mavsdk_client import MavsdkClient

    names = (
        "mission_upload", "mission_start", "mission_pause", "mission_clear",
        "offboard_start", "offboard_stop", "offboard_position", "offboard_velocity",
        "param_set", "param_get", "param_get_all",
    )
    for name in names:
        assert hasattr(MavsdkClient, name)
        assert _i.iscoroutinefunction(getattr(MavsdkClient, name))
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_smoke.py::test_client_exposes_seam_methods -v`
Expected: FAIL with `AssertionError` (методов ещё нет)

- [ ] **Step 3: Реализовать обёртки**

В `services/mavlink-bridge/mavsdk_client.py` добавить импорты вверху (рядом с `from mavsdk import System`):

```python
from mavsdk.offboard import PositionNedYaw, VelocityNedYaw
from mavsdk.mission import MissionPlan
```

Внутри класса `MavsdkClient`, после метода `goto` (перед `_track_extras`), добавить:

```python
    # Загрузка миссии
    async def mission_upload(self, waypoints: list[dict]) -> None:
        items = mapper.build_mission_items(waypoints)
        await self._system.mission.upload_mission(MissionPlan(items))

    # Старт миссии
    async def mission_start(self) -> None:
        await self._system.mission.start_mission()

    # Пауза миссии
    async def mission_pause(self) -> None:
        await self._system.mission.pause_mission()

    # Очистка миссии
    async def mission_clear(self) -> None:
        await self._system.mission.clear_mission()

    # Старт offboard
    async def offboard_start(self) -> None:
        await self._system.offboard.set_position_ned(PositionNedYaw(0.0, 0.0, 0.0, 0.0))
        await self._system.offboard.start()

    # Стоп offboard
    async def offboard_stop(self) -> None:
        await self._system.offboard.stop()

    # Позиционный setpoint
    async def offboard_position(self, north: float, east: float, down: float, yaw: float) -> None:
        await self._system.offboard.set_position_ned(PositionNedYaw(north, east, down, yaw))

    # Скоростной setpoint
    async def offboard_velocity(self, north: float, east: float, down: float, yaw: float) -> None:
        await self._system.offboard.set_velocity_ned(VelocityNedYaw(north, east, down, yaw))

    # Запись параметра
    async def param_set(self, name: str, value) -> None:
        if isinstance(value, bool) or isinstance(value, int):
            await self._system.param.set_param_int(name, int(value))
        else:
            await self._system.param.set_param_float(name, float(value))

    # Чтение параметра
    async def param_get(self, name: str, kind: str = "float"):
        if kind == "int":
            return await self._system.param.get_param_int(name)
        return await self._system.param.get_param_float(name)

    # Все параметры
    async def param_get_all(self):
        return await self._system.param.get_all_params()
```

- [ ] **Step 4: Запустить тест — убедиться, что проходит**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_smoke.py -v`
Expected: PASS (smoke зелёный)

- [ ] **Step 5: Commit**

```bash
git add services/mavlink-bridge/mavsdk_client.py services/mavlink-bridge/tests/test_smoke.py
git commit -m "feat(mavlink-bridge): обёртки mission/offboard/param в MavsdkClient"
```

---

### Task 3: `commands` — диспетч новых швов

**Files:**
- Modify: `services/mavlink-bridge/commands.py`
- Test: `services/mavlink-bridge/tests/test_commands.py`

**Interfaces:**
- Consumes: методы `MavsdkClient` из Task 2 (мокаются `FakeClient` в тесте).
- Produces: записи в `_HANDLERS` для `mission_upload/mission_start/mission_pause/mission_clear/offboard_start/offboard_stop/offboard_position/offboard_velocity/param_set/param_get/param_get_all`.

- [ ] **Step 1: Написать падающие тесты**

Append to `services/mavlink-bridge/tests/test_commands.py`:

```python
class SeamClient:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    async def mission_upload(self, waypoints: list[dict]) -> None:
        self.calls.append(("mission_upload", waypoints))

    async def mission_start(self) -> None:
        self.calls.append(("mission_start",))

    async def offboard_start(self) -> None:
        self.calls.append(("offboard_start",))

    async def offboard_velocity(self, north, east, down, yaw) -> None:
        self.calls.append(("offboard_velocity", north, east, down, yaw))

    async def offboard_position(self, north, east, down, yaw) -> None:
        self.calls.append(("offboard_position", north, east, down, yaw))

    async def param_set(self, name, value) -> None:
        self.calls.append(("param_set", name, value))

    async def param_get_all(self):
        self.calls.append(("param_get_all",))


# Загрузка миссии роутится
def test_dispatch_mission_upload() -> None:
    client = SeamClient()
    wps = [{"lat": 61.0, "lon": 69.0, "alt": 100.0}]
    ok = asyncio.run(dispatch(client, Command("1", "mission_upload", {"waypoints": wps})))
    assert ok is True
    assert client.calls == [("mission_upload", wps)]


# Старт миссии без params
def test_dispatch_mission_start() -> None:
    client = SeamClient()
    ok = asyncio.run(dispatch(client, Command("1", "mission_start", {})))
    assert ok is True
    assert client.calls == [("mission_start",)]


# offboard_velocity прокидывает поля
def test_dispatch_offboard_velocity() -> None:
    client = SeamClient()
    params = {"north": 2.0, "east": 0.0, "down": 0.0, "yaw": 30.0}
    ok = asyncio.run(dispatch(client, Command("1", "offboard_velocity", params)))
    assert ok is True
    assert client.calls == [("offboard_velocity", 2.0, 0.0, 0.0, 30.0)]


# offboard_start без params
def test_dispatch_offboard_start() -> None:
    client = SeamClient()
    ok = asyncio.run(dispatch(client, Command("1", "offboard_start", {})))
    assert ok is True
    assert client.calls == [("offboard_start",)]


# param_set прокидывает имя и значение
def test_dispatch_param_set() -> None:
    client = SeamClient()
    ok = asyncio.run(dispatch(client, Command("1", "param_set", {"name": "MPC_XY_VEL_MAX", "value": 12.0})))
    assert ok is True
    assert client.calls == [("param_set", "MPC_XY_VEL_MAX", 12.0)]


# param_get_all без params
def test_dispatch_param_get_all() -> None:
    client = SeamClient()
    ok = asyncio.run(dispatch(client, Command("1", "param_get_all", {})))
    assert ok is True
    assert client.calls == [("param_get_all",)]


# Битый offboard_velocity (нет поля) → отказ, не падаем
def test_dispatch_offboard_velocity_missing_field() -> None:
    client = SeamClient()
    ok = asyncio.run(dispatch(client, Command("1", "offboard_velocity", {"north": 1.0})))
    assert ok is False
```

- [ ] **Step 2: Запустить тесты — убедиться, что падают**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_commands.py -v`
Expected: FAIL (новые команды возвращают `False` — нет хендлеров)

- [ ] **Step 3: Добавить хендлеры и записи в `_HANDLERS`**

В `services/mavlink-bridge/commands.py`, после `async def _goto(...)` (перед `_HANDLERS`), добавить:

```python
async def _mission_upload(client, params: dict) -> None:
    await client.mission_upload(params["waypoints"])


async def _mission_start(client, _params: dict) -> None:
    await client.mission_start()


async def _mission_pause(client, _params: dict) -> None:
    await client.mission_pause()


async def _mission_clear(client, _params: dict) -> None:
    await client.mission_clear()


async def _offboard_start(client, _params: dict) -> None:
    await client.offboard_start()


async def _offboard_stop(client, _params: dict) -> None:
    await client.offboard_stop()


async def _offboard_position(client, params: dict) -> None:
    await client.offboard_position(params["north"], params["east"], params["down"], params["yaw"])


async def _offboard_velocity(client, params: dict) -> None:
    await client.offboard_velocity(params["north"], params["east"], params["down"], params["yaw"])


async def _param_set(client, params: dict) -> None:
    await client.param_set(params["name"], params["value"])


async def _param_get(client, params: dict) -> None:
    await client.param_get(params["name"], params.get("type", "float"))


async def _param_get_all(client, _params: dict) -> None:
    await client.param_get_all()
```

И расширить словарь `_HANDLERS` (добавить ключи к существующим):

```python
_HANDLERS = {
    "arm": _arm,
    "disarm": _disarm,
    "takeoff": _takeoff,
    "land": _land,
    "return": _return,
    "goto": _goto,
    "mission_upload": _mission_upload,
    "mission_start": _mission_start,
    "mission_pause": _mission_pause,
    "mission_clear": _mission_clear,
    "offboard_start": _offboard_start,
    "offboard_stop": _offboard_stop,
    "offboard_position": _offboard_position,
    "offboard_velocity": _offboard_velocity,
    "param_set": _param_set,
    "param_get": _param_get,
    "param_get_all": _param_get_all,
}
```

(`KeyError` от отсутствующего поля params ловится существующим `try/except` в `dispatch` → возвращает `False`.)

- [ ] **Step 4: Запустить тесты — убедиться, что проходят**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_commands.py -v`
Expected: PASS (все тесты commands зелёные)

- [ ] **Step 5: Commit**

```bash
git add services/mavlink-bridge/commands.py services/mavlink-bridge/tests/test_commands.py
git commit -m "feat(mavlink-bridge): диспетч команд mission/offboard/param"
```

---

### Task 4: `egress` — bounded buffer + reconnect/backoff

**Files:**
- Modify: `services/mavlink-bridge/egress.py`
- Test: `services/mavlink-bridge/tests/test_egress.py`

**Interfaces:**
- Produces:
  - `backoff_delay(attempt: int, base: float, cap: float) -> float` = `min(cap, base * 2**attempt)` (чистая).
  - `Egress(url: str, *, buffer_size: int = 1000, backoff_base: float = 0.5, backoff_max: float = 30.0)` с `async connect()`, `async send(payload: dict)`, `async close()`; внутренний `_buffer: deque`, `async _flush()`.

- [ ] **Step 1: Переписать тест egress (падающий)**

Заменить содержимое `services/mavlink-bridge/tests/test_egress.py` на:

```python
import asyncio
import json

from egress import Egress, backoff_delay, encode


# Сериализация
def test_encode_roundtrip() -> None:
    payload = {"aircraft_id": "1", "gnss": None}
    assert json.loads(encode(payload)) == payload


# Backoff растёт и упирается в потолок
def test_backoff_delay_sequence() -> None:
    assert backoff_delay(0, 0.5, 30.0) == 0.5
    assert backoff_delay(1, 0.5, 30.0) == 1.0
    assert backoff_delay(3, 0.5, 30.0) == 4.0
    assert backoff_delay(20, 0.5, 30.0) == 30.0


class FakeConn:
    def __init__(self) -> None:
        self.sent: list[str] = []

    async def send(self, data: str) -> None:
        self.sent.append(data)


class BrokenConn:
    async def send(self, data: str) -> None:
        raise OSError("broken pipe")


# Отправка при живом соединении
def test_send_forwards_to_conn() -> None:
    eg = Egress("ws://ingestion:8080/ws")
    eg._conn = FakeConn()
    asyncio.run(eg.send({"aircraft_id": "1"}))
    assert json.loads(eg._conn.sent[0]) == {"aircraft_id": "1"}
    assert len(eg._buffer) == 0


# Разрыв при отправке → кадр буферится, не теряется
def test_send_buffers_on_failure() -> None:
    eg = Egress("ws://ingestion:8080/ws")
    eg._conn = BrokenConn()
    asyncio.run(eg.send({"aircraft_id": "1"}))
    assert list(eg._buffer) == [{"aircraft_id": "1"}]
    assert eg._conn is None


# Флаш отдаёт буфер по порядку
def test_flush_drains_in_order() -> None:
    eg = Egress("ws://ingestion:8080/ws")
    eg._buffer.append({"n": 1})
    eg._buffer.append({"n": 2})
    eg._conn = FakeConn()
    asyncio.run(eg._flush())
    assert [json.loads(s) for s in eg._conn.sent] == [{"n": 1}, {"n": 2}]
    assert len(eg._buffer) == 0


# Overflow роняет старейший
def test_buffer_drops_oldest_on_overflow() -> None:
    eg = Egress("ws://ingestion:8080/ws", buffer_size=2)
    eg._conn = None
    for i in range(3):
        eg._buffer.append({"n": i})
    assert list(eg._buffer) == [{"n": 1}, {"n": 2}]
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_egress.py -v`
Expected: FAIL with `ImportError: cannot import name 'backoff_delay'`

- [ ] **Step 3: Переписать `egress.py`**

Заменить содержимое `services/mavlink-bridge/egress.py` на:

```python
import asyncio
import json
from collections import deque

import websockets


# Сериализация кадра
def encode(payload: dict) -> str:
    return json.dumps(payload)


# Задержка бэкоффа
def backoff_delay(attempt: int, base: float, cap: float) -> float:
    return min(cap, base * 2 ** attempt)


class Egress:
    """ОТПРАВКА ТЕЛЕМЕТРИИ В INGESTION"""

    def __init__(
        self,
        url: str,
        *,
        buffer_size: int = 1000,
        backoff_base: float = 0.5,
        backoff_max: float = 30.0,
    ) -> None:
        self._url = url
        self._conn = None
        self._buffer: deque = deque(maxlen=buffer_size)
        self._backoff_base = backoff_base
        self._backoff_max = backoff_max
        self._reconnecting: asyncio.Task | None = None

    # Подключение
    async def connect(self) -> None:
        self._conn = await websockets.connect(self._url)

    # Отправка кадра
    async def send(self, payload: dict) -> None:
        self._buffer.append(payload)
        if self._conn is not None:
            await self._flush()
        else:
            self._ensure_reconnect()

    # Слив буфера
    async def _flush(self) -> None:
        while self._buffer and self._conn is not None:
            frame = self._buffer[0]
            try:
                await self._conn.send(encode(frame))
            except (websockets.ConnectionClosed, OSError):
                self._conn = None
                self._ensure_reconnect()
                return
            self._buffer.popleft()

    # Запуск реконнекта
    def _ensure_reconnect(self) -> None:
        if self._reconnecting is None or self._reconnecting.done():
            self._reconnecting = asyncio.ensure_future(self._reconnect())

    # Цикл реконнекта
    async def _reconnect(self) -> None:
        attempt = 0
        while self._conn is None:
            try:
                await self.connect()
            except (OSError, websockets.WebSocketException):
                await asyncio.sleep(backoff_delay(attempt, self._backoff_base, self._backoff_max))
                attempt += 1
                continue
            await self._flush()

    # Закрытие
    async def close(self) -> None:
        if self._reconnecting is not None:
            self._reconnecting.cancel()
            self._reconnecting = None
        if self._conn is not None:
            await self._conn.close()
            self._conn = None


# Пример использования
# eg = Egress("ws://ingestion:8080/ws", buffer_size=1000)
# await eg.connect()
# await eg.send({"aircraft_id": "1"})
```

- [ ] **Step 4: Запустить тест — убедиться, что проходит**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_egress.py -v`
Expected: PASS (все тесты egress зелёные)

- [ ] **Step 5: Commit**

```bash
git add services/mavlink-bridge/egress.py services/mavlink-bridge/tests/test_egress.py
git commit -m "feat(mavlink-bridge): egress reconnect + bounded buffer с drop-oldest"
```

---

### Task 5: `config` + `main` — проводка egress-настроек

**Files:**
- Modify: `services/mavlink-bridge/config.py`
- Modify: `services/mavlink-bridge/main.py`
- Test: `services/mavlink-bridge/tests/test_config.py`

**Interfaces:**
- Consumes: `Egress(...)` kwargs из Task 4.
- Produces: на `Config` поля `egress_buffer_size: int`, `egress_backoff_base: float`, `egress_backoff_max: float`; `main` создаёт `Egress(cfg.ingestion_ws_url, buffer_size=cfg.egress_buffer_size, backoff_base=cfg.egress_backoff_base, backoff_max=cfg.egress_backoff_max)`.

- [ ] **Step 1: Дополнить тест конфига (падающий)**

Append to `services/mavlink-bridge/tests/test_config.py`:

```python
# Egress-дефолты
def test_egress_defaults(monkeypatch) -> None:
    for key in ("EGRESS_BUFFER_SIZE", "EGRESS_BACKOFF_BASE", "EGRESS_BACKOFF_MAX"):
        monkeypatch.delenv(key, raising=False)
    cfg = Config.from_env()
    assert cfg.egress_buffer_size == 1000
    assert cfg.egress_backoff_base == 0.5
    assert cfg.egress_backoff_max == 30.0


# Egress-переопределение
def test_egress_overrides(monkeypatch) -> None:
    monkeypatch.setenv("EGRESS_BUFFER_SIZE", "50")
    monkeypatch.setenv("EGRESS_BACKOFF_MAX", "10.0")
    cfg = Config.from_env()
    assert cfg.egress_buffer_size == 50
    assert cfg.egress_backoff_max == 10.0
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/mavlink-bridge && uv run pytest tests/test_config.py -v`
Expected: FAIL with `AttributeError`/`TypeError` (полей нет)

- [ ] **Step 3: Добавить поля в `Config`**

В `services/mavlink-bridge/config.py` в тело `@dataclass Config` (после `gnss_min_satellites`) добавить:

```python
    egress_buffer_size: int
    egress_backoff_base: float
    egress_backoff_max: float
```

И в `from_env()` (после `gnss_min_satellites=...`) добавить:

```python
            egress_buffer_size=int(_env("EGRESS_BUFFER_SIZE", "1000")),
            egress_backoff_base=float(_env("EGRESS_BACKOFF_BASE", "0.5")),
            egress_backoff_max=float(_env("EGRESS_BACKOFF_MAX", "30.0")),
```

- [ ] **Step 4: Прокинуть в `main`**

В `services/mavlink-bridge/main.py` заменить строку создания egress:

```python
    egress = Egress(cfg.ingestion_ws_url)
```

на:

```python
    egress = Egress(
        cfg.ingestion_ws_url,
        buffer_size=cfg.egress_buffer_size,
        backoff_base=cfg.egress_backoff_base,
        backoff_max=cfg.egress_backoff_max,
    )
```

- [ ] **Step 5: Запустить весь набор — убедиться, что зелено**

Run: `cd services/mavlink-bridge && uv run pytest -v`
Expected: PASS (весь набор зелёный — config/mapper/commands/egress/smoke)

- [ ] **Step 6: Commit**

```bash
git add services/mavlink-bridge/config.py services/mavlink-bridge/main.py services/mavlink-bridge/tests/test_config.py
git commit -m "feat(mavlink-bridge): egress-настройки из env, проводка в main"
```

---

### Task 6: Документация модуля

**Files:**
- Modify: `services/mavlink-bridge/CLAUDE.md`

**Interfaces:**
- Consumes: готовые швы Tasks 1–5.

- [ ] **Step 1: Обновить «Куда растёт» в модульном CLAUDE.md**

В `services/mavlink-bridge/CLAUDE.md` заменить абзац **«Куда растёт.»** на:

```markdown
**Швы (готово, фаза 1).** Команды `mission_*` (upload/start/pause/clear),
`offboard_*` (start/stop/position/velocity), `param_*` (set/get/get_all) — на плагинах
MAVSDK; `egress` — reconnect с бэкоффом + bounded buffer (deque, drop-oldest).
Контракты — в `commands._HANDLERS`, трансляция waypoints — в `mapper.build_mission_items`.

**Куда растёт (фазы 2–4, см. `docs/superpowers/specs/2026-06-23-mavlink-bridge-seams-design.md`).**
app-публикатор команд → пул `mavsdk_server` на рой (до 50 бортов, маршрутизация по
`aircraft_id`) → боевые mission/offboard стейт-машины с мониторингом `mission_progress`.
```

- [ ] **Step 2: Commit**

```bash
git add services/mavlink-bridge/CLAUDE.md
git commit -m "docs(mavlink-bridge): актуализировать CLAUDE.md под швы фазы 1"
```

---

## Self-Review

**1. Spec coverage:**
- Команды mission (upload/start/pause/clear) → Task 2 (клиент) + Task 3 (диспетч). ✓
- Команды offboard (start/stop/position/velocity) → Task 2 + Task 3. ✓
- Команды param (set/get/get_all) → Task 2 + Task 3. ✓
- `build_mission_items` чистым ядром → Task 1. ✓
- egress bounded buffer + drop-oldest + backoff → Task 4. ✓
- `backoff_delay` чистый хелпер → Task 4. ✓
- Новые env (`EGRESS_BUFFER_SIZE/BACKOFF_BASE/BACKOFF_MAX`) + проводка → Task 5. ✓
- `offboard_start` шлёт нулевой setpoint до start → Task 2 Step 3. ✓
- `param_set` int/float по типу value → Task 2 Step 3. ✓
- Дорожная карта/CLAUDE.md → Task 6. ✓

**2. Placeholder scan:** код приведён полностью в каждом шаге, плейсхолдеров нет. Чисто.

**3. Type consistency:** методы `MavsdkClient` (`mission_upload(waypoints)`, `offboard_velocity(north,east,down,yaw)`, `param_set(name,value)`, …) одинаково названы и вызваны в Task 2 (определение), Task 3 (хендлеры/тесты `SeamClient`). `Egress(url, *, buffer_size, backoff_base, backoff_max)` и `backoff_delay(attempt,base,cap)` совпадают между Task 4 (определение) и Task 5 (вызов в main). `build_mission_items(waypoints, *, default_speed)` совпадает между Task 1 (определение) и Task 2 (вызов в `mission_upload`). ✓

**Открытый момент для исполнителя:** при первом импорте `mavsdk.mission`/`mavsdk.offboard` в тестах убедись, что `mavsdk==3.15.3` стоит в `.venv` (он уже есть по `uv.lock`); enum-доступ `MissionItem.CameraAction.NONE` — атрибут класса, импорта enum отдельно не требует.
