# Модуль `audit` — аудиторский журнал: план реализации

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Новый модуль `audit` ведёт журнал действий операторов и капитанов над беспилотниками и отдаёт его на просмотр по иерархии видимости (орг → весь контур, капитан → операторы своей команды).

**Architecture:** Schema-per-module + ролевая изоляция: своя схема `audit`, роль `audit_role`, отдельный коннект. Push-модель: точки действий (`org`, `commands`) синхронно зовут `audit.service.record(...)` после коммита бизнес-действия; запись best-effort (не роняет действие). Чтение — `GET /audit` со скоупом по роли смотрящего. Чужие схемы `audit` не читает — всё для отображения денормализовано в событие.

**Tech Stack:** Python 3.11, FastAPI, SQLAlchemy 2 (async, asyncpg), Pydantic v2, Alembic (per-module), Prometheus client, pytest/pytest-asyncio.

## Global Constraints

- Python 3.11, type hints обязательны; стиль PEP 8 + `ruff`.
- Комментарии строго по `CLAUDE.md`: над каждой функцией/методом — 1–3 слова по-русски; внутри класса — один UPPERCASE-docstring 3–5 слов; в конце класса — пример использования. Других комментариев нет.
- Schema-per-module: модуль `audit` работает только со схемой `audit` ролью `audit_role`; cross-schema FK нет; связь с другими модулями — по строковым ID.
- Тесты идут рядом в `services/app/tests/`, имена `test_audit_*.py`; DB-зависимые используют фикстуру `postgres_up`.
- Все команды выполняются из `services/app/` (там `pyproject.toml`, `uv`, `alembic.ini`). Запуск тестов: `cd services/app && uv run pytest ...`.
- Денормализация: событие самодостаточно (`org_id`, `team_id`, `actor_role`, `actor_id`, `actor_name`).
- Best-effort эмиссия: `record(...)` никогда не бросает исключение наружу.

---

### Task 1: Провижининг схемы/роли + регистрация модуля + `session_scope`

Заводим схему `audit`, роль `audit_role`, гранты; регистрируем модуль в `MODULE_DB`; добавляем публичный хелпер `session_scope` для внутренней (не-DI) записи аудита. Применяем SQL к живой БД (init.sql катится только на чистом томе).

**Files:**
- Modify: `services/app/app/core/db.py` (`MODULE_DB`, добавить `session_scope`)
- Modify: `infra/postgres/init.sql` (схема + роль + гранты `audit`)
- Test: `services/app/tests/test_audit_wiring.py` (создать)
- Test: `services/app/tests/test_audit_isolation.py` (создать)

**Interfaces:**
- Produces: `MODULE_DB["audit"] == ("audit_role", "audit", "audit")`
- Produces: `session_scope(module: str) -> AsyncContextManager[AsyncSession]` в `app.core.db`

- [ ] **Step 1: Тест регистрации и изоляции (падающий)**

`services/app/tests/test_audit_wiring.py`:
```python
from app.core.db import MODULE_DB


# Модуль audit заведён
def test_audit_module_registered() -> None:
    assert MODULE_DB["audit"] == ("audit_role", "audit", "audit")
```

`services/app/tests/test_audit_isolation.py`:
```python
import pytest
from sqlalchemy import text

from app.core.db import _sessionmakers


# Изоляция org
@pytest.mark.asyncio
async def test_audit_role_cannot_read_org(postgres_up) -> None:
    async with _sessionmakers["audit"]() as session:
        with pytest.raises(Exception):
            await session.execute(text("SELECT * FROM org.personnel"))
```

- [ ] **Step 2: Запустить — упадёт**

Run: `cd services/app && uv run pytest tests/test_audit_wiring.py -v`
Expected: FAIL — `KeyError: 'audit'`.

- [ ] **Step 3: Зарегистрировать модуль и добавить `session_scope` в `core/db.py`**

В `MODULE_DB` добавить строку:
```python
    "org": ("org_role", "org", "org"),
    "audit": ("audit_role", "audit", "audit"),
}
```

Вверху файла к импортам добавить `asynccontextmanager`:
```python
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager
```

После `session_dependency` добавить:
```python
# Внутренняя сессия
@asynccontextmanager
async def session_scope(module: str) -> AsyncIterator[AsyncSession]:
    async with _sessionmakers[module]() as session:
        yield session
```

- [ ] **Step 4: Добавить схему/роль/гранты в `infra/postgres/init.sql`**

В блок схем:
```sql
CREATE SCHEMA IF NOT EXISTS org;
CREATE SCHEMA IF NOT EXISTS audit;
```

В `DO $$ ... END$$;` (роли) перед `END$$;`:
```sql
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'audit_role') THEN
    CREATE ROLE audit_role        LOGIN PASSWORD 'audit';
  END IF;
```

В конец файла (гранты):
```sql
-- audit
GRANT USAGE, CREATE ON SCHEMA audit TO audit_role;
ALTER ROLE audit_role SET search_path = audit;
ALTER DEFAULT PRIVILEGES IN SCHEMA audit GRANT ALL ON TABLES TO audit_role;
```

- [ ] **Step 5: Применить SQL к работающей БД (idempotent)**

Run: `docker exec -i postgres psql -U bespilotki -d bespilotki < infra/postgres/init.sql`
Expected: команды проходят (`CREATE SCHEMA`/`CREATE ROLE` для audit, остальное — без эффекта). Проверка роли:
`docker exec postgres psql -U bespilotki -d bespilotki -c "\du audit_role"` → роль есть.

- [ ] **Step 6: Запустить тесты — пройдут**

