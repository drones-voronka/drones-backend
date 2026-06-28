# Alembic Migrations Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Закрепить Alembic как единственный механизм управления схемой БД, изолированно по модулям, сохранив schema-per-module + ролевую изоляцию.

**Architecture:** Один пакет `services/app/alembic/` с единым async `env.py`, параметризуемым через `-n <module>`. История версий разделена по модулям: своя ветка ревизий, своя `alembic_version` в своей схеме, `upgrade` под ролью модуля. DDL — в миграциях; `create_all` уходит из `init_db()`, идемпотентный сид catalog остаётся. На старте контейнера `docker-entrypoint.sh` катит миграции по всем модулям перед `uvicorn`.

**Tech Stack:** Python 3.11, Alembic (async), SQLAlchemy 2.0.36 (asyncpg), FastAPI, uv, Postgres, Docker Compose.

## Global Constraints

- **Версии (verbatim):** `sqlalchemy[asyncio]==2.0.36`, `asyncpg==0.30.0`, Python `>=3.11`. Alembic закрепить как `alembic==1.14.0` (совместим с SQLAlchemy 2.0.x async).
- **Инвариант schema-per-module + ролевая изоляция:** каждый модуль ходит в БД своей login-ролью; у роли `CREATE` только на свою схему. Никаких cross-schema FK.
- **Источник правды — `MODULE_DB`** в `app/core/db.py`: `{module: (role, password, schema)}`. Активны `fleet`, `routes`, `commands`, `catalog`. Миграции **не создают схемы** — схемы и роли заводит `infra/postgres/init.sql`.
- **Комментарии (строгий стиль проекта):** над функцией — 1–3 слова по-русски; в классе — один UPPERCASE-докстринг 3–5 слов; пример использования в конце класса. Миграции Alembic и `env.py` — служебные файлы фреймворка, под этот стиль НЕ подгоняются (генерируются по шаблону).
- **Доступ к Postgres с хоста для ручных команд/тестов:** `POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=5433` (compose пробрасывает `5433:5432`). Внутри контейнера — `POSTGRES_HOST=postgres` (из compose env). Все ручные `alembic` команды ниже — из каталога `services/app`.

## Setup (выполнить один раз перед Task 2)

Текущий dev-том Postgres уже содержит таблицы, созданные прежним `create_all`, но без `alembic_version`. Чтобы `upgrade head` создавал таблицы начисто, пересоздай том (это наш том `bespilotki_*`, в dev там только сид + тестовые строки):

```bash
cd /home/v0idhrt/temp/bespilotki_zov
docker compose down -v
docker compose up -d postgres
# дождись healthy: docker compose ps postgres
```

После пересоздания схемы `fleet/routes/commands/catalog` существуют и пусты (из `init.sql`). Для **персистентных/прод** томов (где данные терять нельзя) применяется не пересоздание, а разовый `alembic -n <module> stamp head` — это описывается в runbook (Task 7), но в плане реализации используем пересоздание dev-тома.

## File Structure

- Create: `services/app/alembic.ini` — секции по модулям (`version_locations`), общие ключи в `[DEFAULT]`.
- Create: `services/app/alembic/env.py` — единый async env, per-module через `-n`.
- Create: `services/app/alembic/script.py.mako` — шаблон ревизий.
- Create: `services/app/alembic/versions/{fleet,routes,commands,catalog}/0001_init_*.py` — начальные миграции (по таблице на модуль).
- Create: `services/app/docker-entrypoint.sh` — wait+upgrade+exec.
- Create: `services/app/tests/test_migrations.py` — гард «миграции == модели».
- Modify: `services/app/pyproject.toml` — добавить `alembic`.
- Modify: `services/app/app/core/db.py:54-69` — убрать `create_all`, оставить сид.
- Modify: `services/app/Dockerfile` — `ENTRYPOINT` на скрипт.
- Modify: `docs/runbook.md`, `docs/decisions.md`, `services/app/app/core/CLAUDE.md` — документация.

---

### Task 1: Зависимость + скелет Alembic (config, env, шаблон)

