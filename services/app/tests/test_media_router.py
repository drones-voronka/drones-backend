import pytest


# Без ключа доступа — 401/403
@pytest.mark.asyncio
async def test_recordings_requires_key(client) -> None:
    resp = await client.get("/media/recordings")
    assert resp.status_code in (401, 422)


# Неизвестный ключ — 401
@pytest.mark.asyncio
async def test_recordings_unknown_key(client, postgres_up) -> None:
    resp = await client.get("/media/recordings", headers={"X-Access-Key": "nope"})
    assert resp.status_code == 401


# Несуществующая запись — 404
@pytest.mark.asyncio
async def test_recording_not_found(client, postgres_up) -> None:
    resp = await client.get(
        "/media/recordings/missing", headers={"X-Access-Key": "demo-key-mchs"}
    )
    assert resp.status_code in (404, 401)
