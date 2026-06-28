# CLAUDE.md — модуль coordination

**Назначение.** Координация роя: распределение задач/миссий по аппаратам, в перспективе — детекция конфликтов траекторий.

**Расположение.** `services/app/app/modules/coordination/`

**БД.** Не использует — состояние в памяти (dict `_TASKS`). Роль `coordination_role` заведена в `init.sql`, но не подключена; при появлении персистентности — добавить в `MODULE_DB`.

**Эндпоинты.**
- `POST /coordination/tasks` — назначить задачу (`TaskIn` aircraft_id, objective → `TaskOut`).
- `GET /coordination/tasks` — список задач роя.

**Метрики / RabbitMQ.** Не использует.

**Статус.** In-memory заглушка. Координация на масштаб роя / mesh — кандидат на вынос в `worker` и общение через RabbitMQ.

**Файлы.** `schemas.py`, `service.py`, `router.py`.
