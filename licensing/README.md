# Лицензионный сервер (вендорская сторона)

Самодостаточный сервис: выдаёт ключи организациям и онлайн подтверждает лицензии GCS.
Не зависит от кода GCS. БД — SQLite по умолчанию.

## Поднять локально

    uv sync
    uv run python -m licensing.keygen --out-dir keys   # пара Ed25519
    cp .env.example .env                                # выставить ADMIN_TOKEN
    uv run uvicorn licensing.main:app --port 8100

Публичный ключ `keys/public.pem` отдаётся в GCS (env `LICENSE_PUBLIC_KEY`).
Приватный `keys/private.pem` остаётся только здесь.

## Выдать ключ организации

    curl -X POST localhost:8100/admin/licenses \
      -H "X-Admin-Token: $ADMIN_TOKEN" \
      -H "Content-Type: application/json" \
      -d '{"org_id":"org-mchs","org_name":"МЧС"}'

Ответ содержит `key` — его вставляют в GCS как `LICENSE_KEY`.

## Отозвать ключ

    curl -X POST localhost:8100/admin/licenses/<KEY>/revoke -H "X-Admin-Token: $ADMIN_TOKEN"

## Эндпоинты

- `POST /admin/licenses` — создать (нужен `X-Admin-Token`).
- `GET  /admin/licenses` — список.
- `POST /admin/licenses/{key}/revoke` — отозвать.
- `POST /activate {key}` — публичный; активный → подписанный JWT, отозван → 403, неизвестный → 404.
- `GET  /healthz`, `GET /metrics`.
