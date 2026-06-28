import pytest

_PAYLOAD = {
    "aircraft_id": "uav-int", "org_id": "org-mchs", "team_id": "team-1",
    "bucket": "media-recordings", "s3_key": "uav-int/2026-06-26/seg-1.mp4",
    "started_at": "2026-06-26T10:00:00+00:00", "ended_at": "2026-06-26T10:00:30+00:00",
    "duration_s": 30, "size_bytes": 2048, "codec": "h264",
}


# Без секрета — 401
@pytest.mark.asyncio
async def test_register_requires_secret(client) -> None:
    resp = await client.post("/internal/media/recordings", json=_PAYLOAD)
    assert resp.status_code in (401, 422)


# Неверный секрет — 401
@pytest.mark.asyncio
async def test_register_bad_secret(client) -> None:
    resp = await client.post(
        "/internal/media/recordings", json=_PAYLOAD, headers={"X-Internal-Secret": "wrong"}
    )
    assert resp.status_code == 401


# Идемпотентность по s3_key
@pytest.mark.asyncio
async def test_register_idempotent(client, postgres_up) -> None:
    h = {"X-Internal-Secret": "media-internal-secret"}
    r1 = await client.post("/internal/media/recordings", json=_PAYLOAD, headers=h)
    r2 = await client.post("/internal/media/recordings", json=_PAYLOAD, headers=h)
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.json()["id"] == r2.json()["id"]
