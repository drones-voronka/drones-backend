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
limit/offset`), `GET /audit/{event_id}` (404). Гейт `require_viewer` — `org` или
`captain`, иначе 403. Скоуп: орг → `org_id`; капитан → `team_id` +
`actor_role='operator'`.

**Запись.** `service.record(actor, action, target_type, target_id, meta)` —
своя `audit_role`-сессия через `core.db.session_scope("audit")`; ошибка
логируется + метрика `audit_emit_failures_total`, наружу не бросается.

**Метрики.** `audit_events_total{action,actor_role}`,
`audit_emit_failures_total`.

**Инварианты.** Только схема `audit` ролью `audit_role`; чужие схемы не читает.

**Файлы.** `models.py`, `schemas.py`, `deps.py`, `service.py`, `router.py`.
