# Дизайн: app-публикатор команд (фаза 2)

**Дата:** 2026-06-23
**Статус:** утверждён к реализации
**Связанные:** mavlink-bridge швы `2026-06-23-mavlink-bridge-seams-design.md` (фаза 1), decision #1 (модульный монолит), #5 (ingestion — тупой пайп), #9 (gRPC только для синхронного control)
**Ветка:** `feat/app-commands-publisher`

## Цель

Фаза 2 дорожной карты mavlink-bridge: замкнуть end-to-end путь команд оператора.
Эволюция существующей fire-and-publish заглушки `services/app/app/modules/commands/`
в **валидирующий, персистентный публикатор**: оператор → REST → валидация под
конкретную команду → запись в аудит (схема `commands`, роль `commands_role`) →
публикация в очередь `commands.mavlink`, которую слушает bridge.

Подключает инвариант schema-per-module + role-isolation к модулю `commands`
(роль `commands_role` уже заведена в `infra/postgres/init.sql`, но в коде не подключена).

## Контекст и расхождения, которые закрываем

Текущая заглушка (`commands/service.py`):
- публикует в `commands.outbound`, тогда как bridge консьюмит `commands.mavlink` — **рассинхрон очереди**;
- словарь команд в `schemas.py` (`takeoff|land|goto|rtl|hold`) не совпадает с тем, что bridge умеет после фазы 1 (`arm/disarm/takeoff/land/return/goto` + `mission_*`/`offboard_*`/`param_*`);
- БД не использует — аудита нет.

## Решения (зафиксировано в брейнсторме)