Ставит Alembic и создаёт валидную конфигурацию, читающую DSN/схему/роль из `MODULE_DB`. Деливерабл: `alembic -n catalog history` отрабатывает без ошибок (config + env импортируются), хотя ревизий ещё нет.

**Files:**
- Modify: `services/app/pyproject.toml`
- Create: `services/app/alembic.ini`
- Create: `services/app/alembic/env.py`
- Create: `services/app/alembic/script.py.mako`
- Create (пустые директории): `services/app/alembic/versions/{fleet,routes,commands,catalog}/`

**Interfaces:**
- Consumes: `app.core.db.MODULE_DB` (`dict[str, tuple[str,str,str]]`), `app.core.db.Base`, `app.core.db._dsn(role: str, password: str) -> str`.
- Produces: рабочая команда `alembic -n <module> ...`; `env.py`, выбирающий модуль по `config.config_ini_section`.

- [ ] **Step 1: Добавить зависимость alembic**

В `services/app/pyproject.toml` в массив `dependencies` (после строки `"rasterio>=1.4.4",`) добавить:

```toml
    "alembic==1.14.0",
```

- [ ] **Step 2: Установить зависимости**

Run: `cd services/app && uv sync`
Expected: установка успешна, в выводе присутствует `alembic`.

- [ ] **Step 3: Создать `services/app/alembic.ini`**

```ini
# Конфигурация Alembic. Общие ключи — в [DEFAULT] (наследуются всеми секциями).
# DSN не задаём: env.py берёт его из MODULE_DB. Запуск всегда с -n <module>.
[DEFAULT]
script_location = alembic
prepend_sys_path = .
path_separator = os

[fleet]
version_locations = %(here)s/alembic/versions/fleet

[routes]
version_locations = %(here)s/alembic/versions/routes

[commands]
version_locations = %(here)s/alembic/versions/commands

[catalog]
version_locations = %(here)s/alembic/versions/catalog

[loggers]
keys = root,sqlalchemy,alembic

[handlers]
keys = console

[formatters]
keys = generic

[logger_root]
level = WARNING
handlers = console
qualname =

[logger_sqlalchemy]
level = WARNING
handlers =
qualname = sqlalchemy.engine

[logger_alembic]
level = INFO
handlers =
qualname = alembic

[handler_console]
class = StreamHandler
args = (sys.stderr,)
level = NOTSET
formatter = generic

[formatter_generic]
format = %(levelname)-5.5s [%(name)s] %(message)s
datefmt = %H:%M:%S
```

- [ ] **Step 4: Создать директории версий**

Run:
```bash
cd services/app && mkdir -p alembic/versions/fleet alembic/versions/routes alembic/versions/commands alembic/versions/catalog
```
Expected: четыре пустые директории созданы.

- [ ] **Step 5: Создать `services/app/alembic/script.py.mako`**

```mako
"""${message}

Revision ID: ${up_revision}
Revises: ${down_revision | comma,n}
Create Date: ${create_date}

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
${imports if imports else ""}

revision: str = ${repr(up_revision)}
down_revision: Union[str, None] = ${repr(down_revision)}
branch_labels: Union[str, Sequence[str], None] = ${repr(branch_labels)}
depends_on: Union[str, Sequence[str], None] = ${repr(depends_on)}


def upgrade() -> None:
    ${upgrades if upgrades else "pass"}


def downgrade() -> None:
    ${downgrades if downgrades else "pass"}
```

- [ ] **Step 6: Создать `services/app/alembic/env.py`**

