# app-публикатор команд (фаза 2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Превратить заглушку модуля `commands` в валидирующий персистентный публикатор: оператор → REST → валидация под команду → аудит в схему `commands` (роль `commands_role`) → публикация в `commands.mavlink`.

**Architecture:** Существующий модуль `services/app/app/modules/commands/` дополняется по установленному паттерну (validation/models/schemas/service/router) + schema-per-module. Чистое ядро валидации (`validation.py`) — главный объект тестов. Аудит пишется в `commands.command_log` своей ролью; команда публикуется в очередь, которую слушает mavlink-bridge. `init.sql` не меняется (схема/роль/гранты уже заведены).

**Tech Stack:** Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2 (async, asyncpg, JSONB), aio-pika, pytest 8.3.4 + pytest-asyncio (`asyncio_mode=auto`).

## Global Constraints

- **Python 3.11**, через `uv`; тесты — `cd services/app && uv run pytest`.
- **Стиль комментариев (строго, корневой `CLAUDE.md`):** над каждой функцией/методом — 1–3 слова по-русски; внутри каждого класса — один UPPERCASE-докстринг 3–5 слов по-русски; в конце каждого класса — пример использования (одна строка-комментарий допустима); других комментариев нет. Type hints обязательны.
- **Очередь публикации:** `commands.mavlink` (durable, persistent — `publisher.publish` это обеспечивает). Имя зафиксировано фазой 1.
- **Тело сообщения в очередь:** JSON `{command_id, aircraft_id, command, params}`.
- **Словарь команд (единый источник, синхронен с bridge `_HANDLERS`):**
  - без params: `arm, disarm, takeoff, land, return, mission_start, mission_pause, mission_clear, offboard_start, offboard_stop, param_get_all`;
  - `goto` → `{lat, lon, alt, yaw}` (все float);
  - `offboard_position`, `offboard_velocity` → `{north, east, down, yaw}` (все float);
  - `mission_upload` → `{waypoints: [{lat, lon, alt, speed?}]}` (непустой список);
  - `param_set` → `{name: str, value: bool|int|float}`;
  - `param_get` → `{name: str, type?: str}`.
- **Все param-модели `extra="forbid"`** — лишние поля отклоняются.
- **Аудит-таблица:** `commands.command_log(command_id PK str, aircraft_id str, command str, params JSONB, status str=queued, created_at timestamptz)`. Без cross-schema FK.
- **MODULE_DB-запись:** `"commands": ("commands_role", "commands", "commands")`.
- **Порядок:** validate → persist(`queued`) → publish → metric. Невалид → `422` (без записи/публикации); ошибка publish → `502` (строка остаётся `queued`); нет id → `404`.
- **Метрика:** `commands_dispatched_total[command]` инкрементится только после успешной публикации.
- **Изоляция:** модуль ходит в БД только ролью `commands_role`, только схема `commands`.

---

## File Structure

```
services/app/app/modules/commands/
  validation.py   # НОВЫЙ: param-модели + validate_command + UnknownCommand (ядро)
  models.py       # НОВЫЙ: CommandLog
  schemas.py      # МОДИФ: CommandIn, CommandAck, CommandRecord
  service.py      # МОДИФ: dispatch/list_commands/get_command + PublishError
  router.py       # МОДИФ: POST + GET список + GET по id
  CLAUDE.md       # МОДИФ
services/app/app/core/db.py   # МОДИФ: +"commands" в MODULE_DB, импорт в init_db()
services/app/tests/
  test_commands_validation.py  # НОВЫЙ
  test_commands_models.py      # НОВЫЙ
  test_commands_schemas.py     # НОВЫЙ
  test_commands_service.py     # НОВЫЙ
  test_commands_router.py      # НОВЫЙ
```

Порядок задач: ядро валидации → модель+БД-проводка → схемы → сервис → роутер → доки. Каждая задача — самостоятельный зелёный коммит. Все тесты гоняются без Postgres/RabbitMQ.

---

### Task 1: `validation.py` — валидация команд (чистое ядро)

**Files:**
- Create: `services/app/app/modules/commands/validation.py`
- Test: `services/app/tests/test_commands_validation.py`

**Interfaces:**
- Produces:
  - `UnknownCommand(ValueError)`;
  - `validate_command(command: str, params: dict) -> dict` — валидирует params под команду, возвращает нормализованный dict (без `None`-полей); неизвестная команда → `UnknownCommand`; несоответствие → `pydantic.ValidationError`.

