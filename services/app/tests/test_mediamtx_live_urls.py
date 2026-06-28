import pytest

from app.modules.media import mediamtx


# Live-URL формируются по aircraft_id
@pytest.mark.asyncio
async def test_live_urls_format() -> None:
    whep, hls = await mediamtx.live_urls("uav-1")
    assert whep.endswith("/live/uav-1/whep")
    assert hls.endswith("/live/uav-1/index.m3u8")
