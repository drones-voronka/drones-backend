# docs/ — карта знаний

| Файл | Содержимое |
|---|---|
| `architecture.md` | Модульный монолит, schema-per-module + ролевая изоляция, Go/Python-split, карта модулей |
| `domain.md` | TRN, частичный фильтр, Qdrant, глоссарий |
| `runbook.md` | Поднять стек, порты, креды, негативный тест изоляции |
| `decisions.md` | Журнал архитектурных решений (ADR-lite) |

## Активные модули и инварианты

| Модуль | Схема | Роль | Вход |
|---|---|---|---|
| fleet | fleet | fleet_role | внутренний |
| routes | routes | routes_role | внутренний |
| catalog | catalog | catalog_role | внутренний |
| org | org | org_role | заголовок `X-Access-Key` |

**Инварианты (нельзя нарушать):**
- Каждый модуль читает/пишет только в свою схему своей Postgres-ролью.
- Cross-schema FK запрещены — ссылки по `ID` (в т.ч. `org` ссылается на каталог по `model_code`, без FK).
- `org_role` не имеет грантов на схемы `fleet`, `catalog`, `routes` — изоляция проверяется негативным тестом `tests/test_org_isolation.py`.
- Дрон в `org` — инвентарная единица; телеметрийный борт живёт в `fleet.Aircraft` (связь по ID — будущая работа).