- [ ] **Step 1: Написать падающий тест**

Create `services/app/tests/test_commands_validation.py`:

```python
import pytest
from pydantic import ValidationError

from app.modules.commands.validation import UnknownCommand, validate_command


# Без параметров
def test_no_param_command_ok() -> None:
    assert validate_command("arm", {}) == {}


# Лишнее поле у без-параметрической
def test_no_param_rejects_extra() -> None:
    with pytest.raises(ValidationError):
        validate_command("arm", {"x": 1})


# goto валиден
def test_goto_ok() -> None:
    out = validate_command("goto", {"lat": 61.0, "lon": 69.0, "alt": 100.0, "yaw": 0.0})
    assert out == {"lat": 61.0, "lon": 69.0, "alt": 100.0, "yaw": 0.0}


# goto без поля
def test_goto_missing_field() -> None:
    with pytest.raises(ValidationError):
        validate_command("goto", {"lat": 61.0})


# goto с лишним полем
def test_goto_extra_field() -> None:
    with pytest.raises(ValidationError):
        validate_command("goto", {"lat": 61.0, "lon": 69.0, "alt": 1.0, "yaw": 0.0, "z": 9})


# offboard_velocity валиден
def test_offboard_velocity_ok() -> None:
    out = validate_command("offboard_velocity", {"north": 2.0, "east": 0.0, "down": 0.0, "yaw": 30.0})
    assert out == {"north": 2.0, "east": 0.0, "down": 0.0, "yaw": 30.0}


# mission_upload валиден, speed опускается
def test_mission_upload_ok() -> None:
    out = validate_command(
        "mission_upload",
        {"waypoints": [{"lat": 61.0, "lon": 69.0, "alt": 100.0}]},
    )
    assert out == {"waypoints": [{"lat": 61.0, "lon": 69.0, "alt": 100.0}]}


# mission_upload пустой список
def test_mission_upload_empty() -> None:
    with pytest.raises(ValidationError):
        validate_command("mission_upload", {"waypoints": []})


# param_set валиден
def test_param_set_ok() -> None:
    assert validate_command("param_set", {"name": "MPC_XY_VEL_MAX", "value": 12.0}) == {
        "name": "MPC_XY_VEL_MAX",
        "value": 12.0,
    }


# param_set строкой значение
def test_param_set_rejects_str_value() -> None:
    with pytest.raises(ValidationError):
        validate_command("param_set", {"name": "X", "value": "abc"})


# param_get без type
def test_param_get_omits_type() -> None:
    assert validate_command("param_get", {"name": "X"}) == {"name": "X"}


# Неизвестная команда
def test_unknown_command() -> None:
    with pytest.raises(UnknownCommand):
        validate_command("explode", {})
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/app && uv run pytest tests/test_commands_validation.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.modules.commands.validation'`

- [ ] **Step 3: Реализовать `validation.py`**

Create `services/app/app/modules/commands/validation.py`:

```python
from pydantic import BaseModel, ConfigDict, Field


class UnknownCommand(ValueError):
    """НЕИЗВЕСТНАЯ КОМАНДА ОПЕРАТОРА"""


# Пример использования
# raise UnknownCommand("explode")


class _NoParams(BaseModel):
    """КОМАНДА БЕЗ ПАРАМЕТРОВ"""

    model_config = ConfigDict(extra="forbid")


# Пример использования
# _NoParams.model_validate({})


class _Goto(BaseModel):
    """ПОЛЁТ В ТОЧКУ"""

    model_config = ConfigDict(extra="forbid")

    lat: float
    lon: float
    alt: float
    yaw: float


# Пример использования
# _Goto.model_validate({"lat": 61.0, "lon": 69.0, "alt": 100.0, "yaw": 0.0})


class _OffboardSetpoint(BaseModel):
    """OFFBOARD SETPOINT NED"""

    model_config = ConfigDict(extra="forbid")

    north: float
    east: float
    down: float
    yaw: float


# Пример использования
# _OffboardSetpoint.model_validate({"north": 2.0, "east": 0.0, "down": 0.0, "yaw": 30.0})


class _Waypoint(BaseModel):
    """ТОЧКА МАРШРУТА"""

    model_config = ConfigDict(extra="forbid")

    lat: float
    lon: float
    alt: float
    speed: float | None = None


# Пример использования
# _Waypoint.model_validate({"lat": 61.0, "lon": 69.0, "alt": 100.0})


class _MissionUpload(BaseModel):
    """ЗАГРУЗКА МАРШРУТА БОРТУ"""

    model_config = ConfigDict(extra="forbid")

    waypoints: list[_Waypoint] = Field(min_length=1)


# Пример использования
# _MissionUpload.model_validate({"waypoints": [{"lat": 61.0, "lon": 69.0, "alt": 100.0}]})


class _ParamSet(BaseModel):
    """ЗАПИСЬ ПАРАМЕТРА БОРТА"""

    model_config = ConfigDict(extra="forbid")

    name: str
    value: bool | int | float


# Пример использования
# _ParamSet.model_validate({"name": "MPC_XY_VEL_MAX", "value": 12.0})


class _ParamGet(BaseModel):
    """ЧТЕНИЕ ПАРАМЕТРА БОРТА"""

    model_config = ConfigDict(extra="forbid")

    name: str
    type: str | None = None


# Пример использования
# _ParamGet.model_validate({"name": "MPC_XY_VEL_MAX"})


_PARAM_MODELS: dict[str, type[BaseModel]] = {
    "arm": _NoParams,
    "disarm": _NoParams,
    "takeoff": _NoParams,
    "land": _NoParams,
    "return": _NoParams,
    "mission_start": _NoParams,
    "mission_pause": _NoParams,
    "mission_clear": _NoParams,
    "offboard_start": _NoParams,
    "offboard_stop": _NoParams,
    "param_get_all": _NoParams,
    "goto": _Goto,
    "offboard_position": _OffboardSetpoint,
    "offboard_velocity": _OffboardSetpoint,
    "mission_upload": _MissionUpload,
    "param_set": _ParamSet,
    "param_get": _ParamGet,
}


# Валидация команды
def validate_command(command: str, params: dict) -> dict:
    model = _PARAM_MODELS.get(command)
    if model is None:
        raise UnknownCommand(command)
    return model.model_validate(params).model_dump(exclude_none=True)


# Пример использования
# params = validate_command("goto", {"lat": 61.0, "lon": 69.0, "alt": 100.0, "yaw": 0.0})
```

- [ ] **Step 4: Запустить тест — убедиться, что проходит**

Run: `cd services/app && uv run pytest tests/test_commands_validation.py -q`
Expected: PASS (12 passed)

- [ ] **Step 5: Commit**

```bash
git add services/app/app/modules/commands/validation.py services/app/tests/test_commands_validation.py
git commit -m "feat(commands): validate_command — по-командная валидация params"
```

---

### Task 2: `models.py` + проводка `core/db.py`

**Files:**
- Create: `services/app/app/modules/commands/models.py`
- Modify: `services/app/app/core/db.py`
- Test: `services/app/tests/test_commands_models.py`

**Interfaces:**
- Produces: `CommandLog` (ORM, схема `commands`, таблица `command_log`); запись `"commands"` в `MODULE_DB`; импорт моделей в `init_db()`.

- [ ] **Step 1: Написать падающий тест**

Create `services/app/tests/test_commands_models.py`:

```python
from app.core.db import MODULE_DB
from app.modules.commands.models import CommandLog


# Модуль в карте ролей
def test_commands_module_registered() -> None:
    assert MODULE_DB["commands"] == ("commands_role", "commands", "commands")


# Схема и колонки таблицы
def test_command_log_table() -> None:
    assert CommandLog.__table__.schema == "commands"
    assert CommandLog.__tablename__ == "command_log"
    cols = set(CommandLog.__table__.columns.keys())
    assert cols == {"command_id", "aircraft_id", "command", "params", "status", "created_at"}
    assert list(CommandLog.__table__.primary_key.columns.keys()) == ["command_id"]
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/app && uv run pytest tests/test_commands_models.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.modules.commands.models'`

- [ ] **Step 3: Реализовать `models.py`**

Create `services/app/app/modules/commands/models.py`:

```python
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class CommandLog(Base):
    """ЖУРНАЛ КОМАНД ОПЕРАТОРА"""

    __tablename__ = "command_log"
    __table_args__ = {"schema": "commands"}

    command_id: Mapped[str] = mapped_column(String, primary_key=True)
    aircraft_id: Mapped[str] = mapped_column(String, nullable=False)
    command: Mapped[str] = mapped_column(String, nullable=False)
    params: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    status: Mapped[str] = mapped_column(String, default="queued")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# Пример использования
# log = CommandLog(command_id="cmd-1", aircraft_id="uav-1", command="goto", params={})
```

