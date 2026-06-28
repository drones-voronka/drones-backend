# CLAUDE.md — ядро (core)

**Назначение.** Общая инфраструктура монолита: конфиг, доступ к БД с изоляцией по ролям, публикация в RabbitMQ, метрики Prometheus, сборка FastAPI-приложения.

**Расположение.** `services/app/app/core/`

## Файлы
- **`config.py`** — `Settings(BaseSettings)` из окружения (`.env`): `postgres_host/port/db`, `redis_url`, `rabbitmq_url`, `qdrant_url`. Глобальный `settings`.
- **`db.py`** — `Base(DeclarativeBase)`; карта `MODULE_DB = {модуль: (роль, пароль, схема)}`; на каждый модуль свой `AsyncEngine`; `session_dependency(module)` → FastAPI-зависимость; `session_scope(module)` → async-контекст-менеджер сессии для внутренней (не-DI) записи — вызывающий сам делает `await session.commit()` (авто-коммита нет), используется модулем `audit` для best-effort записи; `init_db()` — стартовый сид каталога (`seed_models`) и организаций (`seed_orgs`); схему БД ведёт **Alembic** (`services/app/alembic/`, миграции на старте катит `docker-entrypoint.sh`). `dispose_db()`.
- **`messaging.py`** — `Publisher` (`connect`/`publish`/`close`) с robust-подключением и persistent-доставкой; глобальный `publisher`.
- **`cache.py`** — `StateCache` (Redis, ленивый `redis.asyncio`): кэш горячего nav-состояния по ключу `nav:state:{aircraft_id}` (TTL 30 c). Методы `set_state`/`get_state`/`list_states`/`delete_state`/`connect`/`close`; глобальный `state_cache`. Пишет `navigation.estimate`, читает `telemetry`-WS.
- **`metrics.py`** — метрики Prometheus: `nav_position_error_meters`, `nav_solution_confidence`, `aircraft_online_total`, `gnss_loss_events_total`, `commands_dispatched_total`.
- **`main.py`** — FastAPI «Полёт вслепую — GCS API»; lifespan (`init_db`+`publisher.connect`+`state_cache.connect`+`terrain_index.build_demo` → `state_cache.close`+`terrain_index.close`+`publisher.close`+`dispose_db`); роутеры всех модулей; `GET /health`, `GET /metrics`, `GET /` → `/docs`.

## Инварианты
- **Изоляция по ролям.** Каждый модуль ходит в БД своей login-ролью Postgres. Новый модуль с БД → добавить запись в `MODULE_DB` и его роль в `infra/postgres/init.sql`. Никаких cross-schema FK — ссылки по ID.
- **Сейчас в `MODULE_DB` активны `fleet`, `routes`, `commands`, `catalog`, `org`, `audit`.** Роли `navigation_role`, `coordination_role` заведены в `init.sql`, но в коде не подключены — подключать по мере появления таблиц.
- Схему БД ведёт Alembic (ветка версий на модуль, `alembic_version` в схеме модуля, миграции под ролью модуля). Новая таблица = новая модель + `alembic -n <module> revision --autogenerate` + миграция. `init_db()` отвечает только за сид.

## Стиль кода
Строгий: см. корневой `CLAUDE.md` (комментарии 1–3 слова над функцией, один UPPERCASE-докстринг в классе, пример в конце класса).
