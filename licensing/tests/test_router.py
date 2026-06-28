import jwt
from pathlib import Path

_ADMIN = {"X-Admin-Token": "test-admin"}


# Полный цикл
async def test_full_flow(client) -> None:
    created = await client.post("/admin/licenses", json={"org_id": "org-1", "org_name": "Орг"}, headers=_ADMIN)
    assert created.status_code == 200
    key = created.json()["key"]

    activated = await client.post("/activate", json={"key": key})
    assert activated.status_code == 200
    pub = Path("keys/test_public.pem").read_text()
    claims = jwt.decode(activated.json()["license"], pub, algorithms=["EdDSA"])
    assert claims["sub"] == "org-1"

    revoked = await client.post(f"/admin/licenses/{key}/revoke", headers=_ADMIN)
    assert revoked.status_code == 200

    again = await client.post("/activate", json={"key": key})
    assert again.status_code == 403


# Неизвестный ключ
async def test_activate_unknown(client) -> None:
    resp = await client.post("/activate", json={"key": "нет-такого"})
    assert resp.status_code == 404


# Админ без токена
async def test_admin_requires_token(client) -> None:
    resp = await client.post("/admin/licenses", json={"org_id": "x", "org_name": "y"})
    assert resp.status_code in (401, 403, 422)


# Живость
async def test_healthz(client) -> None:
    resp = await client.get("/healthz")
    assert resp.status_code == 200