- [ ] **Step 4: Подключить модуль в `core/db.py`**

В `services/app/app/core/db.py` расширить `MODULE_DB` (добавить ключ к существующим):

```python
MODULE_DB: dict[str, tuple[str, str, str]] = {
    "fleet": ("fleet_role", "fleet", "fleet"),
    "routes": ("routes_role", "routes", "routes"),
    "commands": ("commands_role", "commands", "commands"),
}
```

И в `init_db()` добавить импорт модели рядом с существующими (внутри функции):

```python
    from app.modules.commands import models as _commands  # noqa: F401
```

- [ ] **Step 5: Запустить тест — убедиться, что проходит**

Run: `cd services/app && uv run pytest tests/test_commands_models.py -q`
Expected: PASS (2 passed)

- [ ] **Step 6: Commit**

```bash
git add services/app/app/modules/commands/models.py services/app/app/core/db.py services/app/tests/test_commands_models.py
git commit -m "feat(commands): CommandLog + подключение схемы commands в MODULE_DB"
```

---

### Task 3: `schemas.py` — вход/выход

**Files:**
- Modify: `services/app/app/modules/commands/schemas.py`
- Test: `services/app/tests/test_commands_schemas.py`

**Interfaces:**
- Produces:
  - `CommandIn(aircraft_id: str, command: str, params: dict[str, Any] = {})`;
  - `CommandAck(command_id: str, aircraft_id: str, command: str, accepted: bool)`;
  - `CommandRecord(command_id, aircraft_id, command, params: dict, status: str, created_at: datetime)` с `from_attributes=True`.

- [ ] **Step 1: Написать падающий тест**

Create `services/app/tests/test_commands_schemas.py`:

```python
from datetime import datetime, timezone

from app.modules.commands.schemas import CommandAck, CommandIn, CommandRecord


# Вход по умолчанию пустые params
def test_command_in_defaults() -> None:
    data = CommandIn(aircraft_id="uav-1", command="arm")
    assert data.params == {}


# Подтверждение
def test_command_ack() -> None:
    ack = CommandAck(command_id="cmd-1", aircraft_id="uav-1", command="arm", accepted=True)
    assert ack.accepted is True


# Запись из ORM-объекта
def test_command_record_from_attributes() -> None:
    class _Row:
        command_id = "cmd-1"
        aircraft_id = "uav-1"
        command = "goto"
        params = {"lat": 61.0}
        status = "queued"
        created_at = datetime(2026, 6, 23, tzinfo=timezone.utc)

    rec = CommandRecord.model_validate(_Row())
    assert rec.command_id == "cmd-1"
    assert rec.status == "queued"
    assert rec.params == {"lat": 61.0}
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/app && uv run pytest tests/test_commands_schemas.py -q`
Expected: FAIL with `ImportError: cannot import name 'CommandRecord'`

- [ ] **Step 3: Переписать `schemas.py`**

Заменить содержимое `services/app/app/modules/commands/schemas.py` на:

```python
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CommandIn(BaseModel):
    """ВХОД: КОМАНДА АППАРАТУ"""

    aircraft_id: str
    command: str
    params: dict[str, Any] = Field(default_factory=dict)


# Пример использования
# data = CommandIn(aircraft_id="uav-1", command="goto", params={"lat": 61.0, "lon": 69.0, "alt": 100.0, "yaw": 0.0})


class CommandAck(BaseModel):
    """ВЫХОД: ПОДТВЕРЖДЕНИЕ КОМАНДЫ"""

    command_id: str
    aircraft_id: str
    command: str
    accepted: bool


# Пример использования
# ack = CommandAck(command_id="cmd-1", aircraft_id="uav-1", command="goto", accepted=True)


class CommandRecord(BaseModel):
    """АУДИТ-ЗАПИСЬ КОМАНДЫ"""

    model_config = ConfigDict(from_attributes=True)

    command_id: str
    aircraft_id: str
    command: str
    params: dict[str, Any]
    status: str
    created_at: datetime


# Пример использования
# rec = CommandRecord.model_validate(command_log_row)
```