1. **Очередь — `commands.mavlink`** (имя зафиксировано фазой 1; app публикует прямо в неё через `publisher.publish`, default exchange).
2. **Валидация — полная по-командно** (Pydantic-модель params под каждую команду); невалид → `422`, без публикации и без записи.
3. **Аудит — пишем** в схему `commands` через `commands_role` (таблица `command_log`, статус `queued`).
4. **Read-API** — `POST` + `GET` список + `GET` по id.
5. **Транспорт — REST** (async fire-and-publish; gRPC не нужен по decision #9).

## Файлы

```
services/app/app/modules/commands/
  validation.py   # НОВЫЙ: реестр param-моделей + validate_command (чистое ядро, главный тест)
  models.py       # НОВЫЙ: CommandLog (схема commands)
  schemas.py      # МОДИФ: CommandIn, CommandAck, CommandRecord
  service.py      # МОДИФ: dispatch/list_commands/get_command
  router.py       # МОДИФ: POST + GET список + GET по id
  CLAUDE.md       # МОДИФ
services/app/app/core/db.py   # МОДИФ: +"commands" в MODULE_DB, импорт моделей в init_db()
services/app/tests/           # тесты валидации/сервиса/роутера
```

`infra/postgres/init.sql` **не меняется** — схема `commands`, роль `commands_role`
(пароль `commands`) и гранты уже заведены.

## Словарь команд и валидация (ядро `validation.py`)

`validate_command(command: str, params: dict) -> dict` — чистая функция: ищет модель в
реестре, валидирует params, возвращает нормализованный dict; неизвестная команда →
`UnknownCommand`; несоответствие params → pydantic `ValidationError`. Все param-модели —
`extra="forbid"` (лишние поля отклоняются).

| command | params-модель |
|---|---|
| `arm`, `disarm`, `takeoff`, `land`, `return`, `mission_start`, `mission_pause`, `mission_clear`, `offboard_start`, `offboard_stop`, `param_get_all` | пустая (params `{}`) |
| `goto` | `{lat: float, lon: float, alt: float, yaw: float}` |
| `offboard_position`, `offboard_velocity` | `{north: float, east: float, down: float, yaw: float}` |
| `mission_upload` | `{waypoints: list[{lat: float, lon: float, alt: float, speed?: float}]}` (непустой список) |
| `param_set` | `{name: str, value: float \| int \| bool}` |
| `param_get` | `{name: str, type?: str}` |

Словарь — единый источник истины модуля; синхронизирован с `commands._HANDLERS`
mavlink-bridge.

## Таблица аудита (`commands.command_log`, роль `commands_role`)

```
command_id   str         PK   (cmd-xxxxxxxx)
aircraft_id  str
command      str
params       JSONB
status       str              (queued)
created_at   timestamptz      server_default now()
```

Без cross-schema FK — связь с `fleet.aircraft` по `aircraft_id` (инвариант role-isolation).
`__table_args__ = {"schema": "commands"}`.

## Поток и порядок (persist-then-publish)

```
POST /commands
  → validate_command(command, params)            # 422 при невалиде, дальше не идём
  → command_id = "cmd-" + uuid8
  → INSERT command_log(status="queued")          # commands_role
  → publisher.publish("commands.mavlink", JSON)  # {command_id, aircraft_id, command, params}
  → commands_dispatched_total[command] += 1       # только после успешной публикации
  → CommandAck(command_id, aircraft_id, command, accepted=True)
```

Порядок persist-then-publish: аудит фиксирует **намерение**. Если `publish` падает —
`502`, строка остаётся `queued` (запись попытки сохранена; ретрай — будущая фаза).

## Эндпоинты

- `POST /commands` — `CommandIn{aircraft_id, command, params?}` → `CommandAck{command_id, aircraft_id, command, accepted}`; `422` на невалидную команду/params.
- `GET /commands?aircraft_id=<опц>` — `list[CommandRecord]`, фильтр по борту опционален, сортировка по `created_at` убыв.
- `GET /commands/{command_id}` — `CommandRecord`; `404` если нет.

`CommandRecord` = `{command_id, aircraft_id, command, params, status, created_at}`.

## Ошибки / устойчивость

- Неизвестная команда / битые params → `422`, без записи и публикации.
- `publish` упал после записи → `502`, строка `queued` (намерение зафиксировано).
- `GET /{id}` не найдено → `404`.
- Модуль ходит в БД только своей ролью `commands_role`, только схема `commands`,
  чужие схемы не читает.

## Тесты (TDD, за моками; Postgres/RabbitMQ не поднимаем в юнитах)

- **`validation.py`** — table-driven: каждая команда с валидными params; невалидные
  (нет поля, неверный тип, лишнее поле при `extra="forbid"`); неизвестная команда →
  `UnknownCommand`; no-param команды принимают `{}` и отклоняют непустые лишние поля;
  `mission_upload` отклоняет пустой список.
- **`service.dispatch`** — мок `publisher` + мок/фейк сессии: пишет `command_log(queued)`,
  публикует в `commands.mavlink` корректное тело, инкрементит метрику; на невалидной
  команде не пишет и не публикует.
- **`service.list_commands`/`get_command`** — выборка с фильтром и по id.
- **`router`** — `422` на мусор, happy-path `200` (override `session_dependency` +
  мок publisher), `404` для отсутствующего id.

## Стиль

Строгий по корневому `CLAUDE.md`: над функцией/методом 1–3 слова по-русски; один
UPPERCASE 3–5 слов докстринг в классе; пример использования в конце класса; type hints
обязательны.

## Вне scope (фазы 3–4)

- Обратный канал статусов с борта (`executed`/`failed`) — нужен мониторинг bridge (фаза 4).
- Пул `mavsdk_server` на рой, маршрутизация по `aircraft_id` (фаза 3).
- gRPC-граница `operator→app` (по decision #9 — не требуется).
- Ретрай/outbox при недоступности шины (запись остаётся `queued`).

## Пример использования (поток фазы 2)

```
# оператор:
POST /commands {"aircraft_id":"uav-1","command":"goto",
                "params":{"lat":61.0,"lon":69.0,"alt":100.0,"yaw":0.0}}
→ 200 {"command_id":"cmd-1a2b3c4d","aircraft_id":"uav-1","command":"goto","accepted":true}
  # строка commands.command_log(status=queued); тело в commands.mavlink → bridge → борт

POST /commands {"aircraft_id":"uav-1","command":"goto","params":{"lat":61.0}}
→ 422  # нет lon/alt/yaw — не публикуется

GET /commands?aircraft_id=uav-1 → [{command_id, command, status, created_at, ...}]
GET /commands/cmd-1a2b3c4d      → одна запись (404 если нет)
```
