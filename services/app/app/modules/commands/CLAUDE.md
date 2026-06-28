# CLAUDE.md — модуль commands

**Назначение.** Публикатор команд оператора аппаратам: валидация под конкретную команду,
аудит в БД, публикация в шину для доставки на борт mavlink-bridge.

**Расположение.** `services/app/app/modules/commands/`

**БД.** Схема `commands`, роль `commands_role`, через `session_dependency("commands")`.
Таблица `command_log` (модель `CommandLog`): `command_id` (PK), `aircraft_id`, `command`,
`params` (JSONB), `status` (`queued`), `created_at`. Без cross-schema FK — связь с fleet по `aircraft_id`.

**Эндпоинты.**
- `POST /commands` требует `X-Access-Key` оператора (`require_operator`); после публикации эмиттит `command.send` в `audit`. Без ключа → 422. Тело: `CommandIn → CommandAck`; `502` если шина недоступна.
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
