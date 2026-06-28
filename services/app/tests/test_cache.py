import pytest

from app.core.cache import StateCache


# Кэш состояния
@pytest.mark.asyncio
async def test_roundtrip(redis_up: None) -> None:
    cache = StateCache()
    aircraft_id = "uav-test-roundtrip"
    try:
        await cache.set_state(aircraft_id, {"aircraft_id": aircraft_id, "source": "TRN"})
        got = await cache.get_state(aircraft_id)
        assert got is not None
        assert got["source"] == "TRN"
        states = await cache.list_states()
        assert any(s.get("aircraft_id") == aircraft_id for s in states)
    finally:
        await cache.delete_state(aircraft_id)
        await cache.close()
