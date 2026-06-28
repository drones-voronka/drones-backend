# Catalog Models (фаза 3A) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Завести app-модуль `catalog` (реестр поддерживаемых моделей дронов, сид + только чтение) и проверять модель при регистрации борта в `fleet`, не нарушая ролевую изоляцию схем.

**Architecture:** Новый модуль `catalog` со своей схемой/ролью (schema-per-module, как `commands`). `DroneModel` — ярлык-allowlist (`code`/`name`/`active`). `fleet.register` инъектит вторую сессию `catalog` и зовёт `catalog.service.is_supported` под ролью `catalog_role`; вставка борта — под `fleet_role`. Неподдерживаемая модель → 422. Сид моделей — в `init_db` приложения (идемпотентный `ON CONFLICT DO NOTHING`).

**Tech Stack:** Python 3.11, FastAPI, SQLAlchemy (async, asyncpg), Pydantic v2, Postgres, pytest (`asyncio_mode=auto`).

## Global Constraints

- Стиль СТРОГО по корневому `CLAUDE.md`: над каждой функцией/методом — комментарий 1–3 слова по-русски; в каждом классе — ОДИН UPPERCASE-докстринг 3–5 слов по-русски; в конце каждого класса — пример использования (строка-комментарий допустима); type hints обязательны; никаких иных комментариев.
- Тесты приложения гоняются: `cd services/app && uv run pytest -q` (`pythonpath=["."]`, `asyncio_mode="auto"` → async-тесты пишутся как голый `async def test_...` без декоратора; тесты с фейк-сессиями НЕ требуют живой БД).
- Ролевая изоляция (инвариант): роль модуля видит только свою схему; никаких cross-schema FK/чтений. Проверка каталога из `fleet` идёт через отдельную `catalog`-сессию, а не через FK.
- schema-per-module: новый модуль = запись в `MODULE_DB` + импорт моделей в `init_db` + схема/роль/гранты в `infra/postgres/init.sql`.
- Сид моделей: `orlan-10`/`Орлан-10`, `zala-421`/`ZALA 421`, `supercam-350`/`Суперкам-350` (все `active=True`).
- git рабочий каталог — `/home/v0idhrt/temp/bespilotki_zov`. Для git использовать `git -C /home/v0idhrt/temp/bespilotki_zov ...` либо единый subshell `(cd services/app && ...)`, чтобы persistent `cd` не ломал пути.

---

### Task 1: `catalog/models.py` + проводка `core/db.py`

**Files:**
- Create: `services/app/app/modules/catalog/__init__.py`
- Create: `services/app/app/modules/catalog/models.py`
- Modify: `services/app/app/core/db.py` (MODULE_DB + import в init_db)
- Test: `services/app/tests/test_catalog_models.py`

**Interfaces:**
- Produces: ORM-класс `DroneModel` (схема `catalog`, таблица `drone_model`, колонки `code` PK / `name` / `active`); запись `MODULE_DB["catalog"] = ("catalog_role", "catalog", "catalog")`.

- [ ] **Step 1: Написать падающий тест**

Create `services/app/tests/test_catalog_models.py`:

```python
from app.core.db import MODULE_DB
from app.modules.catalog.models import DroneModel


# Регистрация модуля
def test_catalog_module_registered() -> None:
    assert MODULE_DB["catalog"] == ("catalog_role", "catalog", "catalog")


# Схема таблицы
def test_drone_model_table() -> None:
    assert DroneModel.__table__.schema == "catalog"
    assert DroneModel.__tablename__ == "drone_model"
    cols = set(DroneModel.__table__.columns.keys())
    assert cols == {"code", "name", "active"}
    assert list(DroneModel.__table__.primary_key.columns.keys()) == ["code"]
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/app && uv run pytest tests/test_catalog_models.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.modules.catalog'`

- [ ] **Step 3: Создать пакет и модель**

Create `services/app/app/modules/catalog/__init__.py` (пустой файл).

Create `services/app/app/modules/catalog/models.py`:

```python
from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class DroneModel(Base):
    """СПРАВОЧНИК МОДЕЛЕЙ ДРОНОВ"""

    __tablename__ = "drone_model"
    __table_args__ = {"schema": "catalog"}

    code: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


# Пример использования
# model = DroneModel(code="orlan-10", name="Орлан-10")
```

- [ ] **Step 4: Прописать модуль в `core/db.py`**

В `services/app/app/core/db.py` в словарь `MODULE_DB` добавить строку (после `commands`):

```python
    "commands": ("commands_role", "commands", "commands"),
    "catalog": ("catalog_role", "catalog", "catalog"),
```

И в функции `init_db` добавить импорт моделей каталога (после импорта commands):

```python
    from app.modules.commands import models as _commands  # noqa: F401
    from app.modules.catalog import models as _catalog  # noqa: F401
```

- [ ] **Step 5: Запустить тест — убедиться, что проходит**

Run: `cd services/app && uv run pytest tests/test_catalog_models.py -q`
Expected: PASS (2 passed)

- [ ] **Step 6: Commit**

```bash
git -C /home/v0idhrt/temp/bespilotki_zov add services/app/app/modules/catalog/__init__.py services/app/app/modules/catalog/models.py services/app/app/core/db.py services/app/tests/test_catalog_models.py
git -C /home/v0idhrt/temp/bespilotki_zov commit -m "feat(catalog): DroneModel + проводка модуля в core/db"
```

---

### Task 2: `catalog/schemas.py`

**Files:**
- Create: `services/app/app/modules/catalog/schemas.py`
- Test: `services/app/tests/test_catalog_schemas.py`

**Interfaces:**
- Consumes: `DroneModel` (Task 1).
- Produces: `DroneModelOut(BaseModel, from_attributes=True)` с полями `code: str`, `name: str`, `active: bool`.

- [ ] **Step 1: Написать падающий тест**

Create `services/app/tests/test_catalog_schemas.py`:

```python
from app.modules.catalog.schemas import DroneModelOut


# Запись из ORM-объекта
def test_drone_model_out_from_attributes() -> None:
    class _Row:
        code = "orlan-10"
        name = "Орлан-10"
        active = True

    out = DroneModelOut.model_validate(_Row())
    assert out.code == "orlan-10"
    assert out.name == "Орлан-10"
    assert out.active is True
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/app && uv run pytest tests/test_catalog_schemas.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.modules.catalog.schemas'`

- [ ] **Step 3: Реализовать схему**

Create `services/app/app/modules/catalog/schemas.py`:

```python
from pydantic import BaseModel, ConfigDict


class DroneModelOut(BaseModel):
    """ВЫХОД: МОДЕЛЬ ДРОНА"""

    model_config = ConfigDict(from_attributes=True)

    code: str
    name: str
    active: bool


# Пример использования
# out = DroneModelOut.model_validate(drone_model)
```

- [ ] **Step 4: Запустить тест — убедиться, что проходит**

Run: `cd services/app && uv run pytest tests/test_catalog_schemas.py -q`
Expected: PASS (1 passed)

- [ ] **Step 5: Commit**

```bash
git -C /home/v0idhrt/temp/bespilotki_zov add services/app/app/modules/catalog/schemas.py services/app/tests/test_catalog_schemas.py
git -C /home/v0idhrt/temp/bespilotki_zov commit -m "feat(catalog): схема DroneModelOut"
```

---

### Task 3: `catalog/service.py` — list/get/is_supported

**Files:**
- Create: `services/app/app/modules/catalog/service.py`
- Test: `services/app/tests/test_catalog_service.py`

**Interfaces:**
- Consumes: `DroneModel` (Task 1).
- Produces:
  - `async list_models(session) -> list[DroneModel]`;
  - `async get_model(session, code: str) -> DroneModel | None`;
  - `async is_supported(session, code: str) -> bool` (True только если строка есть И `active is True`).

- [ ] **Step 1: Написать падающий тест**

Create `services/app/tests/test_catalog_service.py`:

```python
from app.modules.catalog import service
from app.modules.catalog.models import DroneModel


class _FakeSession:
    def __init__(self, rows: list | None = None) -> None:
        self._rows = rows or []

    async def execute(self, _stmt):
        rows = self._rows

        class _Result:
            def scalars(self_inner):
                class _Scalars:
                    def all(self_s):
                        return rows

                return _Scalars()

        return _Result()

    async def get(self, _model, code):
        for row in self._rows:
            if row.code == code:
                return row
        return None


# Список моделей
async def test_list_models() -> None:
    session = _FakeSession(rows=[DroneModel(code="orlan-10", name="Орлан-10", active=True)])
    out = await service.list_models(session)
    assert len(out) == 1
    assert out[0].code == "orlan-10"


# Модель по коду
async def test_get_model() -> None:
    session = _FakeSession(rows=[DroneModel(code="orlan-10", name="Орлан-10", active=True)])
    assert (await service.get_model(session, "orlan-10")).code == "orlan-10"
    assert await service.get_model(session, "mavic-3") is None


# Поддерживается активная
async def test_is_supported_active() -> None:
    session = _FakeSession(rows=[DroneModel(code="orlan-10", name="Орлан-10", active=True)])
    assert await service.is_supported(session, "orlan-10") is True


# Неизвестная не поддерживается
async def test_is_supported_unknown() -> None:
    session = _FakeSession(rows=[])
    assert await service.is_supported(session, "mavic-3") is False


# Неактивная не поддерживается
async def test_is_supported_inactive() -> None:
    session = _FakeSession(rows=[DroneModel(code="orlan-10", name="Орлан-10", active=False)])
    assert await service.is_supported(session, "orlan-10") is False
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/app && uv run pytest tests/test_catalog_service.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.modules.catalog.service'`

- [ ] **Step 3: Реализовать сервис**

Create `services/app/app/modules/catalog/service.py`:

```python
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.models import DroneModel


# Список моделей
async def list_models(session: AsyncSession) -> list[DroneModel]:
    result = await session.execute(select(DroneModel))
    return list(result.scalars().all())


# Модель по коду
async def get_model(session: AsyncSession, code: str) -> DroneModel | None:
    return await session.get(DroneModel, code)


# Поддержка модели
async def is_supported(session: AsyncSession, code: str) -> bool:
    model = await session.get(DroneModel, code)
    return model is not None and model.active
```

- [ ] **Step 4: Запустить тест — убедиться, что проходит**

Run: `cd services/app && uv run pytest tests/test_catalog_service.py -q`
Expected: PASS (5 passed)

- [ ] **Step 5: Commit**

```bash
git -C /home/v0idhrt/temp/bespilotki_zov add services/app/app/modules/catalog/service.py services/app/tests/test_catalog_service.py
git -C /home/v0idhrt/temp/bespilotki_zov commit -m "feat(catalog): list_models/get_model/is_supported"
```

---

### Task 4: `catalog/router.py` + проводка в `main.py`

**Files:**
- Create: `services/app/app/modules/catalog/router.py`
- Modify: `services/app/app/main.py` (импорт + tag + include_router)
- Test: `services/app/tests/test_catalog_router.py`

**Interfaces:**
- Consumes: `catalog.service` (Task 3), `DroneModelOut` (Task 2), `session_dependency` (`app.core.db`).
- Produces: `router` (prefix `/catalog`, tag `catalog`), `get_session` (= `session_dependency("catalog")`); эндпоинты `GET /catalog/models`, `GET /catalog/models/{code}`.

- [ ] **Step 1: Написать падающий тест**

Create `services/app/tests/test_catalog_router.py`:

```python
import pytest

from app.main import app
from app.modules.catalog import service
from app.modules.catalog.router import get_session


@pytest.fixture
def override_session():
    async def _dep():
        yield object()

    app.dependency_overrides[get_session] = _dep
    yield
    app.dependency_overrides.pop(get_session, None)


# Список моделей
async def test_list_models(client, override_session, monkeypatch) -> None:
    class _Row:
        code = "orlan-10"
        name = "Орлан-10"
        active = True

    async def _fake_list(_session):
        return [_Row()]

    monkeypatch.setattr(service, "list_models", _fake_list)
    resp = await client.get("/catalog/models")
    assert resp.status_code == 200
    data = resp.json()
    assert data == [{"code": "orlan-10", "name": "Орлан-10", "active": True}]


# Модель найдена
async def test_get_model_ok(client, override_session, monkeypatch) -> None:
    class _Row:
        code = "orlan-10"
        name = "Орлан-10"
        active = True

    async def _fake_get(_session, _code):
        return _Row()

    monkeypatch.setattr(service, "get_model", _fake_get)
    resp = await client.get("/catalog/models/orlan-10")
    assert resp.status_code == 200
    assert resp.json()["code"] == "orlan-10"


# Модель отсутствует → 404
async def test_get_model_missing(client, override_session, monkeypatch) -> None:
    async def _fake_get(_session, _code):
        return None

    monkeypatch.setattr(service, "get_model", _fake_get)
    resp = await client.get("/catalog/models/mavic-3")
    assert resp.status_code == 404
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/app && uv run pytest tests/test_catalog_router.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.modules.catalog.router'`

- [ ] **Step 3: Реализовать роутер**

Create `services/app/app/modules/catalog/router.py`:

```python
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import session_dependency
from app.modules.catalog import service
from app.modules.catalog.schemas import DroneModelOut

router = APIRouter(prefix="/catalog", tags=["catalog"])
get_session = session_dependency("catalog")


# Список моделей
@router.get("/models", response_model=list[DroneModelOut], summary="Поддерживаемые модели")
async def list_models(session: AsyncSession = Depends(get_session)):
    return await service.list_models(session)


# Модель по коду
@router.get("/models/{code}", response_model=DroneModelOut, summary="Модель по коду")
async def get_model(code: str, session: AsyncSession = Depends(get_session)):
    model = await service.get_model(session, code)
    if model is None:
        raise HTTPException(404, "Модель не найдена")
    return model
```

- [ ] **Step 4: Прописать роутер в `main.py`**

В `services/app/app/main.py`:

1. После строки `from app.modules.commands.router import router as commands_router` добавить:

```python
from app.modules.catalog.router import router as catalog_router
```

2. В список `tags_metadata` добавить (после строки про `commands`):

```python
    {"name": "catalog", "description": "Справочник поддерживаемых моделей дронов."},
```

3. После строки `app.include_router(commands_router)` добавить:

```python
app.include_router(catalog_router)
```

- [ ] **Step 5: Запустить тест — убедиться, что проходит**

Run: `cd services/app && uv run pytest tests/test_catalog_router.py -q`
Expected: PASS (3 passed)

- [ ] **Step 6: Commit**

```bash
git -C /home/v0idhrt/temp/bespilotki_zov add services/app/app/modules/catalog/router.py services/app/app/main.py services/app/tests/test_catalog_router.py
git -C /home/v0idhrt/temp/bespilotki_zov commit -m "feat(catalog): GET /catalog/models + проводка в main"
```

---

### Task 5: Провижининг БД — `init.sql` + сид в `init_db`

**Files:**
- Modify: `infra/postgres/init.sql` (схема + роль + гранты `catalog`)
- Modify: `services/app/app/modules/catalog/service.py` (`SEED_MODELS` + `seed_models`)
- Modify: `services/app/app/core/db.py` (вызов `seed_models` в `init_db`)
- Test: `services/app/tests/test_catalog_seed.py`

**Interfaces:**
- Consumes: `DroneModel` (Task 1), движок `catalog` (`core/db.py`).
- Produces: `SEED_MODELS: list[dict]` и `async seed_models(session) -> None` (идемпотентный upsert по `code`).

- [ ] **Step 1: Написать падающий тест**

Create `services/app/tests/test_catalog_seed.py`:

```python
from app.modules.catalog import service


class _FakeSession:
    def __init__(self) -> None:
        self.executed: list = []
        self.committed = False

    async def execute(self, stmt) -> None:
        self.executed.append(stmt)

    async def commit(self) -> None:
        self.committed = True


# Сид всех моделей
async def test_seed_models_inserts_all() -> None:
    session = _FakeSession()
    await service.seed_models(session)
    assert len(session.executed) == len(service.SEED_MODELS)
    assert session.committed is True


# Стартовые модели заданы
def test_seed_models_content() -> None:
    codes = {m["code"] for m in service.SEED_MODELS}
    assert codes == {"orlan-10", "zala-421", "supercam-350"}
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/app && uv run pytest tests/test_catalog_seed.py -q`
Expected: FAIL with `AttributeError: module 'app.modules.catalog.service' has no attribute 'seed_models'`

- [ ] **Step 3: Добавить сид в `catalog/service.py`**

В `services/app/app/modules/catalog/service.py` дополнить импорты и добавить в конец файла:

Заменить строку импорта `from sqlalchemy import select` на:

```python
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
```

Добавить в конец файла:

```python
SEED_MODELS: list[dict[str, str]] = [
    {"code": "orlan-10", "name": "Орлан-10"},
    {"code": "zala-421", "name": "ZALA 421"},
    {"code": "supercam-350", "name": "Суперкам-350"},
]


# Засев каталога
async def seed_models(session: AsyncSession) -> None:
    for model in SEED_MODELS:
        stmt = (
            insert(DroneModel)
            .values(code=model["code"], name=model["name"], active=True)
            .on_conflict_do_nothing(index_elements=["code"])
        )
        await session.execute(stmt)
    await session.commit()
```

- [ ] **Step 4: Вызвать сид в `init_db` (`core/db.py`)**

В `services/app/app/core/db.py` в функции `init_db`, после цикла `for module, (_role, _password, schema) in MODULE_DB.items(): ...` (создающего таблицы), добавить засев каталога:

```python
    from app.modules.catalog.service import seed_models

    async with _sessionmakers["catalog"]() as session:
        await seed_models(session)
```

- [ ] **Step 5: Дополнить `infra/postgres/init.sql`**

1. В блок «Схемы» добавить (после `CREATE SCHEMA IF NOT EXISTS commands;`):

```sql
CREATE SCHEMA IF NOT EXISTS catalog;
```

2. В DO-блок ролей добавить (после блока `commands_role`, перед `END$$;`):

```sql
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'catalog_role') THEN
    CREATE ROLE catalog_role      LOGIN PASSWORD 'catalog';
  END IF;
```

3. В конец секции грантов добавить:

```sql
-- catalog
GRANT USAGE, CREATE ON SCHEMA catalog TO catalog_role;
ALTER ROLE catalog_role SET search_path = catalog;
ALTER DEFAULT PRIVILEGES IN SCHEMA catalog GRANT ALL ON TABLES TO catalog_role;
```

- [ ] **Step 6: Запустить тест — убедиться, что проходит**

Run: `cd services/app && uv run pytest tests/test_catalog_seed.py -q`
Expected: PASS (2 passed)

- [ ] **Step 7: Commit**

```bash
git -C /home/v0idhrt/temp/bespilotki_zov add services/app/app/modules/catalog/service.py services/app/app/core/db.py infra/postgres/init.sql services/app/tests/test_catalog_seed.py
git -C /home/v0idhrt/temp/bespilotki_zov commit -m "feat(catalog): схема/роль/гранты + идемпотентный сид моделей"
```

---

### Task 6: Интеграция в `fleet` — проверка модели при регистрации

**Files:**
- Modify: `services/app/app/modules/fleet/models.py` (`Aircraft.model`)
- Modify: `services/app/app/modules/fleet/schemas.py` (`AircraftIn`/`AircraftOut` += `model`)
- Modify: `services/app/app/modules/fleet/service.py` (`UnsupportedModel` + `register` через две сессии)
- Modify: `services/app/app/modules/fleet/router.py` (две сессии + 422)
- Test: `services/app/tests/test_fleet_service.py`
- Test: `services/app/tests/test_fleet_router.py`

