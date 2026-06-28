# CLAUDE.md — модуль routes

**Назначение.** Запись, хранение и реплей маршрутов/миссий. Маршрут — список waypoints (координаты + высота) для одного аппарата.

**Расположение.** `services/app/app/modules/routes/`

**БД.** Схема `routes`, роль `routes_role`, через `session_dependency("routes")`. Таблица `route` (модель `Route`): `id` (PK, str), `aircraft_id`, `name`, `waypoints` (JSON, default `[]`), `created_at`.

**Эндпоинты.**
- `POST /routes` — запись (`RouteIn` → `RouteOut`).
- `GET /routes` — список.
- `GET /routes/{route_id}/replay` — выдать маршрут для реплея.

**Метрики / RabbitMQ.** Не использует.

**Инварианты.** Только схема `routes` своей ролью `routes_role`. Привязка к борту — по `aircraft_id` (без FK на схему `fleet`).

**Файлы.** `models.py`, `schemas.py`, `service.py`, `router.py`.
