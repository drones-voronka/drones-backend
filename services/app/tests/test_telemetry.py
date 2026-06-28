import pytest

from app.core.cache import StateCache
from app.modules.telemetry.router import snapshot


# Снимок из кэша
@pytest.mark.asyncio
async def test_snapshot_reflects_cache(redis_up: None) -> None:
    cache = StateCache()
    aircraft_id = "uav-test-snapshot"
    try:
        await cache.set_state(aircraft_id, {"aircraft_id": aircraft_id, "source": "TRN"})
        states = await snapshot()
        assert any(s.get("aircraft_id") == aircraft_id for s in states)
    finally:
        await cache.delete_state(aircraft_id)
        await cache.close()