Run: `cd services/app && uv run pytest tests/test_audit_wiring.py tests/test_audit_isolation.py -v`
Expected: PASS (isolation скипнется, если postgres недоступен).

- [ ] **Step 7: Commit**

```bash
git add services/app/app/core/db.py infra/postgres/init.sql services/app/tests/test_audit_wiring.py services/app/tests/test_audit_isolation.py
git commit -m "feat(audit): схема/роль audit, регистрация модуля, session_scope"
```

---

### Task 2: Модель `AuditEvent` + миграция

ORM-модель события и Alembic-миграция; подключение модуля к alembic-обвязке и тесту миграций.

**Files:**
- Create: `services/app/app/modules/audit/__init__.py` (пустой)
- Create: `services/app/app/modules/audit/models.py`
- Create: `services/app/alembic/versions/audit/0001_init_audit_event.py`
- Modify: `services/app/alembic.ini` (секция `[audit]`)
- Modify: `services/app/alembic/env.py` (импорт моделей audit)
- Modify: `services/app/tests/test_migrations.py` (`MODULES`)
- Test: `services/app/tests/test_audit_models.py` (создать)

**Interfaces:**
- Produces: `app.modules.audit.models.AuditEvent` — таблица `audit.audit_event`, PK `id`, колонки `id, org_id, team_id, actor_role, actor_id, actor_name, action, target_type, target_id, meta, created_at`.

- [ ] **Step 1: Тест модели (падающий)**

`services/app/tests/test_audit_models.py`:
```python
from app.modules.audit.models import AuditEvent


# Схема таблицы
def test_audit_event_table() -> None:
    assert AuditEvent.__table__.schema == "audit"
    assert AuditEvent.__tablename__ == "audit_event"
    cols = set(AuditEvent.__table__.columns.keys())
    assert cols == {
        "id", "org_id", "team_id", "actor_role", "actor_id", "actor_name",
        "action", "target_type", "target_id", "meta", "created_at",
    }
    assert list(AuditEvent.__table__.primary_key.columns.keys()) == ["id"]
```

- [ ] **Step 2: Запустить — упадёт**

Run: `cd services/app && uv run pytest tests/test_audit_models.py -v`
Expected: FAIL — `ModuleNotFoundError: app.modules.audit`.

- [ ] **Step 3: Создать пакет и модель**

`services/app/app/modules/audit/__init__.py` — пустой файл.

`services/app/app/modules/audit/models.py`:
```python
from datetime import datetime

from sqlalchemy import DateTime, Index, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class AuditEvent(Base):
    """ЖУРНАЛ ДЕЙСТВИЙ ПЕРСОНАЛА"""

    __tablename__ = "audit_event"
    __table_args__ = (
        Index("ix_audit_event_org_created", "org_id", "created_at"),
        Index("ix_audit_event_team_created", "team_id", "created_at"),
        {"schema": "audit"},
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    org_id: Mapped[str] = mapped_column(String, nullable=False)
    team_id: Mapped[str | None] = mapped_column(String, nullable=True)
    actor_role: Mapped[str] = mapped_column(String, nullable=False)
    actor_id: Mapped[str] = mapped_column(String, nullable=False)
    actor_name: Mapped[str] = mapped_column(String, nullable=False)
    action: Mapped[str] = mapped_column(String, nullable=False)
    target_type: Mapped[str] = mapped_column(String, nullable=False)
    target_id: Mapped[str] = mapped_column(String, nullable=False)
    meta: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# Пример использования
# evt = AuditEvent(id="evt-ab12cd34", org_id="org-mchs", team_id="team-1",
#                  actor_role="operator", actor_id="per-2", actor_name="Иванов",
#                  action="drone.claim", target_type="drone", target_id="orlan-10-aa11bb")
```

- [ ] **Step 4: Запустить тест модели — пройдёт**

Run: `cd services/app && uv run pytest tests/test_audit_models.py -v`
Expected: PASS.

- [ ] **Step 5: Подключить модуль к alembic**

`services/app/alembic.ini` — после секции `[org]`:
```ini
[audit]
version_locations = %(here)s/alembic/versions/audit
```

`services/app/alembic/env.py` — к блоку импортов моделей добавить:
```python
import app.modules.org.models  # noqa: F401
import app.modules.audit.models  # noqa: F401
```

`services/app/tests/test_migrations.py` — расширить список:
```python
MODULES = ["fleet", "routes", "commands", "catalog", "org", "audit"]
```

- [ ] **Step 6: Создать миграцию**

`services/app/alembic/versions/audit/0001_init_audit_event.py`:
```python
"""init audit_event

Revision ID: audit_0001
Revises:
Create Date: 2026-06-25 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "audit_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "audit_event",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("org_id", sa.String(), nullable=False),
        sa.Column("team_id", sa.String(), nullable=True),
        sa.Column("actor_role", sa.String(), nullable=False),
        sa.Column("actor_id", sa.String(), nullable=False),
        sa.Column("actor_name", sa.String(), nullable=False),
        sa.Column("action", sa.String(), nullable=False),
        sa.Column("target_type", sa.String(), nullable=False),
        sa.Column("target_id", sa.String(), nullable=False),
        sa.Column("meta", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="audit",
    )
    op.create_index("ix_audit_event_org_created", "audit_event", ["org_id", "created_at"], schema="audit")
    op.create_index("ix_audit_event_team_created", "audit_event", ["team_id", "created_at"], schema="audit")


def downgrade() -> None:
    op.drop_index("ix_audit_event_team_created", table_name="audit_event", schema="audit")
    op.drop_index("ix_audit_event_org_created", table_name="audit_event", schema="audit")
    op.drop_table("audit_event", schema="audit")
```

