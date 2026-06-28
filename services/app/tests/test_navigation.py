import numpy as np
import pytest
from httpx import AsyncClient

from app.core.cache import StateCache


# Оценка пишет в кэш
@pytest.mark.asyncio
async def test_estimate_writes_cache(client: AsyncClient, redis_up: None) -> None:
    aircraft_id = "uav-test-estimate"
    payload = {
        "aircraft_id": aircraft_id,
        "baro_alt": 1200,
        "radar_alt": 300,
        "heading_imu": 90,
        "speed_imu": 40,
        "gnss_available": False,
    }
    resp = await client.post("/navigation/estimate", json=payload)
    assert resp.status_code == 200
    assert resp.json()["source"] == "TRN"

    cache = StateCache()
    try:
        state = await cache.get_state(aircraft_id)
        assert state is not None
        assert state["aircraft_id"] == aircraft_id
        assert state["source"] == "TRN"
    finally:
        await cache.delete_state(aircraft_id)
        await cache.close()


# Эндпоинт релокализации
@pytest.mark.asyncio
async def test_relocalize_endpoint(client: AsyncClient, qdrant_up: None) -> None:
    from app.modules.navigation.terrain import terrain_index

    rng = np.random.default_rng(7)
    cols, length = 120, 64
    cc = np.arange(cols)
    dem = np.stack(
        [np.sin(cc * (0.15 + 0.01 * r)) + rng.normal(0, 0.15, cols) for r in range(20)]
    )
    original = terrain_index.collection
    terrain_index.collection = "test_relocalize_ep"
    try:
        await terrain_index.build(dem, length=length, step=4)
        profile = dem[5, 8 : 8 + length].tolist()
        resp = await client.post("/navigation/relocalize", json={"profile": profile, "k": 3})
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 1
        assert "lat" in data[0] and "lon" in data[0] and "score" in data[0]
    finally:
        await terrain_index.drop(terrain_index.collection)
        terrain_index.collection = original
