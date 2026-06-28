# Catalog: справочные поля DroneModel — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Дополнить справочник `catalog` описательными полями модели дрона (description, modules, manufacturer, range_km, payload_kg), оставив каталог read-only.

**Architecture:** Расширяем ORM-модель `DroneModel` и выходную схему `DroneModelOut` пятью опциональными полями. Сид `SEED_MODELS` обогащается описаниями и переводится с `ON CONFLICT DO NOTHING` на `DO UPDATE` (каталог read-only, единственный писатель — сид). Роутер/`fleet`/`init.sql`/роли не меняются.

**Tech Stack:** Python 3.11, FastAPI, SQLAlchemy (async, asyncpg), Pydantic v2, Postgres, pytest (`asyncio_mode=auto`).

## Global Constraints

- Стиль СТРОГО по корневому `CLAUDE.md`: над каждой функцией/методом — комментарий 1–3 слова по-русски; в каждом классе — ОДИН UPPERCASE-докстринг 3–5 слов по-русски; в конце каждого класса — пример использования (строка-комментарий допустима); type hints обязательны; никаких иных комментариев.
- Тесты гоняются: `cd services/app && uv run pytest -q` (`pythonpath=["."]`, `asyncio_mode="auto"` → async-тесты пишутся как голый `async def test_...` без декоратора; фейк-сессии НЕ требуют живой БД).
- REST остаётся только GET — входных/CRUD-схем не добавлять.
- `modules` — нативный Postgres `ARRAY(String)` (`TEXT[]`), список строк; не JSON.
- Сид — `ON CONFLICT (code) DO UPDATE` (upsert по `code`).
- Стартовые коды моделей неизменны: `orlan-10`, `zala-421`, `supercam-350`.
- git рабочий каталог — `/home/v0idhrt/temp/bespilotki_zov`. Для git использовать `git -C /home/v0idhrt/temp/bespilotki_zov ...` либо `(cd services/app && ...)`.

---

### Task 1: `DroneModel` += справочные колонки

**Files:**
- Modify: `services/app/app/modules/catalog/models.py`
- Test: `services/app/tests/test_catalog_models.py`

**Interfaces:**
- Produces: `DroneModel` с колонками `code`/`name`/`active`/`description`/`modules`/`manufacturer`/`range_km`/`payload_kg`. `modules` — `ARRAY(String)`, not null, server_default `"{}"`, default `list`. `description`/`manufacturer`/`range_km`/`payload_kg` — nullable.

- [ ] **Step 1: Обновить падающий тест**

В `services/app/tests/test_catalog_models.py` заменить тело `test_drone_model_table` (множество колонок) на расширенное:

```python
# Схема таблицы
def test_drone_model_table() -> None:
    assert DroneModel.__table__.schema == "catalog"
    assert DroneModel.__tablename__ == "drone_model"
    cols = set(DroneModel.__table__.columns.keys())
    assert cols == {
        "code",
        "name",
        "active",
        "description",
        "modules",
        "manufacturer",
        "range_km",
        "payload_kg",
    }
    assert list(DroneModel.__table__.primary_key.columns.keys()) == ["code"]
    assert DroneModel.__table__.c.description.nullable is True
    assert DroneModel.__table__.c.modules.nullable is False
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/app && uv run pytest tests/test_catalog_models.py -q`
Expected: FAIL — `AssertionError` (множество колонок не совпадает).

- [ ] **Step 3: Расширить модель**

Заменить `services/app/app/modules/catalog/models.py` целиком:

```python
from sqlalchemy import ARRAY, Boolean, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class DroneModel(Base):
    """СПРАВОЧНИК МОДЕЛЕЙ ДРОНОВ"""

    __tablename__ = "drone_model"
    __table_args__ = {"schema": "catalog"}

    code: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    modules: Mapped[list[str]] = mapped_column(
        ARRAY(String), nullable=False, server_default="{}", default=list
    )
    manufacturer: Mapped[str | None] = mapped_column(String, nullable=True)
    range_km: Mapped[int | None] = mapped_column(Integer, nullable=True)
    payload_kg: Mapped[float | None] = mapped_column(Float, nullable=True)


# Пример использования
# model = DroneModel(code="orlan-10", name="Орлан-10", modules=["GNSS"])
```