- [ ] **Step 7: Прогнать миграцию и проверку соответствия модели**

Run: `cd services/app && uv run alembic -n audit upgrade head && uv run alembic -n audit check`
Expected: `upgrade` ок; `check` — `No new upgrade operations detected`.

- [ ] **Step 8: Запустить тест миграций по audit**

Run: `cd services/app && uv run pytest tests/test_migrations.py -k audit -v`
Expected: PASS (скип без postgres).

- [ ] **Step 9: Commit**

```bash
git add services/app/app/modules/audit/__init__.py services/app/app/modules/audit/models.py services/app/alembic.ini services/app/alembic/env.py services/app/alembic/versions/audit/0001_init_audit_event.py services/app/tests/test_audit_models.py services/app/tests/test_migrations.py
git commit -m "feat(audit): модель AuditEvent + миграция audit_0001"
```

---

### Task 3: Метрики + денормализация имени в `Actor`

Счётчики Prometheus для аудита; поле `actor_name` в `Actor` и его заполнение в `resolve_actor`.

**Files:**
- Modify: `services/app/app/core/metrics.py`
- Modify: `services/app/app/modules/org/deps.py` (`Actor.actor_name`)
- Modify: `services/app/app/modules/org/service.py` (`resolve_actor`)
- Test: `services/app/tests/test_audit_metrics.py` (создать)
- Test: `services/app/tests/test_org_deps.py` (дополнить)

**Interfaces:**
- Produces: `app.core.metrics.audit_events_total` (`Counter`, labels `action`, `actor_role`), `audit_emit_failures_total` (`Counter`, без labels)
- Produces: `Actor.actor_name: str | None = None`; `resolve_actor` заполняет `actor_name=person.name` для персонала, `None` для орга.

- [ ] **Step 1: Тесты (падающие)**

`services/app/tests/test_audit_metrics.py`:
```python
from app.core.metrics import audit_emit_failures_total, audit_events_total


# Метрики аудита существуют
def test_audit_metrics_exist() -> None:
    audit_events_total.labels(action="drone.claim", actor_role="operator").inc(0)
    audit_emit_failures_total.inc(0)
```

В `services/app/tests/test_org_deps.py` добавить:
```python
# Имя актора в дата-классе
def test_actor_has_name_field() -> None:
    from app.modules.org.deps import Actor

    a = Actor(role="operator", org_id="o", personnel_id="p", team_id="t", actor_name="Иванов")
    assert a.actor_name == "Иванов"
    assert Actor(role="org", org_id="o").actor_name is None
```

- [ ] **Step 2: Запустить — упадут**

Run: `cd services/app && uv run pytest tests/test_audit_metrics.py tests/test_org_deps.py -v`
Expected: FAIL — нет `audit_events_total` / нет поля `actor_name`.

- [ ] **Step 3: Добавить метрики**

`services/app/app/core/metrics.py` — в конец:
```python
audit_events_total = Counter(
    "audit_events_total",
    "Событий аудита записано",
    ["action", "actor_role"],
)
audit_emit_failures_total = Counter(
    "audit_emit_failures_total",
    "Сбоев записи аудита",
)
```

- [ ] **Step 4: Поле `actor_name` в `Actor`**

`services/app/app/modules/org/deps.py` — в `@dataclass class Actor`:
```python
    role: str
    org_id: str
    personnel_id: str | None = None
    team_id: str | None = None
    actor_name: str | None = None
```

- [ ] **Step 5: Заполнить имя в `resolve_actor`**

`services/app/app/modules/org/service.py` — финальный `return` в `resolve_actor`:
```python
    return Actor(
        role=person.role,
        org_id=person.org_id,
        personnel_id=person.id,
        team_id=team_id,
        actor_name=person.name,
    )
```

- [ ] **Step 6: Запустить тесты — пройдут**

Run: `cd services/app && uv run pytest tests/test_audit_metrics.py tests/test_org_deps.py -v`
Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add services/app/app/core/metrics.py services/app/app/modules/org/deps.py services/app/app/modules/org/service.py services/app/tests/test_audit_metrics.py services/app/tests/test_org_deps.py
git commit -m "feat(audit): метрики аудита + actor_name в Actor"
```

---

### Task 4: `audit.schemas` + `audit.service.record` (best-effort запись)

Pydantic-схема выдачи и сервис записи события (собственная `audit_role`-сессия, best-effort).

**Files:**
- Create: `services/app/app/modules/audit/schemas.py`
- Create: `services/app/app/modules/audit/service.py`
- Test: `services/app/tests/test_audit_service_record.py` (создать)

**Interfaces:**
- Consumes: `session_scope` (Task 1), `AuditEvent` (Task 2), метрики (Task 3), `Actor` (org)
- Produces: `AuditEventOut` (Pydantic, `from_attributes=True`)
- Produces: `async def record(actor: Actor, action: str, target_type: str, target_id: str, meta: dict | None = None) -> None` — пишет строку; при любой ошибке логирует + инкремент `audit_emit_failures_total`, наружу не бросает.

- [ ] **Step 1: Тесты записи (падающие)**

`services/app/tests/test_audit_service_record.py`:
```python
import pytest

from app.modules.org.deps import Actor

_ACTOR = Actor(role="operator", org_id="org-mchs", personnel_id="per-2", team_id="team-1", actor_name="Иванов")


# Сбой записи не бросает наружу
async def test_record_best_effort_swallows(monkeypatch) -> None:
    from app.core.metrics import audit_emit_failures_total
    from app.modules.audit import service

    def _boom(_module):
        raise RuntimeError("db down")

    monkeypatch.setattr(service, "session_scope", _boom)
    before = audit_emit_failures_total._value.get()
    await service.record(_ACTOR, "drone.claim", "drone", "d-1")
    assert audit_emit_failures_total._value.get() == before + 1


