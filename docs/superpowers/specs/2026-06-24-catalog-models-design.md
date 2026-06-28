# Дизайн: реестр поддерживаемых моделей дронов (фаза 3, часть A)

**Дата:** 2026-06-24
**Статус:** утверждён к реализации
**Связанные:** пул моста `2026-06-24-mavlink-bridge-pool-design.md` (фаза 3B), архитектура
`docs/architecture.md` (schema-per-module + ролевая изоляция), runbook
`docs/runbook.md` (негативный тест изоляции схем)
**Ветка:** `feat/catalog-models`

## Цель

Завести в app-монолите **реестр поддерживаемых моделей дронов** (allowlist) и проверять
его при регистрации борта в `fleet`. Продуктовая модель (из брейнсторма): оператор
подключает дрон **модели** из разрешённого списка (модели 1/2/3); модель — это **ярлык**
(все модели говорят по MAVLink одинаково), и список поддерживаемых моделей **хранится в
БД**. Регистрация борта с моделью вне списка — отклоняется.

Это часть A фазы 3. Часть B (много-дроновый пул в mavlink-bridge) уже сделана и
смержена (PR #4). Мост остаётся модель-агностичным — ярлыки моделей сюда не тащим.

## Контекст: что есть сейчас

- App — модульный монолит (FastAPI, `uv`), **schema-per-module + роль на модуль**.
  `infra/postgres/init.sql` создаёт схему + login-роль + гранты на каждый модуль;
  `core/db.py` строит движок на роль (`MODULE_DB: module -> (role, password, schema)`),
  отдаёт сессию через `session_dependency(module)`; `init_db` создаёт таблицы по схемам.
- Инвариант (архитектура + runbook): **никто не лезет в чужую схему** — это гарантия
  движка. `fleet_role` видит только схему `fleet`. Кросс-схемных FK/чтений нет.
- `fleet.Aircraft` (схема `fleet`): поля `id`, `name`, `status`, `nav_source`,
  `last_seen`. **Поля `model` нет.** `fleet.service.register` создаёт борт по `AircraftIn(name)`.
- Образец нового модуля со схемой+ролью — `commands` (фаза 2): `validation`/`models`/
  `schemas`/`service`/`router` + проводка в `core/db.py` + строки в `init.sql`.
- Том Postgres создаётся с нуля (`init.sql` идемпотентен, гонит один раз) — миграций для
  нового поля `model` не требуется.

## Решения (зафиксировано в брейнсторме)

1. **Каталог — сид + только чтение.** Список моделей задаётся **сидом** в `init.sql`
   (строки `drone_model`); REST — только `GET`. Добавление новой поддерживаемой модели =
   правка сида + редеплой. CRUD каталога — вне scope (YAGNI).
2. **Модель — ярлык.** Минимум полей: `code` (PK, строка-ярлык), `name`
   (человекочитаемое), `active` (bool). Поддерживаемость = существование активной строки.
3. **Проверка при регистрации через сессию `catalog` (вариант A).** `fleet`-роутер
   инъектит вторую сессию `session_dependency("catalog")` и передаёт её в `register`;
   проверка идёт `catalog.service.is_supported(catalog_session, code)`. Каждый запрос —
   под своей ролью: чтение каталога под `catalog_role` в схеме `catalog`, вставка борта
   под `fleet_role` в схеме `fleet`. **Ролевая изоляция цела** (никаких cross-schema FK,
   вариант C с грантом `fleet_role` на `catalog` отвергнут).
4. **Отклонение — 422.** Неподдерживаемая/неактивная модель при регистрации → доменное
   исключение `UnsupportedModel` → HTTP 422 (как невалидная команда в фазе 2).

## Файлы

```
services/app/app/modules/catalog/        # НОВЫЙ модуль
  __init__.py
  models.py        # DroneModel (схема catalog)
  schemas.py       # DroneModelOut
  service.py       # list_models, get_model, is_supported
  router.py        # GET /catalog/models, GET /catalog/models/{code}
  CLAUDE.md        # бриф модуля
services/app/app/core/db.py              # МОДИФ: MODULE_DB += catalog; init_db импорт
services/app/app/main.py                 # МОДИФ: include catalog_router + tag
services/app/app/modules/fleet/models.py    # МОДИФ: Aircraft += model
services/app/app/modules/fleet/schemas.py   # МОДИФ: AircraftIn/AircraftOut += model
services/app/app/modules/fleet/service.py   # МОДИФ: register проверяет каталог; UnsupportedModel
services/app/app/modules/fleet/router.py    # МОДИФ: register инъектит catalog-сессию; 422
infra/postgres/init.sql                  # МОДИФ: схема+роль+гранты catalog + сид моделей
```

## Контракты

### `DroneModel` (catalog/models.py)

```
DroneModel(Base):  # __tablename__ = "drone_model", schema = "catalog"
    code: str   (primary_key)        # ярлык, напр. "orlan-10"
    name: str   (nullable=False)     # человекочитаемое имя
    active: bool (default True)      # снят с поддержки → False (но строка остаётся)
```

### `catalog.service` (catalog/service.py)

```
async list_models(session) -> list[DroneModel]            # все строки
async get_model(session, code: str) -> DroneModel | None  # одна по code
async is_supported(session, code: str) -> bool            # активная строка существует
```

`is_supported` — True только если строка с `code` есть И `active is True`.

### `catalog.schemas` (catalog/schemas.py)

```
DroneModelOut(BaseModel, from_attributes=True):
    code: str
    name: str
    active: bool
```

### `catalog.router` (catalog/router.py)

```
GET /catalog/models            -> list[DroneModelOut]                  # список
GET /catalog/models/{code}     -> DroneModelOut                        # 404 если нет
```

Только чтение. `session = session_dependency("catalog")`.

### `fleet` интеграция

```
# models.py
Aircraft.model: str  (nullable=False)        # ярлык модели из каталога

# schemas.py
AircraftIn  += model: str                    # обязательное
AircraftOut += model: str

# service.py
class UnsupportedModel(Exception): ...        # доменное исключение
async register(fleet_session, catalog_session, payload: AircraftIn) -> Aircraft:
    if not await catalog_service.is_supported(catalog_session, payload.model):
        raise UnsupportedModel(payload.model)
    # ... как сейчас: создать Aircraft(id, name, model), commit, refresh

# router.py
register_aircraft инъектит две сессии (fleet + catalog) и ловит UnsupportedModel -> HTTP 422
```

## Поток данных

```
POST /fleet/aircraft {name, model}
  → fleet.register(fleet_sess, catalog_sess, payload):
       catalog.is_supported(catalog_sess, payload.model)?   # под catalog_role, схема catalog
         нет  → raise UnsupportedModel → роутер → 422 "модель не поддерживается"
         да   → INSERT aircraft(id, name, model) под fleet_role, схема fleet → AircraftOut

GET /catalog/models        → [{code, name, active}, ...]    # под catalog_role
GET /catalog/models/{code} → {code, name, active} | 404
```

Изоляция: чтение каталога и вставка борта идут под разными ролями в разных схемах;
cross-schema чтения/FK нет.

## Провижининг БД (init.sql)

По образцу прочих модулей:

```sql
CREATE SCHEMA IF NOT EXISTS catalog;
-- роль catalog_role LOGIN PASSWORD 'catalog' (в DO-блоке pg_roles, как другие)
GRANT USAGE, CREATE ON SCHEMA catalog TO catalog_role;
ALTER ROLE catalog_role SET search_path = catalog;
ALTER DEFAULT PRIVILEGES IN SCHEMA catalog GRANT ALL ON TABLES TO catalog_role;
```

**Сид моделей.** Таблицу `catalog.drone_model` создаёт `init_db` (SQLAlchemy
`create_all`) при старте app, поэтому сид через `INSERT` в `init.sql` гонять нельзя
(таблицы там ещё нет). Сид кладём **в `init_db` приложения** после `create_all`:
идемпотентный upsert набора стартовых моделей (например `orlan-10`, `zala-421`,
`supercam-350`) через `INSERT ... ON CONFLICT (code) DO NOTHING` под `catalog`-движком.
Это согласуется с тем, что схемы/таблицы создаёт именно `init_db`, а `init.sql` отвечает
лишь за схему+роль+гранты.

## Ошибки / устойчивость

- Регистрация с неизвестной/неактивной моделью → `UnsupportedModel` → 422, борт не создан.
- `GET /catalog/models/{code}` для несуществующего кода → 404.
- Пустой каталог (сид не отработал) → любая регистрация даёт 422; список пуст — видно сразу.
- Ролевая изоляция: негативный тест из `docs/runbook.md` (роль модуля не читает чужую
  схему) остаётся валиден; `catalog_role` добавляется в тот же список проверок.

## Тесты (TDD; без живой БД — фейк-сессии, как в фазе 2)

- **catalog**:
  - ORM-схема `DroneModel` (схема `catalog`, таблица `drone_model`, колонки/PK);
  - `is_supported` → True для активной строки, False для отсутствующей и для `active=False`
    (фейк-сессия отдаёт/не отдаёт строку);
  - `list_models` отдаёт строки; `get_model` → строка / None;
  - роутер: `GET /catalog/models` список, `GET /catalog/models/{code}` 404 на отсутствии.
- **fleet**:
  - `register` с поддерживаемой моделью (фейк catalog `is_supported=True`) → борт создан,
    `model` записан, commit;
  - `register` с неподдерживаемой (`is_supported=False`) → `UnsupportedModel`, нет `add`/commit;
  - `AircraftIn`/`AircraftOut` содержат `model`; роутер маппит `UnsupportedModel` → 422.
- **Регистрация модуля**: `MODULE_DB["catalog"] == ("catalog_role", "catalog", "catalog")`.
- Существующие тесты `fleet`/`commands`/прочие остаются зелёными (правка `AircraftIn`
  требует `model` — обновить существующие фикстуры регистрации, если есть).

## Стиль

Строгий по корневому `CLAUDE.md`: над функцией/методом 1–3 слова по-русски; один
UPPERCASE 3–5 слов докстринг в классе; пример использования в конце класса; type hints
обязательны. По образцу модуля `commands`.

## Вне scope

- **CRUD каталога** (POST/PUT/DELETE моделей) — выбран сид + только чтение.
- **Ярлыки моделей в mavlink-bridge** — мост модель-агностичен (часть B).
- **Связь модель → возможности борта** (полезная нагрузка, лимиты) — модель сейчас просто
  ярлык-allowlist; расширение полей — отдельный шаг при необходимости.
- **Боевые mission/offboard стейт-машины** (фаза 4).

## Пример использования (поток части A)

```
# Сид каталога (init_db): orlan-10, zala-421, supercam-350 (active=true).

GET /catalog/models
  → [{"code":"orlan-10","name":"Орлан-10","active":true}, ...]

POST /fleet/aircraft {"name":"Борт-1","model":"orlan-10"}
  → 200 {"id":"uav-ab12cd","name":"Борт-1","model":"orlan-10","status":"idle",...}

POST /fleet/aircraft {"name":"Борт-2","model":"mavic-3"}
  → 422 "модель не поддерживается"
```
