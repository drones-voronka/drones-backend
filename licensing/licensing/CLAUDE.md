# CLAUDE.md — лицензионный сервер (вендор)

**Назначение.** Самодостаточный вендорский сервис: выдаёт ключи организациям и
онлайн подтверждает лицензии GCS. Нулевая кодовая связность с `services/app`.

**Расположение.** `licensing/` (корень репо, вне `services/`).

**БД.** SQLite (`aiosqlite`) по умолчанию, DSN в `DATABASE_URL`. Таблица `license`
(`key`, `org_id`, `org_name`, `status` active|revoked, `created_at`, `revoked_at`).
Таблицы создаёт `init_db` на старте (без Alembic).

**Крипто.** Ed25519. Приватный ключ (`PRIVATE_KEY_PATH`) только здесь; публичный
отдаётся в GCS. Токен — JWT `alg=EdDSA`, claims `sub`/`org_name`/`iat`/`exp`
(`exp = iat + GRACE_TTL`), заголовок `kid=v1`.

**Эндпоинты.** `POST/GET /admin/licenses`, `POST /admin/licenses/{key}/revoke`
(гейт `X-Admin-Token`); `POST /activate` (публичный: active→JWT, revoked→403,
unknown→404); `GET /healthz`, `GET /metrics`.

**Файлы.** `config.py`, `keygen.py`, `signing.py`, `db.py`, `models.py`,
`schemas.py`, `service.py`, `deps.py`, `router.py`, `main.py`.

**Поднять.** `uv sync` → `uv run python -m licensing.keygen` →
`uv run uvicorn licensing.main:app --port 8100`. См. `README.md`.