- [ ] **Step 4: Запустить тест — убедиться, что проходит**

Run: `cd services/app && uv run pytest tests/test_catalog_models.py -q`
Expected: PASS (2 passed).

- [ ] **Step 5: Commit**

```bash
git -C /home/v0idhrt/temp/bespilotki_zov add services/app/app/modules/catalog/models.py services/app/tests/test_catalog_models.py
git -C /home/v0idhrt/temp/bespilotki_zov commit -m "feat(catalog): справочные поля DroneModel"
```

---

### Task 2: `DroneModelOut` += справочные поля

**Files:**
- Modify: `services/app/app/modules/catalog/schemas.py`
- Test: `services/app/tests/test_catalog_schemas.py`

**Interfaces:**
- Consumes: `DroneModel` (Task 1).
- Produces: `DroneModelOut` с полями `code: str`, `name: str`, `active: bool`, `description: str | None`, `modules: list[str]`, `manufacturer: str | None`, `range_km: int | None`, `payload_kg: float | None` (`from_attributes=True`).

- [ ] **Step 1: Обновить падающий тест**

Заменить `services/app/tests/test_catalog_schemas.py` целиком:

```python
from app.modules.catalog.schemas import DroneModelOut


# Запись из ORM-объекта
def test_drone_model_out_from_attributes() -> None:
    class _Row:
        code = "orlan-10"
        name = "Орлан-10"
        active = True
        description = "Разведывательный БПЛА."
        modules = ["GNSS", "камера EO/IR"]
        manufacturer = "СТЦ"
        range_km = 120
        payload_kg = 5.0

    out = DroneModelOut.model_validate(_Row())
    assert out.code == "orlan-10"
    assert out.name == "Орлан-10"
    assert out.active is True
    assert out.description == "Разведывательный БПЛА."
    assert out.modules == ["GNSS", "камера EO/IR"]
    assert out.manufacturer == "СТЦ"
    assert out.range_km == 120
    assert out.payload_kg == 5.0


# Необязательные поля по умолчанию
def test_drone_model_out_defaults() -> None:
    class _Row:
        code = "zala-421"
        name = "ZALA 421"
        active = True
        description = None
        modules = []
        manufacturer = None
        range_km = None
        payload_kg = None

    out = DroneModelOut.model_validate(_Row())
    assert out.description is None
    assert out.modules == []
    assert out.range_km is None
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/app && uv run pytest tests/test_catalog_schemas.py -q`
Expected: FAIL — `AttributeError`/`ValidationError` (полей нет в схеме).

- [ ] **Step 3: Расширить схему**

Заменить `services/app/app/modules/catalog/schemas.py` целиком:

```python
from pydantic import BaseModel, ConfigDict


class DroneModelOut(BaseModel):
    """ВЫХОД: МОДЕЛЬ ДРОНА"""

    model_config = ConfigDict(from_attributes=True)

    code: str
    name: str
    active: bool
    description: str | None = None
    modules: list[str] = []
    manufacturer: str | None = None
    range_km: int | None = None
    payload_kg: float | None = None


# Пример использования
# out = DroneModelOut.model_validate(drone_model)
```

- [ ] **Step 4: Запустить тест — убедиться, что проходит**

Run: `cd services/app && uv run pytest tests/test_catalog_schemas.py -q`
Expected: PASS (2 passed).

- [ ] **Step 5: Commit**

