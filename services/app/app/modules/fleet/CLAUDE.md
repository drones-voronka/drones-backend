# CLAUDE.md — модуль fleet

**Назначение.** Реестр воздушных судов (БПЛА): регистрация, статус полёта, выбранный источник навигации (GNSS/TRN), время последнего контакта.

**Расположение.** `services/app/app/modules/fleet/`

**БД.** Схема `fleet`, роль `fleet_role`, через `session_dependency("fleet")`. Таблица `aircraft` (модель `Aircraft`): `id` (PK, str), `name`, `model` (модель из каталога), `status` (default `idle`), `nav_source` (default `GNSS`), `last_seen`.

**Эндпоинты.**
- `POST /fleet/aircraft` — регистрация (`AircraftIn` → `AircraftOut`); модель проверяется по каталогу через отдельную `catalog`-сессию, неподдерживаемая → **422**.
- `GET /fleet/aircraft` — список.
- `GET /fleet/aircraft/{aircraft_id}` — по ID (404 если нет).
- `PATCH /fleet/aircraft/{aircraft_id}/status` — смена статуса/источника навигации.

**Метрики.** Выставляет `aircraft_online_total` при выдаче списка.

**RabbitMQ.** Не использует.

**Инварианты.** Только схема `fleet` своей ролью `fleet_role`; не читать чужие схемы; связи с другими модулями — по `aircraft_id`, без FK. Проверка модели идёт под `catalog_role` в схеме `catalog` (отдельная сессия), вставка борта — под `fleet_role`; cross-schema FK нет — изоляция держится.

**Файлы.** `models.py` (таблица), `schemas.py` (Pydantic), `service.py` (логика), `router.py` (эндпоинты).
