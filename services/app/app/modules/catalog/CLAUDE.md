# CLAUDE.md — модуль catalog (что здесь происходит)

**Назначение.** Справочник **поддерживаемых моделей дронов** (allowlist). Модель — ярлык
(`code`/`name`/`active`); все модели по MAVLink одинаковы. Список нужен, чтобы `fleet`
отклонял регистрацию борта с неразрешённой моделью. Помимо allowlist, модель несёт справочные поля для оператора: `description`,
`modules` (`TEXT[]`), `manufacturer`, `range_km`, `payload_kg` — чисто информационные,
на поведение системы не влияют.

**Схема/роль.** Своя схема `catalog`, роль `catalog_role` (schema-per-module, ролевая
изоляция). `MODULE_DB["catalog"]` — в `core/db.py`.

**Наполнение — сид + только чтение.** Стартовый список моделей засевается в `init_db`
приложения (`service.seed_models`, upsert `ON CONFLICT (code) DO UPDATE` — каталог read-only, единственный писатель сид). REST — только
`GET /catalog/models` и `GET /catalog/models/{code}`. Новая поддерживаемая модель =
правка `SEED_MODELS` + редеплой (CRUD каталога намеренно вне scope).

**Интеграция с fleet.** `fleet.register` инъектит сессию `catalog` и зовёт
`service.is_supported(catalog_session, code)` под `catalog_role`; вставка борта — под
`fleet_role`. Неподдерживаемая/неактивная модель → `fleet.UnsupportedModel` → HTTP 422.
Кросс-схемных FK нет — изоляция держится.

**Файлы.** `models.py` (`DroneModel`), `schemas.py` (`DroneModelOut`), `service.py`
(`list_models`/`get_model`/`is_supported`/`seed_models` + `SEED_MODELS`), `router.py`
(GET-эндпоинты).

**Стиль.** Комментарии — по корневому `CLAUDE.md`.