- [ ] **Step 4: Запустить тест — убедиться, что проходит**

Run: `cd services/app && uv run pytest tests/test_commands_schemas.py -q`
Expected: PASS (3 passed)

- [ ] **Step 5: Commit**

```bash
git add services/app/app/modules/commands/schemas.py services/app/tests/test_commands_schemas.py
git commit -m "feat(commands): схемы CommandIn/CommandAck/CommandRecord"
```

---

### Task 4: `service.py` — dispatch/list/get

**Files:**
- Modify: `services/app/app/modules/commands/service.py`
- Test: `services/app/tests/test_commands_service.py`

**Interfaces:**
- Consumes: `validate_command` (Task 1), `CommandLog` (Task 2), `CommandIn/CommandAck/CommandRecord` (Task 3), `publisher` (`app.core.messaging`), `commands_dispatched` (`app.core.metrics`).
- Produces:
  - `PublishError(RuntimeError)`;
  - `async dispatch(session, payload: CommandIn) -> CommandAck`;
  - `async list_commands(session, aircraft_id: str | None = None) -> list[CommandRecord]`;
  - `async get_command(session, command_id: str) -> CommandRecord | None`;
  - константа `COMMANDS_QUEUE = "commands.mavlink"`.

- [ ] **Step 1: Написать падающий тест**

Create `services/app/tests/test_commands_service.py`:

```python
import json

import pytest

from app.modules.commands import service
from app.modules.commands.models import CommandLog
from app.modules.commands.schemas import CommandIn
from app.modules.commands.validation import UnknownCommand


class _FakeSession:
    def __init__(self, rows: list | None = None) -> None:
        self.added: list = []
        self.committed = False
        self._rows = rows or []

    def add(self, obj) -> None:
        self.added.append(obj)

    async def commit(self) -> None:
        self.committed = True

    async def execute(self, _stmt):
        rows = self._rows

        class _Result:
            def scalars(self_inner):
                class _Scalars:
                    def all(self_s):
                        return rows

                return _Scalars()

        return _Result()

    async def get(self, _model, command_id):
        for row in self._rows:
            if row.command_id == command_id:
                return row
        return None


class _FakePublisher:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.published: list = []

    async def publish(self, routing_key: str, body: bytes) -> None:
        if self.fail:
            raise RuntimeError("шина недоступна")
        self.published.append((routing_key, body))


# Отправка пишет аудит и публикует
async def test_dispatch_persists_and_publishes(monkeypatch) -> None:
    pub = _FakePublisher()
    monkeypatch.setattr(service, "publisher", pub)
    session = _FakeSession()
    ack = await service.dispatch(
        session,
        CommandIn(aircraft_id="uav-1", command="goto", params={"lat": 61.0, "lon": 69.0, "alt": 100.0, "yaw": 0.0}),
    )
    assert ack.accepted is True
    assert ack.command_id.startswith("cmd-")
    assert session.committed is True
    assert len(session.added) == 1
    row = session.added[0]
    assert isinstance(row, CommandLog)
    assert row.status == "queued"
    assert row.params == {"lat": 61.0, "lon": 69.0, "alt": 100.0, "yaw": 0.0}
    assert len(pub.published) == 1
    routing_key, body = pub.published[0]
    assert routing_key == "commands.mavlink"
    payload = json.loads(body)
    assert payload["command"] == "goto"
    assert payload["command_id"] == ack.command_id
    assert payload["params"] == {"lat": 61.0, "lon": 69.0, "alt": 100.0, "yaw": 0.0}


# Невалидная команда не пишет и не публикует
async def test_dispatch_invalid_command(monkeypatch) -> None:
    pub = _FakePublisher()
    monkeypatch.setattr(service, "publisher", pub)
    session = _FakeSession()
    with pytest.raises(UnknownCommand):
        await service.dispatch(session, CommandIn(aircraft_id="uav-1", command="explode"))
    assert session.added == []
    assert pub.published == []


# Падение публикации → PublishError, строка записана
async def test_dispatch_publish_failure(monkeypatch) -> None:
    pub = _FakePublisher(fail=True)
    monkeypatch.setattr(service, "publisher", pub)
    session = _FakeSession()
    with pytest.raises(service.PublishError):
        await service.dispatch(session, CommandIn(aircraft_id="uav-1", command="arm"))
    assert len(session.added) == 1
    assert session.committed is True


# История фильтрует и отдаёт записи
async def test_list_commands() -> None:
    class _Row:
        command_id = "cmd-1"
        aircraft_id = "uav-1"
        command = "arm"
        params: dict = {}
        status = "queued"
        from datetime import datetime, timezone

        created_at = datetime(2026, 6, 23, tzinfo=timezone.utc)

    session = _FakeSession(rows=[_Row()])
    out = await service.list_commands(session, aircraft_id="uav-1")
    assert len(out) == 1
    assert out[0].command_id == "cmd-1"


# Команда по id, отсутствие → None
async def test_get_command_missing() -> None:
    session = _FakeSession(rows=[])
    assert await service.get_command(session, "cmd-x") is None
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/app && uv run pytest tests/test_commands_service.py -q`
Expected: FAIL with `AttributeError`/`ImportError` (нет `PublishError`/новой сигнатуры `dispatch`)