**Interfaces:**
- Consumes: `catalog.service.is_supported` (Task 3), `session_dependency` (`app.core.db`).
- Produces: `Aircraft.model: str`; `AircraftIn.model: str`, `AircraftOut.model: str`; `UnsupportedModel(Exception)`; `async register(fleet_session, catalog_session, payload) -> Aircraft`; `get_catalog_session` в роутере.

- [ ] **Step 1: Написать падающие тесты**

Create `services/app/tests/test_fleet_service.py`:

```python
import pytest

from app.modules.fleet import service
from app.modules.fleet.models import Aircraft
from app.modules.fleet.schemas import AircraftIn


class _FakeSession:
    def __init__(self) -> None:
        self.added: list = []
        self.committed = False

    def add(self, obj) -> None:
        self.added.append(obj)

    async def commit(self) -> None:
        self.committed = True

    async def refresh(self, _obj) -> None:
        return None


# Поддерживаемая модель → борт создан
async def test_register_supported_model(monkeypatch) -> None:
    async def _supported(_session, _code):
        return True

    monkeypatch.setattr(service.catalog_service, "is_supported", _supported)
    fleet_session = _FakeSession()
    aircraft = await service.register(
        fleet_session, object(), AircraftIn(name="Борт-1", model="orlan-10")
    )
    assert isinstance(aircraft, Aircraft)
    assert aircraft.model == "orlan-10"
    assert aircraft.name == "Борт-1"
    assert fleet_session.added == [aircraft]
    assert fleet_session.committed is True


# Неподдерживаемая модель → отказ, нет записи
async def test_register_unsupported_model(monkeypatch) -> None:
    async def _unsupported(_session, _code):
        return False

    monkeypatch.setattr(service.catalog_service, "is_supported", _unsupported)
    fleet_session = _FakeSession()
    with pytest.raises(service.UnsupportedModel):
        await service.register(fleet_session, object(), AircraftIn(name="Борт-2", model="mavic-3"))
    assert fleet_session.added == []
    assert fleet_session.committed is False
```

Create `services/app/tests/test_fleet_router.py`:

```python
import pytest

from app.main import app
from app.modules.fleet import service
from app.modules.fleet.router import get_catalog_session, get_session


@pytest.fixture
def override_sessions():
    async def _dep():
        yield object()

    app.dependency_overrides[get_session] = _dep
    app.dependency_overrides[get_catalog_session] = _dep
    yield
    app.dependency_overrides.pop(get_session, None)
    app.dependency_overrides.pop(get_catalog_session, None)


# Неподдерживаемая модель → 422
async def test_register_unsupported_model_422(client, override_sessions, monkeypatch) -> None:
    async def _unsupported(_session, _code):
        return False

    monkeypatch.setattr(service.catalog_service, "is_supported", _unsupported)
    resp = await client.post("/fleet/aircraft", json={"name": "Борт-2", "model": "mavic-3"})
    assert resp.status_code == 422
```

- [ ] **Step 2: Запустить тесты — убедиться, что падают**

Run: `cd services/app && uv run pytest tests/test_fleet_service.py tests/test_fleet_router.py -q`
Expected: FAIL (нет `service.catalog_service` / `UnsupportedModel` / поля `model` / `get_catalog_session`)

- [ ] **Step 3: Добавить поле `model` в `fleet/models.py`**

В `services/app/app/modules/fleet/models.py` в класс `Aircraft` добавить поле `model` (после `name`):

```python
    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    model: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, default="idle")
```

- [ ] **Step 4: Добавить `model` в `fleet/schemas.py`**

В `services/app/app/modules/fleet/schemas.py`:

В `AircraftIn` добавить поле:

```python
class AircraftIn(BaseModel):
    """ВХОД: РЕГИСТРАЦИЯ АППАРАТА"""

    name: str
    model: str
```

В `AircraftOut` добавить поле `model` (после `name`):

```python
    id: str
    name: str
    model: str
    status: str
    nav_source: str
    last_seen: datetime
```