```python
import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.db import MODULE_DB, Base, _dsn

import app.modules.fleet.models  # noqa: F401
import app.modules.routes.models  # noqa: F401
import app.modules.commands.models  # noqa: F401
import app.modules.catalog.models  # noqa: F401

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

module = config.config_ini_section
if module not in MODULE_DB:
    raise RuntimeError(f"Запусти alembic с -n <module>; доступны: {sorted(MODULE_DB)}")

role, password, schema = MODULE_DB[module]
target_metadata = Base.metadata


def include_name(name, type_, parent_names):
    if type_ == "schema":
        return name == schema
    return True


def include_object(obj, name, type_, reflected, compare_to):
    if type_ == "table":
        return obj.schema == schema
    return True


def do_run_migrations(connection):
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        version_table="alembic_version",
        version_table_schema=schema,
        include_schemas=True,
        include_name=include_name,
        include_object=include_object,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online():
    engine = create_async_engine(_dsn(role, password), poolclass=pool.NullPool)
    async with engine.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await engine.dispose()


def run_migrations_offline():
    context.configure(
        url=_dsn(role, password),
        target_metadata=target_metadata,
        version_table="alembic_version",
        version_table_schema=schema,
        include_schemas=True,
        include_name=include_name,
        include_object=include_object,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
```

- [ ] **Step 7: Проверить, что конфигурация валидна**

Run:
```bash
cd services/app && POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=5433 uv run alembic -n catalog history
```
Expected: команда завершается с кодом 0, вывод пустой (ревизий ещё нет). Если `env.py` не импортируется — будет трейсбек; ошибок быть не должно.

- [ ] **Step 8: Проверить понятную ошибку без -n**

Run:
```bash
cd services/app && POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=5433 uv run alembic history 2>&1 | head -5 || true
```
Expected: ошибка про отсутствие секции/`-n` (дефолтная секция `alembic` не определена). Это ожидаемо — всегда запускаем с `-n`.

- [ ] **Step 9: Commit**

```bash
git add services/app/pyproject.toml services/app/uv.lock services/app/alembic.ini services/app/alembic/env.py services/app/alembic/script.py.mako
git commit -m "feat(alembic): скелет конфигурации миграций (per-module env)"
```

---

### Task 2: Начальная миграция — catalog

Самый нетривиальный модуль (ARRAY + server_default + сид). Создаёт `catalog.drone_model` под текущую модель. Деливерабл: `upgrade head` создаёт таблицу, `alembic check` не видит расхождений, round-trip `downgrade base`/`upgrade head` чист.

**Files:**
- Create: `services/app/alembic/versions/catalog/0001_init_drone_model.py`

**Interfaces:**
- Consumes: схема `catalog` существует и пуста (см. Setup); `env.py` из Task 1.
- Produces: ревизия `catalog_0001` (head ветки catalog), таблица `catalog.drone_model` с колонками `code(pk), name, active, description, modules, manufacturer, range_km, payload_kg`.

- [ ] **Step 1: Написать миграцию**

Создать `services/app/alembic/versions/catalog/0001_init_drone_model.py`:

```python
"""init drone_model

Revision ID: catalog_0001
Revises:
Create Date: 2026-06-24 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "catalog_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "drone_model",
        sa.Column("code", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("modules", sa.ARRAY(sa.String()), server_default="{}", nullable=False),
        sa.Column("manufacturer", sa.String(), nullable=True),
        sa.Column("range_km", sa.Integer(), nullable=True),
        sa.Column("payload_kg", sa.Float(), nullable=True),
        sa.PrimaryKeyConstraint("code"),
        schema="catalog",
    )


def downgrade() -> None:
    op.drop_table("drone_model", schema="catalog")
```

- [ ] **Step 2: Применить миграцию**

Run:
```bash
cd services/app && POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=5433 uv run alembic -n catalog upgrade head
```
Expected: код 0, в логах `Running upgrade  -> catalog_0001`. Таблица `catalog.drone_model` и `catalog.alembic_version` созданы под ролью `catalog_role`.

- [ ] **Step 3: Гард «миграция == модель»**

Run:
```bash
cd services/app && POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=5433 uv run alembic -n catalog check
```
Expected: код 0, `No new upgrade operations detected.` Если check показывает diff — привести `op.create_table` в соответствие с тем, что предлагает `alembic -n catalog revision --autogenerate` (имена/типы/nullable колонок), затем повторить шаги 2–3. Server-default не сравнивается (по умолчанию `compare_server_default=False`), поэтому шум по `server_default` исключён.