- [ ] **Step 3: Переписать `service.py`**

Заменить содержимое `services/app/app/modules/commands/service.py` на:

```python
import json
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.messaging import publisher
from app.core.metrics import commands_dispatched
from app.modules.commands.models import CommandLog
from app.modules.commands.schemas import CommandAck, CommandIn, CommandRecord
from app.modules.commands.validation import validate_command

COMMANDS_QUEUE = "commands.mavlink"


class PublishError(RuntimeError):
    """ОШИБКА ПУБЛИКАЦИИ КОМАНДЫ"""


# Пример использования
# raise PublishError("cmd-1")


# Отправка команды
async def dispatch(session: AsyncSession, payload: CommandIn) -> CommandAck:
    params = validate_command(payload.command, payload.params)
    command_id = f"cmd-{uuid.uuid4().hex[:8]}"
    record = CommandLog(
        command_id=command_id,
        aircraft_id=payload.aircraft_id,
        command=payload.command,
        params=params,
        status="queued",
    )
    session.add(record)
    await session.commit()
    body = json.dumps(
        {
            "command_id": command_id,
            "aircraft_id": payload.aircraft_id,
            "command": payload.command,
            "params": params,
        }
    ).encode()
    try:
        await publisher.publish(COMMANDS_QUEUE, body)
    except Exception as exc:
        raise PublishError(command_id) from exc
    commands_dispatched.labels(command=payload.command).inc()
    return CommandAck(
        command_id=command_id,
        aircraft_id=payload.aircraft_id,
        command=payload.command,
        accepted=True,
    )


# История команд
async def list_commands(session: AsyncSession, aircraft_id: str | None = None) -> list[CommandRecord]:
    stmt = select(CommandLog).order_by(CommandLog.created_at.desc())
    if aircraft_id is not None:
        stmt = stmt.where(CommandLog.aircraft_id == aircraft_id)
    result = await session.execute(stmt)
    return [CommandRecord.model_validate(row) for row in result.scalars().all()]


# Команда по ID
async def get_command(session: AsyncSession, command_id: str) -> CommandRecord | None:
    row = await session.get(CommandLog, command_id)
    if row is None:
        return None
    return CommandRecord.model_validate(row)
```

- [ ] **Step 4: Запустить тест — убедиться, что проходит**

Run: `cd services/app && uv run pytest tests/test_commands_service.py -q`
Expected: PASS (5 passed)

- [ ] **Step 5: Commit**

```bash
git add services/app/app/modules/commands/service.py services/app/tests/test_commands_service.py
git commit -m "feat(commands): dispatch с аудитом+публикацией, list/get, PublishError"
```

---

### Task 5: `router.py` — эндпоинты + коды ошибок

**Files:**
- Modify: `services/app/app/modules/commands/router.py`
- Test: `services/app/tests/test_commands_router.py`

**Interfaces:**
- Consumes: `service.dispatch/list_commands/get_command`, `service.PublishError` (Task 4), `validation.UnknownCommand` (Task 1), `session_dependency("commands")` (`app.core.db`).
- Produces: роутер `commands` с `POST /commands`, `GET /commands`, `GET /commands/{command_id}`; маппинг ошибок `(UnknownCommand, ValidationError) → 422`, `PublishError → 502`, отсутствие id → `404`.

- [ ] **Step 1: Написать падающий тест**

Create `services/app/tests/test_commands_router.py`:

```python
import pytest

from app.core.db import session_dependency
from app.main import app
from app.modules.commands import service
from app.modules.commands.router import get_session


class _FakePublisher:
    def __init__(self) -> None:
        self.published: list = []

    async def publish(self, routing_key: str, body: bytes) -> None:
        self.published.append((routing_key, body))


class _FakeSession:
    def __init__(self) -> None:
        self.added: list = []
        self.committed = False

    def add(self, obj) -> None:
        self.added.append(obj)

    async def commit(self) -> None:
        self.committed = True


@pytest.fixture
def override_session():
    session = _FakeSession()

    async def _dep():
        yield session

    app.dependency_overrides[get_session] = _dep
    yield session
    app.dependency_overrides.pop(get_session, None)


# Невалидная команда → 422
async def test_post_invalid_command(client, override_session, monkeypatch) -> None:
    monkeypatch.setattr(service, "publisher", _FakePublisher())
    resp = await client.post("/commands", json={"aircraft_id": "uav-1", "command": "explode"})
    assert resp.status_code == 422
    assert override_session.added == []


# Невалидные params → 422
async def test_post_bad_params(client, override_session, monkeypatch) -> None:
    monkeypatch.setattr(service, "publisher", _FakePublisher())
    resp = await client.post("/commands", json={"aircraft_id": "uav-1", "command": "goto", "params": {"lat": 1.0}})
    assert resp.status_code == 422


# Валидная команда → 200 + публикация
async def test_post_ok(client, override_session, monkeypatch) -> None:
    pub = _FakePublisher()
    monkeypatch.setattr(service, "publisher", pub)
    resp = await client.post(
        "/commands",
        json={"aircraft_id": "uav-1", "command": "goto", "params": {"lat": 61.0, "lon": 69.0, "alt": 100.0, "yaw": 0.0}},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["accepted"] is True
    assert data["command"] == "goto"
    assert len(pub.published) == 1
    assert override_session.committed is True
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/app && uv run pytest tests/test_commands_router.py -q`
Expected: FAIL with `ImportError: cannot import name 'get_session'` (роутер ещё не объявляет сессию/эндпоинты)

- [ ] **Step 3: Переписать `router.py`**

Заменить содержимое `services/app/app/modules/commands/router.py` на:

```python
from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import session_dependency
from app.modules.commands import service
from app.modules.commands.schemas import CommandAck, CommandIn, CommandRecord
from app.modules.commands.validation import UnknownCommand

router = APIRouter(prefix="/commands", tags=["commands"])
get_session = session_dependency("commands")


# Отправка команды
@router.post("", response_model=CommandAck, summary="Отправить команду аппарату")
async def send_command(payload: CommandIn, session: AsyncSession = Depends(get_session)):
    try:
        return await service.dispatch(session, payload)
    except (UnknownCommand, ValidationError) as exc:
        raise HTTPException(422, f"невалидная команда: {exc}")
    except service.PublishError as exc:
        raise HTTPException(502, f"шина недоступна: {exc}")


# История команд
@router.get("", response_model=list[CommandRecord], summary="История команд")
async def list_commands(aircraft_id: str | None = None, session: AsyncSession = Depends(get_session)):
    return await service.list_commands(session, aircraft_id)


# Команда по ID
@router.get("/{command_id}", response_model=CommandRecord, summary="Команда по ID")
async def get_command(command_id: str, session: AsyncSession = Depends(get_session)):
    record = await service.get_command(session, command_id)
    if record is None:
        raise HTTPException(404, "Команда не найдена")
    return record
```

- [ ] **Step 4: Запустить тест — убедиться, что проходит**

Run: `cd services/app && uv run pytest tests/test_commands_router.py -q`
Expected: PASS (3 passed)

- [ ] **Step 5: Прогнать модульный набор commands**

Run: `cd services/app && uv run pytest tests/test_commands_validation.py tests/test_commands_models.py tests/test_commands_schemas.py tests/test_commands_service.py tests/test_commands_router.py -q`
Expected: PASS (все тесты commands зелёные)

- [ ] **Step 6: Commit**

```bash
git add services/app/app/modules/commands/router.py services/app/tests/test_commands_router.py
git commit -m "feat(commands): эндпоинты POST/GET + коды ошибок 422/404/502"
```

---

### Task 6: Документация модуля

**Files:**
- Modify: `services/app/app/modules/commands/CLAUDE.md`

**Interfaces:**
- Consumes: готовый модуль Tasks 1–5.