```bash
git -C /home/v0idhrt/temp/bespilotki_zov add services/app/app/modules/catalog/schemas.py services/app/tests/test_catalog_schemas.py
git -C /home/v0idhrt/temp/bespilotki_zov commit -m "feat(catalog): справочные поля DroneModelOut"
```

---

### Task 3: Обогащение `SEED_MODELS` + сид через `DO UPDATE`

**Files:**
- Modify: `services/app/app/modules/catalog/service.py`
- Test: `services/app/tests/test_catalog_seed.py`

**Interfaces:**
- Consumes: `DroneModel` (Task 1).
- Produces: `SEED_MODELS: list[dict]` (каждый элемент содержит `code`/`name`/`description`/`modules`/`manufacturer`/`range_km`/`payload_kg`); `seed_models(session)` — upsert по `code` (`on_conflict_do_update`).

- [ ] **Step 1: Обновить падающие тесты**

Заменить `services/app/tests/test_catalog_seed.py` целиком:

```python
from sqlalchemy.dialects import postgresql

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


# Справочные поля заданы
def test_seed_models_have_details() -> None:
    by_code = {m["code"]: m for m in service.SEED_MODELS}
    for code in ("orlan-10", "zala-421", "supercam-350"):
        model = by_code[code]
        assert model["description"]
        assert isinstance(model["modules"], list) and model["modules"]
        assert model["manufacturer"]


# Сид использует upsert
async def test_seed_models_uses_upsert() -> None:
    session = _FakeSession()
    await service.seed_models(session)
    compiled = str(session.executed[0].compile(dialect=postgresql.dialect()))
    assert "ON CONFLICT" in compiled
    assert "DO UPDATE" in compiled
```

- [ ] **Step 2: Запустить тесты — убедиться, что падают**

Run: `cd services/app && uv run pytest tests/test_catalog_seed.py -q`
Expected: FAIL — `KeyError: 'description'` (в `test_seed_models_have_details`) и `AssertionError` (нет `DO UPDATE` в `test_seed_models_uses_upsert`).

- [ ] **Step 3: Обогатить сид и перевести на upsert**

Заменить `services/app/app/modules/catalog/service.py` целиком:

```python
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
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


SEED_MODELS: list[dict] = [
    {
        "code": "orlan-10",
        "name": "Орлан-10",
        "description": "Российский разведывательный БПЛА средней дальности.",
        "modules": ["GNSS", "камера EO/IR", "ретранслятор"],
        "manufacturer": "СТЦ",
        "range_km": 120,
        "payload_kg": 5.0,
    },
    {
        "code": "zala-421",
        "name": "ZALA 421",
        "description": "Беспилотник вертикального обзора для разведки и мониторинга.",
        "modules": ["GNSS", "фотокамера", "видеокамера"],
        "manufacturer": "ZALA AERO",
        "range_km": 50,
        "payload_kg": 3.0,
    },
    {
        "code": "supercam-350",
        "name": "Суперкам-350",
        "description": "Беспилотный комплекс аэрофотосъёмки и наблюдения.",
        "modules": ["GNSS", "фотокамера", "тепловизор"],
        "manufacturer": "Финко",
        "range_km": 240,
        "payload_kg": 4.0,
    },
]


# Засев каталога
async def seed_models(session: AsyncSession) -> None:
    for model in SEED_MODELS:
        stmt = insert(DroneModel).values(active=True, **model)
        stmt = stmt.on_conflict_do_update(
            index_elements=["code"],
            set_={
                "name": stmt.excluded.name,
                "active": stmt.excluded.active,
                "description": stmt.excluded.description,
                "modules": stmt.excluded.modules,
                "manufacturer": stmt.excluded.manufacturer,
                "range_km": stmt.excluded.range_km,
                "payload_kg": stmt.excluded.payload_kg,
            },
        )
        await session.execute(stmt)
    await session.commit()
```

- [ ] **Step 4: Запустить тесты — убедиться, что проходят**

Run: `cd services/app && uv run pytest tests/test_catalog_seed.py -q`
Expected: PASS (4 passed).