# Запись попадает в БД
@pytest.mark.asyncio
async def test_record_persists(postgres_up) -> None:
    from sqlalchemy import select

    from app.core.db import _sessionmakers
    from app.modules.audit import service
    from app.modules.audit.models import AuditEvent

    await service.record(_ACTOR, "drone.claim", "drone", "d-rec-test", {"k": "v"})
    async with _sessionmakers["audit"]() as session:
        rows = (
            await session.execute(
                select(AuditEvent).where(AuditEvent.target_id == "d-rec-test")
            )
        ).scalars().all()
    assert any(r.actor_name == "Иванов" and r.action == "drone.claim" and r.meta == {"k": "v"} for r in rows)
```

- [ ] **Step 2: Запустить — упадёт**

Run: `cd services/app && uv run pytest tests/test_audit_service_record.py -v`
Expected: FAIL — нет `app.modules.audit.service`.

- [ ] **Step 3: Создать схему выдачи**

`services/app/app/modules/audit/schemas.py`:
```python
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class AuditEventOut(BaseModel):
    """СОБЫТИЕ АУДИТА НАРУЖУ"""

    model_config = ConfigDict(from_attributes=True)

    id: str
    org_id: str
    team_id: str | None
    actor_role: str
    actor_id: str
    actor_name: str
    action: str
    target_type: str
    target_id: str
    meta: dict
    created_at: datetime


# Пример использования
# out = AuditEventOut.model_validate(event_row)
```

- [ ] **Step 4: Создать сервис записи**

`services/app/app/modules/audit/service.py`:
```python
import logging
import uuid

from app.core.db import session_scope
from app.core.metrics import audit_emit_failures_total, audit_events_total
from app.modules.audit.models import AuditEvent
from app.modules.org.deps import Actor

logger = logging.getLogger("audit")


# Запись события
async def record(
    actor: Actor,
    action: str,
    target_type: str,
    target_id: str,
    meta: dict | None = None,
) -> None:
    try:
        async with session_scope("audit") as session:
            session.add(
                AuditEvent(
                    id=f"evt-{uuid.uuid4().hex[:8]}",
                    org_id=actor.org_id,
                    team_id=actor.team_id,
                    actor_role=actor.role,
                    actor_id=actor.personnel_id or "",
                    actor_name=actor.actor_name or "",
                    action=action,
                    target_type=target_type,
                    target_id=target_id,
                    meta=meta or {},
                )
            )
            await session.commit()
        audit_events_total.labels(action=action, actor_role=actor.role).inc()
    except Exception:
        logger.exception("сбой записи аудита: %s %s", action, target_id)
        audit_emit_failures_total.inc()
```

- [ ] **Step 5: Запустить тесты — пройдут**

Run: `cd services/app && uv run pytest tests/test_audit_service_record.py -v`
Expected: PASS (DB-тест скипнется без postgres).

- [ ] **Step 6: Commit**

```bash
git add services/app/app/modules/audit/schemas.py services/app/app/modules/audit/service.py services/app/tests/test_audit_service_record.py
git commit -m "feat(audit): схема выдачи + best-effort запись события"
```

---

### Task 5: Чтение журнала — `list_events`/`get_event` + `deps` + `router` + регистрация

Запросы со скоупом по роли смотрящего, гейт «орг или капитан», эндпоинты `GET /audit` и `GET /audit/{id}`, подключение роутера.

**Files:**
- Modify: `services/app/app/modules/audit/service.py` (добавить `list_events`, `get_event`)
- Create: `services/app/app/modules/audit/deps.py`
- Create: `services/app/app/modules/audit/router.py`
- Modify: `services/app/app/main.py` (импорт + `include_router` + тег)
- Test: `services/app/tests/test_audit_router.py` (создать)
- Test: `services/app/tests/test_audit_scope.py` (создать)

**Interfaces:**
- Consumes: `AuditEventOut`, `AuditEvent`, `Actor`, `current_actor`
- Produces: `async def list_events(session, actor, *, actor_id=None, action=None, target_id=None, since=None, until=None, limit=100, offset=0) -> list[AuditEventOut]`
- Produces: `async def get_event(session, actor, event_id: str) -> AuditEventOut | None`
- Produces: `require_viewer(actor=Depends(current_actor)) -> Actor` (403 если роль не `org`/`captain`)
- Produces: роутер с префиксом `/audit`, тег `audit`

- [ ] **Step 1: Тесты гейта и скоупа (падающие)**

`services/app/tests/test_audit_router.py`:
```python
import pytest

from app.main import app
from app.modules.org.deps import Actor, current_actor


@pytest.fixture
def as_actor():
    def _set(actor: Actor):
        app.dependency_overrides[current_actor] = lambda: actor
    yield _set
    app.dependency_overrides.pop(current_actor, None)


# Оператор не имеет доступа к журналу
async def test_operator_forbidden(client, as_actor) -> None:
    as_actor(Actor(role="operator", org_id="org-mchs", personnel_id="per-2", team_id="team-1"))
    resp = await client.get("/audit")
    assert resp.status_code == 403
```

`services/app/tests/test_audit_scope.py`:
```python
import pytest

from app.modules.org.deps import Actor