- [ ] **Step 4: Round-trip downgrade/upgrade**

Run:
```bash
cd services/app && POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=5433 uv run alembic -n catalog downgrade base && \
POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=5433 uv run alembic -n catalog upgrade head
```
Expected: оба кода 0; таблица дропается и создаётся заново без ошибок.

- [ ] **Step 5: Commit**

```bash
git add services/app/alembic/versions/catalog/0001_init_drone_model.py
git commit -m "feat(alembic): начальная миграция catalog.drone_model"
```

---

### Task 3: Начальные миграции — fleet, routes, commands

Повторяет паттерн Task 2 для трёх оставшихся модулей. Каждая таблица — независимая ветка под своей ролью/схемой.

**Files:**
- Create: `services/app/alembic/versions/fleet/0001_init_aircraft.py`
- Create: `services/app/alembic/versions/routes/0001_init_route.py`
- Create: `services/app/alembic/versions/commands/0001_init_command_log.py`

**Interfaces:**
- Consumes: схемы `fleet/routes/commands` существуют и пусты; `env.py` из Task 1.
- Produces: ревизии `fleet_0001`, `routes_0001`, `commands_0001`; таблицы `fleet.aircraft`, `routes.route`, `commands.command_log`.

- [ ] **Step 1: Миграция fleet**

Создать `services/app/alembic/versions/fleet/0001_init_aircraft.py`:

```python
"""init aircraft

Revision ID: fleet_0001
Revises:
Create Date: 2026-06-24 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "fleet_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "aircraft",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("model", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("nav_source", sa.String(), nullable=False),
        sa.Column("last_seen", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="fleet",
    )


def downgrade() -> None:
    op.drop_table("aircraft", schema="fleet")
```

- [ ] **Step 2: Миграция routes**

Создать `services/app/alembic/versions/routes/0001_init_route.py`:

```python
"""init route

Revision ID: routes_0001
Revises:
Create Date: 2026-06-24 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "routes_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "route",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("aircraft_id", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("waypoints", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="routes",
    )


def downgrade() -> None:
    op.drop_table("route", schema="routes")
```

- [ ] **Step 3: Миграция commands**

Создать `services/app/alembic/versions/commands/0001_init_command_log.py`:

```python
"""init command_log

Revision ID: commands_0001
Revises:
Create Date: 2026-06-24 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "commands_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "command_log",
        sa.Column("command_id", sa.String(), nullable=False),
        sa.Column("aircraft_id", sa.String(), nullable=False),
        sa.Column("command", sa.String(), nullable=False),
        sa.Column("params", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("command_id"),
        schema="commands",
    )


def downgrade() -> None:
    op.drop_table("command_log", schema="commands")
```

- [ ] **Step 4: Применить и проверить все три модуля**

Run:
```bash
cd services/app
for m in fleet routes commands; do
  POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=5433 uv run alembic -n $m upgrade head && \
  POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=5433 uv run alembic -n $m check || { echo "FAIL $m"; break; }
done
```
Expected: для каждого модуля `upgrade` код 0 + `check` → `No new upgrade operations detected.` При diff — выровнять `op.create_table` под вывод `revision --autogenerate` соответствующего модуля и повторить.

- [ ] **Step 5: Round-trip для трёх модулей**

Run:
```bash
cd services/app
for m in fleet routes commands; do
  POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=5433 uv run alembic -n $m downgrade base && \
  POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=5433 uv run alembic -n $m upgrade head || { echo "FAIL $m"; break; }
done
```
Expected: все коды 0.

- [ ] **Step 6: Commit**

```bash
git add services/app/alembic/versions/fleet services/app/alembic/versions/routes services/app/alembic/versions/commands
git commit -m "feat(alembic): начальные миграции fleet/routes/commands"
```

---

### Task 4: Убрать create_all из init_db (сид остаётся)

Схему теперь создают только миграции. `init_db()` оставляет лишь идемпотентный сид catalog.

