# Дизайн: интеграция Alembic (миграции БД)

Дата: 2026-06-24
Статус: согласовано, готово к плану

## Проблема

Схема БД сейчас создаётся в рантайме через `Base.metadata.create_all` внутри
`init_db()` (`services/app/app/core/db.py`). Это не даёт версионирования схемы,
безопасных инкрементальных изменений, отката и воспроизводимости. Нужно закрепить
в проекте Alembic как единственный механизм управления DDL.

## Жёсткие инварианты проекта (не нарушать)

- **schema-per-module + ролевая изоляция.** Каждый модуль ходит в БД своей login-ролью
  Postgres; у роли `CREATE` только на свою схему. Никаких cross-schema FK.
- Схемы и роли создаёт `infra/postgres/init.sql` один раз на свежем томе
  (`docker-entrypoint-initdb.d`). Миграции схемы **не** создают.
- `MODULE_DB` (`app.core.db`) — единственный источник правды:
  `{модуль: (роль, пароль, схема)}`. Активны `fleet`, `routes`, `commands`, `catalog`.

## Объём начальных миграций (текущие модели)

| Модуль   | Схема      | Таблица       |
|----------|------------|---------------|
| fleet    | `fleet`    | `aircraft`    |
| routes   | `routes`   | `route`       |
| commands | `commands` | `command_log` |
| catalog  | `catalog`  | `drone_model` |

## Решения (согласовано)

1. **Топология — per-module, изолированно.** Один пакет `alembic/`, но история версий
   разделена по модулям: своя ветка ревизий, своя version-таблица в своей схеме,
   upgrade под ролью модуля. Полностью повторяет логику `init_db()` и сохраняет
   ролевую изоляцию.
2. **DDL — в миграциях, справочные данные — в сиде.** Из `init_db()` убираем
   `create_all`; идемпотентный `seed_models` (upsert SEED_MODELS) остаётся на старте
   приложения. Чёткое разделение: схема — Alembic, данные — сид.
3. **Запуск — entrypoint перед uvicorn.** `docker-entrypoint.sh` ждёт Postgres, катит
   `alembic -n <module> upgrade head` по всем модулям, затем `exec uvicorn`.

## Архитектура

### Раскладка файлов (`services/app/`)

```
alembic.ini                       # секции [fleet] [routes] [commands] [catalog]
alembic/
  env.py                          # единый async, параметризуется -n <module>
  script.py.mako
  versions/
    fleet/0001_init_aircraft.py
    routes/0001_init_route.py
    commands/0001_init_command_log.py
    catalog/0001_init_drone_model.py
docker-entrypoint.sh
```

### `alembic.ini`

- Общий `[alembic]`: `script_location = alembic`, общие настройки логирования.
- По секции на модуль; в каждой только `version_locations = %(here)s/alembic/versions/<module>`.
- `sqlalchemy.url` в ini **не задаётся** — DSN берётся из `MODULE_DB` в `env.py`
  (без дублирования секретов/ролей).

### `alembic/env.py` (async, per-module)

- `module = config.config_ini_section` (значение из `-n <module>`; для дефолтного
  `alembic` — ошибка с понятным сообщением «укажите -n <module>»).
- `role, password, schema = MODULE_DB[module]`; движок — `create_async_engine`
  по тому же `_dsn(role, password)`, что и в `app.core.db`.
- `target_metadata` = таблицы **только своей схемы**
  (`[t for t in Base.metadata.tables.values() if t.schema == schema]` через отдельный
  `MetaData`, либо фильтр `include_object` по `schema`).
- `context.configure(..., version_table="alembic_version",
  version_table_schema=schema, include_schemas=True, include_object=<только своя схема>)`.
- Online-режим: `connectable.connect()` → `connection.run_sync(do_run_migrations)`
  (async-паттерн Alembic). Offline-режим поддержать стандартно.

### Начальные миграции

- По одной на модуль, `down_revision = None`, создают **одну** таблицу под текущую
  модель (`op.create_table(..., schema="<schema>")`). Схему не создают (она из
  `init.sql`). Содержимое сверяется с моделями (раздел «Тестирование»).
- Допустимо сгенерировать автогеном против поднятого Postgres и затем вычитать diff,
  либо написать руками по моделям — результат один и тот же, ревизия ревьюится.

### Изменения в коде/инфраструктуре

- `services/app/pyproject.toml` — добавить `alembic` (версия, совместимая с
  SQLAlchemy 2.0.36; async-движок asyncpg).
- `services/app/app/core/db.py` — `init_db()`: убрать цикл `create_all`; оставить
  импорт моделей не требуется для сида (нужен только catalog), но `seed_models`
  сохранить. Функция продолжает звать `seed_models` под ролью `catalog`.
- `services/app/docker-entrypoint.sh` (новый, исполняемый):
  ожидание доступности Postgres → `for m in fleet routes commands catalog:
  alembic -n $m upgrade head` (fail-fast) → `exec uv run uvicorn ...`.
- `services/app/Dockerfile` — `CMD`/`ENTRYPOINT` на `docker-entrypoint.sh`.
- Документация: `docs/runbook.md` (создание/накат миграций, базлайн на старом томе),
  `docs/decisions.md` (почему per-module), обновить `services/app/app/core/CLAUDE.md`.

## Поток на старте контейнера

```
docker compose up
  → postgres healthy (depends_on уже настроен)
  → entrypoint: ждёт PG → upgrade head по каждому модулю
       (под ролью модуля; alembic_version в схеме модуля)
  → exec uvicorn
  → lifespan init_db(): только seed_models (catalog upsert) + коннекты
```

## Существующие тома (миграция перехода)

На текущих dev-томах таблицы уже созданы прежним `create_all`, но `alembic_version`
ещё нет. Разовый шаг при первом переходе на Alembic:

```
alembic -n <module> stamp head   # пометить базовую ревизию без повторного DDL
```

На свежем томе — обычный `upgrade head` создаёт таблицы. Шаг описывается в runbook.

## Тестирование

- **Гард «миграции == модели».** После `upgrade head` автоген не выдаёт изменений
  (схема в БД совпадает с моделями SQLAlchemy) — ловит дрейф моделей и миграций.
- **Round-trip.** `upgrade head` → `downgrade base` проходит чисто. Оба теста — под
  guard'ом доступности Postgres на 5433 (паттерн `postgres_up`), skip без него.
- **Регресс существующих тестов.** Все `*_service` тесты используют `_FakeSession`
  (реальной БД не трогают). Два smoke-теста (`test_fleet_list`, `test_routes_list`)
  уже сейчас полагаются на внешне-мигрированный Postgres — `init_db()` в тестах не
  вызывается (ASGITransport не запускает lifespan), поэтому удаление `create_all`
  их не ломает.

## Вне объёма (YAGNI)

- Миграции для модулей без БД (`navigation`, `coordination`) — добавятся, когда у них
  появятся таблицы.
- Авто-генерация ревизий в CI, отдельный migrate-сервис, мульти-реплика-блокировки —
  не сейчас (один инстанс app).
- Перенос SEED_MODELS в data-миграцию — отклонено: сид остаётся идемпотентным upsert'ом.