# Орг видит весь контур, капитан — только операторов своей команды
@pytest.mark.asyncio
async def test_list_events_scope(postgres_up) -> None:
    from app.core.db import _sessionmakers
    from app.modules.audit import service
    from app.modules.audit.models import AuditEvent

    async with _sessionmakers["audit"]() as session:
        session.add_all([
            AuditEvent(id="evt-scope-cap", org_id="org-scope", team_id="team-1", actor_role="captain",
                       actor_id="cap-1", actor_name="Кэп", action="team.draw_drones", target_type="team", target_id="team-1", meta={}),
            AuditEvent(id="evt-scope-op1", org_id="org-scope", team_id="team-1", actor_role="operator",
                       actor_id="op-1", actor_name="Опер1", action="drone.claim", target_type="drone", target_id="d-1", meta={}),
            AuditEvent(id="evt-scope-op2", org_id="org-scope", team_id="team-2", actor_role="operator",
                       actor_id="op-2", actor_name="Опер2", action="drone.claim", target_type="drone", target_id="d-2", meta={}),
        ])
        await session.commit()

    async with _sessionmakers["audit"]() as session:
        org_view = await service.list_events(session, Actor(role="org", org_id="org-scope"))
        cap_view = await service.list_events(session, Actor(role="captain", org_id="org-scope", personnel_id="cap-1", team_id="team-1"))

    org_ids = {e.id for e in org_view}
    cap_ids = {e.id for e in cap_view}
    assert {"evt-scope-cap", "evt-scope-op1", "evt-scope-op2"} <= org_ids
    assert cap_ids == {"evt-scope-op1"}
