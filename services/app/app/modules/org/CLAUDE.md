# CLAUDE.md — модуль org

**Назначение.** Организационный слой: организация → персонал (капитаны/операторы) →
команды → парки (инвентарь по моделям каталога) → штучные дроны (ленивая
материализация) → группы. Смотрим от лица организации (вход по ключу).

**Расположение.** `services/app/app/modules/org/`

**БД.** Схема `org`, роль `org_role`, `session_dependency("org")`. Таблицы:
`organization`, `personnel` (role captain|operator), `team` (+`team_member`),
`park` (+`park_item` «модель→количество», `available_qty`), `drone` (штучный),
`group`. FK — только внутри схемы `org`; на каталог ссылка по `model_code` (без FK).

**Идентичность.** Заголовок `X-Access-Key` → `deps.current_actor` резолвит актора
(`org`/`captain`/`operator`). Гейты `require_org/captain/operator` → 403.
`resolve_actor` денормализует `actor_name` (имя персонала) в `Actor` для журнала аудита. Обработчики `claim/create_group/add_group_drones/draw_drones` эмиттят события в модуль `audit` (best-effort).

**Эндпоинты.** `/org/personnel`, `/org/parks`(+`/availability`), `/org/teams`,
`/org/teams/me/drones` (капитан забирает дроны, 409 при нехватке), `/org/drones`
(+`/{id}/claim`), `/org/groups`(+`/{id}/drones`). Неизвестный ключ → 401.

**Каталог.** `create_park` валидирует `model_code` под `catalog_role` отдельной
сессией (`catalog_service.is_supported`); неподдержанная модель → 422.

**Сид.** `service.seed_orgs` (6 демо-организаций с фиксированными `license_key`)
вызывается из `init_db`. Персонал/парки/команды — через API.

**Метрики.** `org_personnel_total{org,role}`, `org_drones_assigned_total{org}`,
`org_parks_available_total{org}` — выставляются на GET-списках.

**Инварианты.** Только схема `org` ролью `org_role`; чужие схемы не читаются;
cross-schema FK нет. Дрон здесь — инвентарная единица, не телеметрийный борт
`fleet.Aircraft` (свяжутся по ID позже).

**Файлы.** `models.py`, `schemas.py`, `deps.py`, `service.py`, `router.py`.