- [ ] **Step 5: Прогнать весь набор app — без регрессий**

Run: `cd services/app && uv run pytest -q`
Expected: PASS (все зелёные/скип; новых падений нет).

- [ ] **Step 6: Commit**

```bash
git -C /home/v0idhrt/temp/bespilotki_zov add services/app/app/modules/catalog/service.py services/app/tests/test_catalog_seed.py
git -C /home/v0idhrt/temp/bespilotki_zov commit -m "feat(catalog): обогащение SEED_MODELS + upsert сида"
```

---

### Task 4: Актуализация `catalog/CLAUDE.md`

**Files:**
- Modify: `services/app/app/modules/catalog/CLAUDE.md`

**Interfaces:**
- Consumes: ничего (документация).
- Produces: актуальный бриф модуля (новые поля + поведение сида).

- [ ] **Step 1: Обновить бриф**

В `services/app/app/modules/catalog/CLAUDE.md`:

1. В абзаце **«Назначение»** после первого предложения добавить:

```markdown
Помимо allowlist, модель несёт справочные поля для оператора: `description`,
`modules` (`TEXT[]`), `manufacturer`, `range_km`, `payload_kg` — чисто информационные,
на поведение системы не влияют.
```

2. Абзац **«Наполнение — сид + только чтение»** — заменить фразу про идемпотентность на upsert:

Было: `(service.seed_models, идемпотентно ON CONFLICT DO NOTHING)`
Стало: `(service.seed_models, upsert ON CONFLICT (code) DO UPDATE — каталог read-only, единственный писатель сид)`

3. В абзаце **«Файлы»** оставить список как есть (имена функций не изменились).

- [ ] **Step 2: Commit**

```bash
git -C /home/v0idhrt/temp/bespilotki_zov add services/app/app/modules/catalog/CLAUDE.md
git -C /home/v0idhrt/temp/bespilotki_zov commit -m "docs(catalog): актуализация брифа под справочные поля"
```

---

## Self-Review

**1. Spec coverage:**
- 5 новых колонок `DroneModel` (`description`/`modules`/`manufacturer`/`range_km`/`payload_kg`) → Task 1. ✓
- `modules` = `ARRAY(String)`, nullable=False, server_default `"{}"` → Task 1. ✓
- `DroneModelOut` += те же поля → Task 2. ✓
- REST только GET, входных схем нет → роутер не трогаем (нет задачи изменения router.py). ✓
- `SEED_MODELS` обогащён для 3 моделей → Task 3. ✓
- Сид `DO NOTHING` → `DO UPDATE` → Task 3. ✓
- `list_models`/`get_model`/`is_supported` без изменений → Task 3 (приведены как есть). ✓
- `fleet`/`init.sql`/`core/db.py` не трогаем → задач нет. ✓
- Тесты без живой БД (фейк-сессии, compile для проверки upsert) → Task 1/2/3. ✓
- Регрессия всего набора → Task 3 Step 5. ✓
- Документация модуля → Task 4. ✓

**2. Placeholder scan:** весь код приведён полностью; плейсхолдеров нет. Чисто.

**3. Type consistency:**
- `DroneModel(... modules: list[str], ...)` — Task 1 (опр.) → Task 2 (`DroneModelOut.modules: list[str]`), Task 3 (`SEED_MODELS[*]["modules"]: list`). ✓
- `SEED_MODELS: list[dict]` с ключами `code/name/description/modules/manufacturer/range_km/payload_kg` — Task 3 (опр.) → `seed_models` (`.values(active=True, **model)` + `set_` по тем же полям). ✓
- `seed_models(session)` сигнатура не изменилась — `init_db` (вызов в `core/db.py`) не требует правок. ✓
- `on_conflict_do_update(index_elements=["code"], set_={...})` — поля `set_` ⊆ колонок `DroneModel` (Task 1). ✓