- [ ] **Step 5: Обновить `fleet/service.py`**

Заменить начало `services/app/app/modules/fleet/service.py` (импорты + `register`):

```python
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.metrics import aircraft_online
from app.modules.catalog import service as catalog_service
from app.modules.fleet.models import Aircraft
from app.modules.fleet.schemas import AircraftIn, AircraftStatusIn


class UnsupportedModel(Exception):
    """МОДЕЛЬ НЕ ПОДДЕРЖИВАЕТСЯ"""


# Пример использования
# raise UnsupportedModel("mavic-3")


# Регистрация аппарата
async def register(
    session: AsyncSession, catalog_session: AsyncSession, payload: AircraftIn
) -> Aircraft:
    if not await catalog_service.is_supported(catalog_session, payload.model):
        raise UnsupportedModel(payload.model)
    aircraft = Aircraft(id=f"uav-{uuid.uuid4().hex[:6]}", name=payload.name, model=payload.model)
    session.add(aircraft)
    await session.commit()
    await session.refresh(aircraft)
    return aircraft
```

Остальные функции (`list_all`, `get`, `set_status`) не трогать.

- [ ] **Step 6: Обновить `fleet/router.py`**

В `services/app/app/modules/fleet/router.py`:

1. Заменить импорты/инициализацию сессий и добавить `HTTPException` (если его нет — он уже импортирован):

```python
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import session_dependency
from app.modules.fleet import service
from app.modules.fleet.schemas import AircraftIn, AircraftOut, AircraftStatusIn

router = APIRouter(prefix="/fleet", tags=["fleet"])
get_session = session_dependency("fleet")
get_catalog_session = session_dependency("catalog")
```

2. Заменить эндпоинт `register_aircraft`:

```python
# Регистрация аппарата
@router.post("/aircraft", response_model=AircraftOut, summary="Зарегистрировать аппарат")
async def register_aircraft(
    payload: AircraftIn,
    session: AsyncSession = Depends(get_session),
    catalog_session: AsyncSession = Depends(get_catalog_session),
):
    try:
        return await service.register(session, catalog_session, payload)
    except service.UnsupportedModel as exc:
        raise HTTPException(422, f"модель не поддерживается: {exc}")
```

Остальные эндпоинты не трогать.

- [ ] **Step 7: Запустить тесты — убедиться, что проходят**

Run: `cd services/app && uv run pytest tests/test_fleet_service.py tests/test_fleet_router.py -q`
Expected: PASS (3 passed)

- [ ] **Step 8: Прогнать весь набор app — без регрессий**

Run: `cd services/app && uv run pytest -q`
Expected: PASS (все зелёные/скип; новых падений нет)

- [ ] **Step 9: Commit**

```bash
git -C /home/v0idhrt/temp/bespilotki_zov add services/app/app/modules/fleet/models.py services/app/app/modules/fleet/schemas.py services/app/app/modules/fleet/service.py services/app/app/modules/fleet/router.py services/app/tests/test_fleet_service.py services/app/tests/test_fleet_router.py
git -C /home/v0idhrt/temp/bespilotki_zov commit -m "feat(fleet): проверка модели по каталогу при регистрации (422)"
```

---

### Task 7: `catalog/CLAUDE.md` — бриф модуля

**Files:**
- Create: `services/app/app/modules/catalog/CLAUDE.md`

**Interfaces:**
- Consumes: ничего (документация).
- Produces: бриф модуля.

- [ ] **Step 1: Создать `services/app/app/modules/catalog/CLAUDE.md`**

Create `services/app/app/modules/catalog/CLAUDE.md`:

```markdown
# CLAUDE.md — модуль catalog (что здесь происходит)

**Назначение.** Справочник **поддерживаемых моделей дронов** (allowlist). Модель — ярлык
(`code`/`name`/`active`); все модели по MAVLink одинаковы. Список нужен, чтобы `fleet`
отклонял регистрацию борта с неразрешённой моделью.

**Схема/роль.** Своя схема `catalog`, роль `catalog_role` (schema-per-module, ролевая
изоляция). `MODULE_DB["catalog"]` — в `core/db.py`.

**Наполнение — сид + только чтение.** Стартовый список моделей засевается в `init_db`
приложения (`service.seed_models`, идемпотентно `ON CONFLICT DO NOTHING`). REST — только
`GET /catalog/models` и `GET /catalog/models/{code}`. Новая поддерживаемая модель =
правка `SEED_MODELS` + редеплой (CRUD каталога намеренно вне scope).

**Интеграция с fleet.** `fleet.register` инъектит сессию `catalog` и зовёт
`service.is_supported(catalog_session, code)` под `catalog_role`; вставка борта — под
`fleet_role`. Неподдерживаемая/неактивная модель → `fleet.UnsupportedModel` → HTTP 422.
Кросс-схемных FK нет — изоляция держится.

**Файлы.** `models.py` (`DroneModel`), `schemas.py` (`DroneModelOut`), `service.py`
(`list_models`/`get_model`/`is_supported`/`seed_models` + `SEED_MODELS`), `router.py`
(GET-эндпоинты).

**Стиль.** Комментарии — по корневому `CLAUDE.md`.
```

- [ ] **Step 2: Commit**

```bash
git -C /home/v0idhrt/temp/bespilotki_zov add services/app/app/modules/catalog/CLAUDE.md
git -C /home/v0idhrt/temp/bespilotki_zov commit -m "docs(catalog): CLAUDE.md модуля"
```

---

## Self-Review

**1. Spec coverage:**
- Модуль `catalog` со схемой/ролью → Task 1 (`models.py` + `MODULE_DB`) + Task 5 (`init.sql`). ✓
- `DroneModel` (`code`/`name`/`active`) → Task 1. ✓
- `DroneModelOut` → Task 2. ✓
- `list_models`/`get_model`/`is_supported` → Task 3. ✓
- GET `/catalog/models`, GET `/catalog/models/{code}` (404) → Task 4. ✓
- Сид + только чтение (сид в `init_db`, идемпотентный) → Task 5. ✓
- Схема/роль/гранты `catalog` в `init.sql` → Task 5. ✓
- `Aircraft.model`, `AircraftIn`/`AircraftOut` += `model` → Task 6. ✓
- Проверка через `catalog`-сессию (вариант A, изоляция) → Task 6 (`register` 2 сессии, роутер 2 Depends). ✓
- `UnsupportedModel` → 422 → Task 6. ✓
- Документация модуля → Task 7. ✓
- Тесты без живой БД (фейк-сессии) → все задачи. ✓
- Существующие тесты зелёные (`AircraftIn` не конструируется в тестах; `test_fleet_list` — GET) → Task 6 Step 8. ✓
- Вне scope (CRUD каталога, ярлыки в мосте) — задач нет. ✓

**2. Placeholder scan:** код приведён полностью в каждом шаге; плейсхолдеров нет. Чисто.

**3. Type consistency:**
- `DroneModel(code, name, active)` — Task 1 (опр.) → Task 3/5 (использование), Task 2 (`DroneModelOut` те же поля). ✓
- `MODULE_DB["catalog"] = ("catalog_role", "catalog", "catalog")` — Task 1 (опр.) → Task 4 (`session_dependency("catalog")`), Task 6 (`get_catalog_session`). ✓
- `is_supported(session, code) -> bool` — Task 3 (опр.) → Task 6 (`catalog_service.is_supported`). ✓
- `seed_models(session)` + `SEED_MODELS` — Task 5 (опр.) → Task 5 (`init_db` вызов). ✓
- `register(session, catalog_session, payload)` — Task 6 (опр.) → Task 6 роутер (вызов с 2 сессиями). ✓
- `UnsupportedModel` — Task 6 (опр. в `service`) → Task 6 роутер (`service.UnsupportedModel` → 422). ✓
- `get_session`/`get_catalog_session` — Task 4/6 (опр.) → тесты (`dependency_overrides`). ✓
```