**Files:**
- Modify: `services/app/app/core/db.py:54-69`
- Test: `services/app/tests/test_db_init.py` (create)

**Interfaces:**
- Consumes: `app.core.db._sessionmakers["catalog"]`, `app.modules.catalog.service.seed_models`.
- Produces: `init_db()` без обращения к `Base.metadata.create_all`; зовёт только `seed_models`.

- [ ] **Step 1: Написать падающий тест**

Создать `services/app/tests/test_db_init.py`:

```python
import inspect

import app.core.db as db


# Сид без create_all
def test_init_db_does_not_create_all() -> None:
    source = inspect.getsource(db.init_db)
    assert "create_all" not in source


# Сид присутствует
def test_init_db_seeds_catalog() -> None:
    source = inspect.getsource(db.init_db)
    assert "seed_models" in source
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `cd services/app && uv run pytest tests/test_db_init.py -v`
Expected: `test_init_db_does_not_create_all` FAIL (в текущем `init_db` есть `create_all`).

- [ ] **Step 3: Переписать init_db**

В `services/app/app/core/db.py` заменить функцию `init_db` (строки 53–69) на:

```python
# Стартовый сид
async def init_db() -> None:
    from app.modules.catalog.service import seed_models

    async with _sessionmakers["catalog"]() as session:
        await seed_models(session)
```

(Импорты моделей и цикл `create_all` удаляются — схему создают миграции.)

- [ ] **Step 4: Запустить тест — убедиться, что проходит**

Run: `cd services/app && uv run pytest tests/test_db_init.py -v`
Expected: оба теста PASS.

- [ ] **Step 5: Регресс — весь модуль ядра и smoke**

Run: `cd services/app && uv run pytest tests/test_smoke.py tests/test_db_init.py -v`
Expected: `test_health` PASS; `test_fleet_list`/`test_routes_list` PASS (Postgres на 5433 поднят и мигрирован) либо SKIP (если 5433 недоступен). Падений нет.

- [ ] **Step 6: Commit**

```bash
git add services/app/app/core/db.py services/app/tests/test_db_init.py
git commit -m "refactor(core): init_db только сид, схему создают миграции"
```

---

### Task 5: docker-entrypoint.sh + Dockerfile

Контейнер при старте катит миграции по всем модулям, затем запускает uvicorn. Цикл с ретраями также ждёт готовности Postgres.

**Files:**
- Create: `services/app/docker-entrypoint.sh`
- Modify: `services/app/Dockerfile:20-21`

**Interfaces:**
- Consumes: `alembic.ini` + миграции из Task 1–3; переменные окружения `POSTGRES_HOST/PORT/DB` (из compose).
- Produces: образ, чей `ENTRYPOINT` мигрирует БД и `exec`-ает переданный CMD.

- [ ] **Step 1: Создать `services/app/docker-entrypoint.sh`**

```bash
#!/usr/bin/env bash
set -euo pipefail

modules="fleet routes commands catalog"

echo "[entrypoint] накат миграций по модулям"
for m in $modules; do
  applied=0
  for attempt in $(seq 1 30); do
    if uv run alembic -n "$m" upgrade head; then
      echo "[entrypoint] $m: миграции применены"
      applied=1
      break
    fi
    echo "[entrypoint] $m: попытка $attempt не удалась, повтор через 2с"
    sleep 2
  done
  if [ "$applied" -ne 1 ]; then
    echo "[entrypoint] $m: миграции не применились" >&2
    exit 1
  fi
done

echo "[entrypoint] старт приложения: $*"
exec "$@"
```

- [ ] **Step 2: Проверить синтаксис скрипта**

Run: `bash -n services/app/docker-entrypoint.sh && echo OK`
Expected: `OK` (синтаксических ошибок нет).

- [ ] **Step 3: Обновить Dockerfile**

В `services/app/Dockerfile` заменить последние строки (текущие 18–21):

```dockerfile
EXPOSE 8000

# uv run поднимает venv и запускает uvicorn
CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

на:

```dockerfile
EXPOSE 8000

# Миграции перед стартом, затем uvicorn
RUN chmod +x docker-entrypoint.sh
ENTRYPOINT ["./docker-entrypoint.sh"]
CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

- [ ] **Step 4: Интеграционная проверка — поднять стек с нуля**

Run:
```bash
cd /home/v0idhrt/temp/bespilotki_zov
docker compose down -v
docker compose up -d --build postgres app
sleep 5
docker compose logs app | grep -i "entrypoint\|migrat\|Running upgrade" | head -20
```
Expected: в логах `app` видны `[entrypoint] <module>: миграции применены` для всех четырёх модулей и затем старт uvicorn.

- [ ] **Step 5: Проверить, что схема и сид на месте**

Run:
```bash
cd /home/v0idhrt/temp/bespilotki_zov
docker compose exec -T postgres psql -U bespilotki -d bespilotki -c "\dt catalog.*; SELECT count(*) FROM catalog.drone_model; SELECT count(*) FROM fleet.alembic_version;"
```
Expected: таблица `catalog.drone_model` существует, в ней >0 строк (сид отработал в lifespan), `fleet.alembic_version` содержит 1 строку (`fleet_0001`).

- [ ] **Step 6: Commit**

```bash
git add services/app/docker-entrypoint.sh services/app/Dockerfile
git commit -m "feat(app): entrypoint катит миграции перед uvicorn"
```

---

### Task 6: Pytest-гард «миграции == модели»

Формализует проверку дрейфа схемы как тест: для каждого модуля `upgrade head` + `alembic check` без расхождений. Под guard'ом доступности Postgres.

**Files:**
- Create: `services/app/tests/test_migrations.py`

**Interfaces:**
- Consumes: миграции Task 2–3; фикстура `postgres_up` из `conftest.py`; env `POSTGRES_HOST=127.0.0.1`, `POSTGRES_PORT=5433` (ставятся в `conftest.py`).
- Produces: параметризованный тест на 4 модуля.

- [ ] **Step 1: Написать тест**

Создать `services/app/tests/test_migrations.py`:

```python
import subprocess
from pathlib import Path

import pytest

APP_DIR = Path(__file__).resolve().parent.parent
MODULES = ["fleet", "routes", "commands", "catalog"]


# Запуск alembic
def _alembic(module: str, *cmd: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["uv", "run", "alembic", "-n", module, *cmd],
        cwd=APP_DIR,
        capture_output=True,
        text=True,
    )


# Схема равна модели
@pytest.mark.parametrize("module", MODULES)
def test_migration_matches_model(module: str, postgres_up: None) -> None:
    up = _alembic(module, "upgrade", "head")
    assert up.returncode == 0, up.stderr
    check = _alembic(module, "check")
    assert check.returncode == 0, check.stdout + check.stderr
```

- [ ] **Step 2: Запустить тест**

Run: `cd services/app && uv run pytest tests/test_migrations.py -v`
Expected: при поднятом и мигрированном Postgres на 5433 — 4 PASS; без Postgres — 4 SKIP (фикстура `postgres_up`). Падений быть не должно.

- [ ] **Step 3: Commit**

```bash
git add services/app/tests/test_migrations.py
git commit -m "test(alembic): гард соответствия миграций моделям"
```

---

### Task 7: Документация (runbook, decisions, core CLAUDE.md)

Закрепляет практику в проектной базе знаний: как создавать/катать миграции, переход на персистентных томах, обновлённая роль `init_db`.

**Files:**
- Modify: `docs/runbook.md`
- Modify: `docs/decisions.md`
- Modify: `services/app/app/core/CLAUDE.md`

**Interfaces:**
- Consumes: всё реализованное в Task 1–6.
- Produces: разделы документации; никакого кода.

- [ ] **Step 1: Раздел в `docs/runbook.md`**

Добавить раздел (в конец файла):

```markdown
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
```

- [ ] **Step 2: Запись в `docs/decisions.md`**

Добавить запись (в конец журнала решений):

```markdown
## Alembic per-module (2026-06-24)