```

- [ ] **Step 2: Запустить — упадут**

Run: `cd services/app && uv run pytest tests/test_audit_router.py tests/test_audit_scope.py -v`
Expected: FAIL — нет роутера / нет `list_events`.

- [ ] **Step 3: Добавить запросы в `audit/service.py`**

В начало `services/app/app/modules/audit/service.py` к импортам добавить:
```python
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.schemas import AuditEventOut
```

В конец файла:
```python
# Журнал по скоупу
async def list_events(
    session: AsyncSession,
    actor: Actor,
    *,
    actor_id: str | None = None,
    action: str | None = None,
    target_id: str | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[AuditEventOut]:
    stmt = select(AuditEvent)
    if actor.role == "org":
        stmt = stmt.where(AuditEvent.org_id == actor.org_id)
    else:
        stmt = stmt.where(AuditEvent.team_id == actor.team_id, AuditEvent.actor_role == "operator")
    if actor_id is not None:
        stmt = stmt.where(AuditEvent.actor_id == actor_id)
    if action is not None:
        stmt = stmt.where(AuditEvent.action == action)
    if target_id is not None:
        stmt = stmt.where(AuditEvent.target_id == target_id)
    if since is not None:
        stmt = stmt.where(AuditEvent.created_at >= since)
    if until is not None:
        stmt = stmt.where(AuditEvent.created_at <= until)
    stmt = stmt.order_by(AuditEvent.created_at.desc()).limit(limit).offset(offset)
    rows = (await session.execute(stmt)).scalars().all()
    return [AuditEventOut.model_validate(row) for row in rows]


# Событие по ID
async def get_event(session: AsyncSession, actor: Actor, event_id: str) -> AuditEventOut | None:
    event = await session.get(AuditEvent, event_id)
    if event is None:
        return None
    if actor.role == "org":
        if event.org_id != actor.org_id:
            return None
    elif event.team_id != actor.team_id or event.actor_role != "operator":
        return None
    return AuditEventOut.model_validate(event)
```

- [ ] **Step 4: Создать `audit/deps.py`**

`services/app/app/modules/audit/deps.py`:
```python
from fastapi import Depends, HTTPException

from app.modules.org.deps import Actor, current_actor


# Гейт смотрящего
def require_viewer(actor: Actor = Depends(current_actor)) -> Actor:
    if actor.role not in ("org", "captain"):
        raise HTTPException(403, "журнал доступен организации или капитану")
    return actor


# Пример использования
# actor = Depends(require_viewer)
```

- [ ] **Step 5: Создать `audit/router.py`**

`services/app/app/modules/audit/router.py`:
```python
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import session_dependency
from app.modules.audit import service
from app.modules.audit.deps import require_viewer
from app.modules.audit.schemas import AuditEventOut
from app.modules.org.deps import Actor

router = APIRouter(prefix="/audit", tags=["audit"])
get_session = session_dependency("audit")


# Журнал действий
@router.get("", response_model=list[AuditEventOut], summary="Журнал действий")
async def list_audit(
    actor_id: str | None = None,
    action: str | None = None,
    target_id: str | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
    limit: int = 100,
    offset: int = 0,
    actor: Actor = Depends(require_viewer),
    session: AsyncSession = Depends(get_session),
):
    return await service.list_events(
        session,
        actor,
        actor_id=actor_id,
        action=action,
        target_id=target_id,
        since=since,
        until=until,
        limit=limit,
        offset=offset,
    )


# Событие по ID
@router.get("/{event_id}", response_model=AuditEventOut, summary="Событие по ID")
async def get_audit(
    event_id: str,
    actor: Actor = Depends(require_viewer),
    session: AsyncSession = Depends(get_session),
):
    event = await service.get_event(session, actor, event_id)
    if event is None:
        raise HTTPException(404, "Событие не найдено")
    return event
```

- [ ] **Step 6: Зарегистрировать роутер в `main.py`**

`services/app/app/main.py`:
- к импортам роутеров добавить:
```python
from app.modules.audit.router import router as audit_router
```
- в `tags_metadata` добавить:
```python
    {"name": "audit", "description": "Аудиторский журнал действий операторов и капитанов."},
```
- рядом с прочими `include_router`:
```python
app.include_router(audit_router)
```

- [ ] **Step 7: Запустить тесты — пройдут**

Run: `cd services/app && uv run pytest tests/test_audit_router.py tests/test_audit_scope.py -v`
Expected: PASS (scope скипнется без postgres).

- [ ] **Step 8: Commit**

```bash
git add services/app/app/modules/audit/service.py services/app/app/modules/audit/deps.py services/app/app/modules/audit/router.py services/app/app/main.py services/app/tests/test_audit_router.py services/app/tests/test_audit_scope.py
git commit -m "feat(audit): чтение журнала со скоупом + роутер /audit"
```

---

### Task 6: Точки эмиссии в `org` (4 действия)

Расстановка `audit_service.record(...)` в обработчиках org-роутера после успешного бизнес-действия. Эмиссия best-effort (тесты спайят `record`).

**Files:**
- Modify: `services/app/app/modules/org/router.py`
- Test: `services/app/tests/test_audit_emit_org.py` (создать)

**Interfaces:**
- Consumes: `app.modules.audit.service.record` (Task 4)
- Эмиттит: `drone.claim`(target `drone`), `group.create`(target `group`, meta `{"name"}`), `group.add_drones`(target `group`, meta `{"drone_ids"}`), `team.draw_drones`(target `team`, meta `{"model_code","count"}`).

- [ ] **Step 1: Тест эмиссии (падающий)**

`services/app/tests/test_audit_emit_org.py`:
```python
import pytest

from app.main import app
from app.modules.org import router as org_router
from app.modules.org.deps import Actor, require_captain, require_operator
from app.modules.org.models import Drone, Group


class _FakeSession:
    def __init__(self, obj=None) -> None:
        self._obj = obj
        self.committed = False

    async def get(self, _model, _id):
        return self._obj

    def add(self, _obj) -> None:
        pass

    async def commit(self) -> None:
        self.committed = True

    async def refresh(self, _obj, _attrs=None) -> None:
        return None


@pytest.fixture
def spy_record(monkeypatch):
    calls: list = []

    async def _spy(actor, action, target_type, target_id, meta=None):
        calls.append((action, target_type, target_id, meta))

    monkeypatch.setattr(org_router.audit_service, "record", _spy)
    return calls


# Захват дрона эмиттит drone.claim
async def test_claim_emits(client, spy_record) -> None:
    drone = Drone(id="orlan-10-aa11bb", org_id="org-mchs", park_id="park-1",
                  model_code="orlan-10", team_id="team-1", operator_id=None)
    app.dependency_overrides[require_operator] = lambda: Actor(
        role="operator", org_id="org-mchs", personnel_id="per-2", team_id="team-1", actor_name="Опер")
    app.dependency_overrides[org_router.get_session] = lambda: _FakeSession(drone)
    try:
        resp = await client.post("/org/drones/orlan-10-aa11bb/claim")
    finally:
        app.dependency_overrides.pop(require_operator, None)
        app.dependency_overrides.pop(org_router.get_session, None)
    assert resp.status_code == 200
    assert spy_record == [("drone.claim", "drone", "orlan-10-aa11bb", None)]
```

(Замечание для исполнителя: `get_session` в роутере — это `session_dependency("org")`, переопределяется как зависимость; фейк-сессия с `get/add/commit/refresh` достаточна для `claim_drone`.)

- [ ] **Step 2: Запустить — упадёт**

Run: `cd services/app && uv run pytest tests/test_audit_emit_org.py -v`
Expected: FAIL — у `org_router` нет атрибута `audit_service`.

- [ ] **Step 3: Импорт и эмиссия в `org/router.py`**

К импортам добавить:
```python
from app.modules.audit import service as audit_service
```

`claim_drone` — после проверки `drone is None`:
```python
    if drone is None:
        raise HTTPException(404, "Дрон недоступен")
    await audit_service.record(actor, "drone.claim", "drone", drone.id)
    return drone
```

`create_group` — переписать тело:
```python
    group = await service.create_group(session, actor, payload)
    await audit_service.record(actor, "group.create", "group", group.id, {"name": group.name})
    return group
```

`add_group_drones` — после проверки `group is None`:
```python
    if group is None:
        raise HTTPException(404, "Группа не найдена")
    await audit_service.record(actor, "group.add_drones", "group", group_id, {"drone_ids": payload.drone_ids})
    return group
```

`draw_drones` — после успешного `service.draw_drones`:
```python
    try:
        drones = await service.draw_drones(session, actor, payload)
    except service.ParkUnavailable:
        raise HTTPException(404, "Парк недоступен")
    except service.InsufficientStock:
        raise HTTPException(409, "Недостаточно дронов в парке")
    await audit_service.record(
        actor, "team.draw_drones", "team", actor.team_id or "",
        {"model_code": payload.model_code, "count": payload.count},
    )
    return drones
```

- [ ] **Step 4: Запустить тест — пройдёт**

Run: `cd services/app && uv run pytest tests/test_audit_emit_org.py -v`
Expected: PASS.

- [ ] **Step 5: Регрессия org-роутера**

Run: `cd services/app && uv run pytest tests/test_org_router.py -v`
Expected: PASS (эмиссия best-effort, существующие тесты не ломаются).

- [ ] **Step 6: Commit**

```bash
git add services/app/app/modules/org/router.py services/app/tests/test_audit_emit_org.py
git commit -m "feat(audit): эмиссия событий из org-роутера (claim/group/draw)"
```

---

### Task 7: Привязка оператора к `commands` + эмиссия `command.send`

`POST /commands` начинает требовать `X-Access-Key` (`require_operator`) и эмиттит `command.send`. Обновление существующих тестов команд под новый контракт.

**Files:**
- Modify: `services/app/app/modules/commands/router.py`
- Modify: `services/app/tests/test_commands_router.py` (override `require_operator`)
- Test: `services/app/tests/test_audit_emit_commands.py` (создать)

**Interfaces:**
- Consumes: `require_operator`, `Actor` (org); `audit_service.record` (Task 4)
- Эмиттит: `command.send` (target_type `aircraft`, target_id `aircraft_id`, meta `{"command","command_id"}`)
- Меняет контракт: `POST /commands` без валидного ключа оператора → 401/403.

- [ ] **Step 1: Тест эмиссии команды (падающий)**

`services/app/tests/test_audit_emit_commands.py`:
```python
import pytest

from app.main import app
from app.modules.commands import router as commands_router
from app.modules.commands import service
from app.modules.org.deps import Actor, require_operator


class _FakePublisher:
    async def publish(self, routing_key: str, body: bytes) -> None:
        return None


class _FakeSession:
    def add(self, _obj) -> None:
        pass

    async def commit(self) -> None:
        return None


@pytest.fixture
def wire(monkeypatch):
    calls: list = []

    async def _spy(actor, action, target_type, target_id, meta=None):
        calls.append((action, target_type, target_id, meta))

    monkeypatch.setattr(service, "publisher", _FakePublisher())
    monkeypatch.setattr(commands_router.audit_service, "record", _spy)
    app.dependency_overrides[require_operator] = lambda: Actor(
        role="operator", org_id="org-mchs", personnel_id="per-2", team_id="team-1", actor_name="Опер")
    app.dependency_overrides[commands_router.get_session] = lambda: _FakeSession()
    yield calls
    app.dependency_overrides.pop(require_operator, None)
    app.dependency_overrides.pop(commands_router.get_session, None)


# Команда эмиттит command.send
async def test_command_emits(client, wire) -> None:
    resp = await client.post(
        "/commands",
        json={"aircraft_id": "uav-1", "command": "goto",
              "params": {"lat": 61.0, "lon": 69.0, "alt": 100.0, "yaw": 0.0}},
    )
    assert resp.status_code == 200
    assert len(wire) == 1
    action, target_type, target_id, meta = wire[0]
    assert action == "command.send"
    assert target_type == "aircraft"
    assert target_id == "uav-1"
    assert meta["command"] == "goto"
    assert meta["command_id"].startswith("cmd-")
```

- [ ] **Step 2: Запустить — упадёт**

Run: `cd services/app && uv run pytest tests/test_audit_emit_commands.py -v`
Expected: FAIL — у `commands_router` нет `audit_service`; эндпоинт не требует actor.

- [ ] **Step 3: Привязать оператора и эмиссию в `commands/router.py`**

К импортам добавить:
```python
from app.modules.audit import service as audit_service
from app.modules.org.deps import Actor, require_operator
```

Переписать `send_command`:
```python
# Отправка команды
@router.post("", response_model=CommandAck, summary="Отправить команду аппарату")
async def send_command(
    payload: CommandIn,
    actor: Actor = Depends(require_operator),
    session: AsyncSession = Depends(get_session),
):
    try:
        ack = await service.dispatch(session, payload)
    except (UnknownCommand, ValidationError) as exc:
        raise HTTPException(422, f"невалидная команда: {exc}")
    except service.PublishError as exc:
        raise HTTPException(502, f"шина недоступна: {exc}")
    await audit_service.record(
        actor, "command.send", "aircraft", payload.aircraft_id,
        {"command": payload.command, "command_id": ack.command_id},
    )
    return ack
```

- [ ] **Step 4: Обновить существующие тесты команд под новый контракт**

`services/app/tests/test_commands_router.py` — в начало добавить override актора, чтобы существующие POST-тесты проходили авторизацию. В импорты:
```python
from app.modules.org.deps import Actor, require_operator
```
Дополнить фикстуру `override_session` (та же, что уже есть) установкой актора:
```python
@pytest.fixture
def override_session():
    session = _FakeSession()

    async def _dep():
        yield session

    app.dependency_overrides[get_session] = _dep
    app.dependency_overrides[require_operator] = lambda: Actor(
        role="operator", org_id="org-mchs", personnel_id="per-2", team_id="team-1", actor_name="Опер")
    yield session
    app.dependency_overrides.pop(get_session, None)
    app.dependency_overrides.pop(require_operator, None)
```
(Эмиссия в этих тестах best-effort: реальная запись упадёт без postgres и будет проглочена — поведение тестов не меняется.)

Добавить тест нового контракта:
```python
# Без ключа оператора → 422 (нет заголовка)
async def test_post_requires_operator(client, monkeypatch) -> None:
    monkeypatch.setattr(service, "publisher", _FakePublisher())
    resp = await client.post(
        "/commands",
        json={"aircraft_id": "uav-1", "command": "goto",
              "params": {"lat": 61.0, "lon": 69.0, "alt": 100.0, "yaw": 0.0}},
    )
    assert resp.status_code == 422
```
(FastAPI отдаёт 422 при отсутствии обязательного заголовка `X-Access-Key`.)

- [ ] **Step 5: Запустить тесты команд — пройдут**

Run: `cd services/app && uv run pytest tests/test_audit_emit_commands.py tests/test_commands_router.py -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add services/app/app/modules/commands/router.py services/app/tests/test_commands_router.py services/app/tests/test_audit_emit_commands.py
git commit -m "feat(audit): привязка оператора к POST /commands + эмиссия command.send"
```

---

### Task 8: Документация модуля + финальная проверка

`CLAUDE.md` модуля `audit`; правка `org`/`commands` CLAUDE.md (актор/эмиссия); строка в `docs/architecture.md`; полный прогон тестов и линт.

**Files:**
- Create: `services/app/app/modules/audit/CLAUDE.md`
- Modify: `services/app/app/modules/org/CLAUDE.md` (actor_name, точки эмиссии)
- Modify: `services/app/app/modules/commands/CLAUDE.md` (новый контракт, эмиссия)
- Modify: `docs/architecture.md` (упоминание модуля audit)

- [ ] **Step 1: `audit/CLAUDE.md`**

`services/app/app/modules/audit/CLAUDE.md`:
```markdown
# CLAUDE.md — модуль audit

**Назначение.** Аудиторский журнал действий персонала над беспилотниками.
Push-модель: точки действий (`org`, `commands`) синхронно зовут
`service.record(...)` после коммита бизнес-действия; запись best-effort.
Иерархия видимости: орг → весь свой контур; капитан → операторы своей команды.

**Расположение.** `services/app/app/modules/audit/`

**БД.** Схема `audit`, роль `audit_role`, `session_dependency("audit")`.
Таблица `audit_event`: `id` (PK), `org_id`, `team_id`, `actor_role`,
`actor_id`, `actor_name`, `action`, `target_type`, `target_id`, `meta` (JSONB),
`created_at`. Индексы `(org_id, created_at)`, `(team_id, created_at)`.
Cross-schema FK нет; всё для показа денормализовано в строку.

**Действия (`action`).** `drone.claim`, `group.create`, `group.add_drones`
(оператор, из `org`), `team.draw_drones` (капитан, из `org`), `command.send`
(оператор, из `commands`).

**Эндпоинты.** `GET /audit` (фильтры `actor_id/action/target_id/since/until/
limit/offset`), `GET /audit/{id}` (404). Гейт `require_viewer` — `org` или
`captain`, иначе 403. Скоуп: орг → `org_id`; капитан → `team_id` +
`actor_role='operator'`.

**Запись.** `service.record(actor, action, target_type, target_id, meta)` —
своя `audit_role`-сессия через `core.db.session_scope("audit")`; ошибка
логируется + метрика `audit_emit_failures_total`, наружу не бросается.

**Метрики.** `audit_events_total{action,actor_role}`,
`audit_emit_failures_total`.

**Инварианты.** Только схема `audit` ролью `audit_role`; чужие схемы не читает.

**Файлы.** `models.py`, `schemas.py`, `deps.py`, `service.py`, `router.py`.
```

- [ ] **Step 2: Дополнить `org/CLAUDE.md` и `commands/CLAUDE.md`**

В `org/CLAUDE.md`, в раздел «Идентичность», добавить предложение:
> `resolve_actor` денормализует `actor_name` (имя персонала) в `Actor` для журнала аудита. Обработчики `claim/create_group/add_group_drones/draw_drones` эмиттят события в модуль `audit` (best-effort).

В `commands/CLAUDE.md`, в раздел «Эндпоинты», поправить строку про `POST /commands`:
> `POST /commands` требует `X-Access-Key` оператора (`require_operator`); после публикации эмиттит `command.send` в `audit`. Без ключа → 422.

- [ ] **Step 3: Строка в `docs/architecture.md`**

Добавить модуль `audit` в перечень модулей/схем (рядом с `org`/`commands`): схема `audit`, роль `audit_role`, аудиторский журнал, push-модель, иерархия видимости орг→капитан→оператор.

- [ ] **Step 4: Полный прогон тестов**

Run: `cd services/app && uv run pytest -q`
Expected: всё зелёное (DB-тесты скипаются без postgres; при поднятом postgres — проходят).

- [ ] **Step 5: Линт**

Run: `cd services/app && uv run ruff check app/modules/audit app/core/db.py app/core/metrics.py app/modules/org app/modules/commands`
Expected: `All checks passed!`

- [ ] **Step 6: Commit**

```bash
git add services/app/app/modules/audit/CLAUDE.md services/app/app/modules/org/CLAUDE.md services/app/app/modules/commands/CLAUDE.md docs/architecture.md
git commit -m "docs(audit): CLAUDE.md модуля + правки org/commands/architecture"
```

---

## Self-Review

**Покрытие спеки:**
- Схема/роль/изоляция `audit` → Task 1. ✔
- Модель `audit_event` + индексы + миграция → Task 2. ✔
- Метрики `audit_events_total`/`audit_emit_failures_total` → Task 3. ✔
- Денормализация `actor_name` (`Actor` + `resolve_actor`) → Task 3. ✔
- Best-effort `record` (своя сессия, не бросает) → Task 4. ✔
- Чтение со скоупом орг/капитан + 403 оператору + 404 → Task 5. ✔
- 5 точек эмиссии: `drone.claim`/`group.create`/`group.add_drones`/`team.draw_drones` (Task 6) + `command.send` (Task 7). ✔
- Контракт `commands` с `require_operator` + обновление тестов → Task 7. ✔
- Тесты: изоляция (T1), миграция/модель (T2), best-effort (T4), скоуп+гейт (T5), эмиссия 5 действий (T6/T7), контракт команд (T7). ✔
- Документация → Task 8. ✔

**Плейсхолдеры:** не обнаружено — каждый шаг содержит конкретный код/команду/ожидание.

**Согласованность типов:** `record(actor, action, target_type, target_id, meta=None)` — единая сигнатура во всех вызовах (T4 определяет, T6/T7 используют). `list_events`/`get_event` — сигнатуры из T5 совпадают с вызовами роутера. `session_scope(module)` (T1) используется в `service.record` (T4). `Actor.actor_name` (T3) читается в `record` (T4) и заполняется в `resolve_actor` (T3).

**Вне охвата (YAGNI, как в спеке):** аудит собственных действий орга; ретеншн/архивация; экспорт CSV; UI оператор-панели.