- [ ] **Step 1: Обновить `commands/CLAUDE.md`**

Заменить содержимое `services/app/app/modules/commands/CLAUDE.md` на:

```markdown
# CLAUDE.md — модуль commands

**Назначение.** Публикатор команд оператора аппаратам: валидация под конкретную команду,
аудит в БД, публикация в шину для доставки на борт mavlink-bridge.

**Расположение.** `services/app/app/modules/commands/`

**БД.** Схема `commands`, роль `commands_role`, через `session_dependency("commands")`.
Таблица `command_log` (модель `CommandLog`): `command_id` (PK), `aircraft_id`, `command`,
`params` (JSONB), `status` (`queued`), `created_at`. Без cross-schema FK — связь с fleet по `aircraft_id`.

**Эндпоинты.**
- `POST /commands` — отправить команду (`CommandIn` → `CommandAck`); `422` на невалидную команду/params, `502` если шина недоступна.
- `GET /commands?aircraft_id=` — история (фильтр опционален).
- `GET /commands/{command_id}` — запись по ID (`404` если нет).

**Валидация.** `validation.validate_command` — реестр param-моделей под команды bridge
(`arm/disarm/takeoff/land/return/goto`, `mission_*`, `offboard_*`, `param_*`), `extra="forbid"`.
Единый источник словаря команд, синхронен с bridge `_HANDLERS`.

**RabbitMQ.** Публикует в `commands.mavlink` (durable, persistent). Тело — JSON:
`command_id, aircraft_id, command, params`.

**Метрики.** `commands_dispatched_total[command]` — после успешной публикации.

**Порядок.** validate → persist(`queued`) → publish → metric. Аудит фиксирует намерение;
при сбое публикации строка остаётся `queued` (ретрай — будущая фаза).

**Инварианты.** Только схема `commands` ролью `commands_role`; чужие схемы не читает.

**Файлы.** `validation.py` (ядро), `models.py` (таблица), `schemas.py` (Pydantic),
`service.py` (логика), `router.py` (эндпоинты).
```

- [ ] **Step 2: Commit**

```bash
git add services/app/app/modules/commands/CLAUDE.md
git commit -m "docs(commands): актуализировать CLAUDE.md под публикатор фазы 2"
```

---

## Self-Review

**1. Spec coverage:**
- Очередь `commands.mavlink` → Task 4 (`COMMANDS_QUEUE`). ✓
- Полная по-командная валидация + `extra="forbid"` → Task 1 (`validation.py`). ✓
- Аудит `commands.command_log` + `commands_role` → Task 2 (`models.py` + `MODULE_DB`). ✓
- schema-per-module проводка (`init_db` импорт) → Task 2 Step 4. ✓
- Эндпоинты POST + GET список + GET по id → Task 5. ✓
- Коды ошибок 422/404/502 → Task 5 (маппинг). ✓
- Порядок persist-then-publish, метрика после публикации → Task 4 `dispatch`. ✓
- `CommandRecord` из ORM (`from_attributes`) → Task 3. ✓
- Документация → Task 6. ✓
- `init.sql` не меняется (подтверждено): нет задачи — верно.

**2. Placeholder scan:** код приведён полностью в каждом шаге; плейсхолдеров нет. Чисто.

**3. Type consistency:** `validate_command(command, params) -> dict` един между Task 1 (опр.) и Task 4 (вызов). `CommandLog` поля/схема едины между Task 2 (опр.), Task 4 (создание) и Task 5/3 (`CommandRecord`). `dispatch(session, payload)`/`list_commands(session, aircraft_id)`/`get_command(session, command_id)` и `PublishError` едины между Task 4 (опр.) и Task 5 (вызов/маппинг). `get_session = session_dependency("commands")` един между Task 5 (опр.) и тестом роутера (override). `MODULE_DB["commands"]` кортеж `(role, password, schema)` совпадает с форматом fleet/routes. ✓

**Открытый момент для исполнителя:** тесты сервиса/роутера используют фейк-сессию и мок `publisher` — Postgres/RabbitMQ не требуются. `client`-фикстура (conftest) не запускает lifespan, поэтому `publisher` глобал монкипатчится в `service`, а сессия подменяется через `app.dependency_overrides[get_session]`. Импорт `app.main`/`app.core.db` создаёт движок для `commands_role` лениво (без коннекта) — Postgres для импорта не нужен.