**Решение.** Управление схемой БД — через Alembic, изолированно по модулям: один пакет `alembic/`, но своя ветка версий и своя `alembic_version` в схеме каждого модуля; `upgrade` идёт под ролью модуля. `Base.metadata.create_all` убран из `init_db()`.

**Почему.** Версионирование схемы, безопасные инкрементальные изменения и откат. Per-module-топология сохраняет жёсткий инвариант schema-per-module + ролевая изоляция: миграции, как и рантайм, ходят каждой ролью только в свою схему. `env.py` переиспользует `MODULE_DB` — единый источник правды по ролям/схемам/DSN.

**Альтернатива (отклонена).** Единая линейная история под суперпользователем — проще env.py, но миграции шли бы не под ролью модуля, ослабляя инвариант изоляции.

**Сид.** Справочные данные каталога остаются идемпотентным upsert'ом на старте (не data-миграция): DDL — миграции, данные — сид.
```

- [ ] **Step 3: Обновить `services/app/app/core/CLAUDE.md`**

В разделе `## Файлы`, в описании `db.py`, заменить фрагмент про `init_db()`:

> `init_db()` создаёт таблицы **только своей схемы** (фильтр по `table.schema`); `dispose_db()`.

на:

> `init_db()` — только стартовый сид каталога (`seed_models`); схему БД ведёт **Alembic** (`services/app/alembic/`, миграции на старте катит `docker-entrypoint.sh`). `dispose_db()`.

В разделе `## Инварианты` заменить строку:

> - `init_db()` импортирует модели модулей с БД — новую модель нужно туда добавить, иначе таблица не создастся.

на:

> - Схему БД ведёт Alembic (ветка версий на модуль, `alembic_version` в схеме модуля, миграции под ролью модуля). Новая таблица = новая модель + `alembic -n <module> revision --autogenerate` + миграция. `init_db()` отвечает только за сид.

- [ ] **Step 4: Проверка ссылок**

Run: `cd /home/v0idhrt/temp/bespilotki_zov && grep -rn "create_all" docs/ services/app/app/core/CLAUDE.md || echo "нет упоминаний create_all"`
Expected: в документации больше нет утверждений, что `init_db` создаёт таблицы (упоминание `create_all` допустимо только в контексте «убрали»/перехода).

- [ ] **Step 5: Commit**

```bash
git add docs/runbook.md docs/decisions.md services/app/app/core/CLAUDE.md
git commit -m "docs(alembic): runbook, решение и обновление core CLAUDE.md"
```

---

## Self-Review

**Spec coverage:**
- Топология per-module (env.py + version_locations + version_table_schema + роль модуля) → Task 1, 2, 3. ✓
- DDL в миграциях, сид остаётся → Task 2/3 (DDL), Task 4 (убрать create_all, оставить сид). ✓
- Запуск через entrypoint → Task 5. ✓
- Переход на существующих томах (`stamp head`) → Setup + Task 7 runbook. ✓
- Тест «миграции == модели» + round-trip → Task 2/3 (ручной check + round-trip), Task 6 (pytest-гард). ✓
- Существующие тесты не ломаются → Task 4 Step 5 (smoke + db_init регресс). ✓
- Документация (runbook/decisions/core CLAUDE.md) → Task 7. ✓
- Зависимость alembic закреплена → Task 1. ✓

**Placeholder scan:** Кода в шагах — полные тела (ini, env.py, mako, 4 миграции, entrypoint, тесты, db.py, тексты доков). Плейсхолдеров нет. Реконсиляция `check`-диффа описана как конкретный шаг (выровнять под `revision --autogenerate`), а не «TBD».

**Type consistency:** revision id'ы (`<module>_0001`) уникальны и ссылаются `down_revision=None`. Имена/типы колонок миграций сверены с моделями (`fleet/routes/commands/catalog/models.py`). `env.py` использует `MODULE_DB`, `Base`, `_dsn` — существующие символы `app.core.db`. `init_db` новой формы зовёт `seed_models` и `_sessionmakers["catalog"]` — существующие.
