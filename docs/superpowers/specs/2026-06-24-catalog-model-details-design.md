# Catalog: расширение модели справочными полями — Design

**Дата:** 2026-06-24
**Модуль:** `catalog` (`services/app/app/modules/catalog/`)
**Статус:** утверждён

## Проблема

Текущая `DroneModel` — минималистичный allowlist (`code` / `name` / `active`). Оператору
в панели нужна справочная информация о модели борта: описание, перечень бортовых модулей,
производитель и базовые характеристики. Данные **чисто справочные** (для человека), на
поведение системы не влияют.

## Решение

Дополнить `DroneModel` описательными полями. Каталог остаётся **read-only** (REST — только
`GET`), наполняется сидом в `init_db`. Никаких новых схем/ролей/эндпоинтов.

### Решения по дизайну (зафиксированы)

1. **Потребитель данных — оператор** (вариант A): поля справочные, строгая валидация не нужна.
2. **Структура — явные колонки** (вариант B), не один JSON-blob. Каждое поле видно в схеме.
3. **`modules` — нативный Postgres `ARRAY(String)` (`TEXT[]`)**, список названий модулей-строк
   без вложенной структуры. Не JSON.
4. **REST — только GET.** Запись (POST/PUT) намеренно вне scope; новая модель/правка описания =
   правка `SEED_MODELS` + редеплой.
5. **Сид — `ON CONFLICT (code) DO UPDATE`** (был `DO NOTHING`). Каталог read-only, единственный
   писатель — сид, поэтому upsert безопасен и гарантирует, что существующие строки получат
   новые описания при редеплое без сноса БД.

## Модель данных

`DroneModel` (схема `catalog`, таблица `drone_model`) — добавляются 5 опциональных колонок:

| Колонка | Тип SQLAlchemy | Nullable / default | Назначение |
|---|---|---|---|
| `code` | `String` PK | — | как есть |
| `name` | `String` | not null | как есть |
| `active` | `Boolean` | default `True` | как есть |
| `description` | `Text` | nullable | свободное описание борта |
| `modules` | `ARRAY(String)` | server_default `"{}"`, default `list` | список бортовых модулей |
| `manufacturer` | `String` | nullable | производитель |
| `range_km` | `Integer` | nullable | дальность, км |
| `payload_kg` | `Float` | nullable | полезная нагрузка, кг |

Все новые колонки опциональны → `create_all` на свежей БД создаёт таблицу целиком; существующие
строки (3 засеянные модели) совместимы.

## Компоненты

### `models.py`
`DroneModel` += `description`, `modules`, `manufacturer`, `range_km`, `payload_kg`.
`modules` через `from sqlalchemy import ARRAY` (или `dialects.postgresql.ARRAY`), `String`,
`server_default="{}"`, `default=list`.

### `schemas.py`
`DroneModelOut` += те же 5 полей: `description: str | None`, `modules: list[str]`,
`manufacturer: str | None`, `range_km: int | None`, `payload_kg: float | None`.
`from_attributes=True` уже есть. Это единственная схема — входных/CRUD-схем нет (REST read-only).

### `service.py`
- `SEED_MODELS` обогащается описательными полями для трёх моделей (Орлан-10, ZALA 421,
  Суперкам-350): `description`, `modules`, `manufacturer`, `range_km`, `payload_kg`.
- `seed_models`: `on_conflict_do_nothing` → `on_conflict_do_update` (upsert по `code`,
  обновляются описательные поля; `code` в SET не входит).
- `list_models` / `get_model` / `is_supported` — **без изменений**.

### Не трогаем
- `router.py` — GET-эндпоинты отдают всю модель, новые поля подхватываются `response_model`.
- `fleet` — без изменений (`is_supported` смотрит только на `active`).
- `infra/postgres/init.sql` — схема/роль/гранты `catalog` уже есть.
- `core/db.py` — проводка модуля и вызов сида уже есть.

## Применение изменений схемы

Alembic в проекте нет; таблицы создаются `Base.metadata.create_all` в `init_db`.
- **Свежая БД** — таблица создаётся со всеми колонками автоматически.
- **Существующая таблица (dev)** — `create_all` не делает `ALTER`; пересоздать БД/таблицу
  (dev-окружение). Данные описаний после этого подтянет сид (`DO UPDATE`).

## Тестирование (TDD, фейк-сессии, без живой БД)

- `test_catalog_models.py` — набор колонок `drone_model` включает новые 5; типы/nullable ключевых.
- `test_catalog_schemas.py` — `DroneModelOut.model_validate` отдаёт новые поля (включая `modules`
  как список и `None` для незаданных).
- `test_catalog_seed.py` — `SEED_MODELS` содержит `description`/`modules` для всех трёх моделей;
  сид использует upsert (число `execute` == числу моделей, `commit` вызван).
- Регрессия: весь набор `cd services/app && uv run pytest -q` зелёный.

## Документация

- `services/app/app/modules/catalog/CLAUDE.md` — описать новые поля и переход сида на `DO UPDATE`.

## Вне scope

- CRUD каталога / запись через REST.
- Структурированные «модули» (название+тип+описание) — сейчас просто список строк.
- `specs JSONB` для произвольных характеристик — отклонено в пользу явных колонок.
- Alembic-миграции.

## Стиль

Строго по корневому `CLAUDE.md`: комментарий 1–3 слова над функцией; один UPPERCASE-докстринг
3–5 слов в классе; пример использования в конце класса; type hints обязательны.
