import pytest

from app.modules.media import service
from app.modules.media.schemas import StreamStateIn
from app.modules.org.deps import Actor

_ACTOR = Actor(role="operator", org_id="org-lv", personnel_id="p", team_id="team-1", actor_name="Опер")


# Сброс пула между тестами
@pytest.fixture(autouse=True)
async def _dispose_media_engine():
    from app.core.db import _engines
    await _engines["media"].dispose()
    yield
    await _engines["media"].dispose()


# Активный борт в скоупе — отдаёт URL
@pytest.mark.asyncio
async def test_live_urls_active(postgres_up) -> None:
    from app.core.db import _sessionmakers

    async with _sessionmakers["media"]() as session:
        await service.set_stream_state(
            session,
            StreamStateIn(aircraft_id="uav-lv", path="live/uav-lv", org_id="org-lv", team_id="team-1", state="active"),
        )
    async with _sessionmakers["media"]() as session:
        urls = await service.live_urls(session, _ACTOR, "uav-lv")
    assert urls is not None and urls.whep_url.endswith("/live/uav-lv/whep")


# Чужой борт — None
@pytest.mark.asyncio
async def test_live_urls_out_of_scope(postgres_up) -> None:
    from app.core.db import _sessionmakers

    async with _sessionmakers["media"]() as session:
        urls = await service.live_urls(session, _ACTOR, "uav-unknown")
    assert urls is None


# Активный борт чужой команды — None
@pytest.mark.asyncio
async def test_live_urls_cross_team(postgres_up) -> None:
    from app.core.db import _sessionmakers

    async with _sessionmakers["media"]() as session:
        await service.set_stream_state(
            session,
            StreamStateIn(aircraft_id="uav-lv2", path="live/uav-lv2", org_id="org-lv", team_id="team-1", state="active"),
        )
    other_team = Actor(role="operator", org_id="org-lv", personnel_id="p2", team_id="team-2", actor_name="Чужой")
    async with _sessionmakers["media"]() as session:
        urls = await service.live_urls(session, other_team, "uav-lv2")
    assert urls is None


# Неактивный борт в скоупе — None
@pytest.mark.asyncio
async def test_live_urls_inactive(postgres_up) -> None:
    from app.core.db import _sessionmakers

    async with _sessionmakers["media"]() as session:
        await service.set_stream_state(
            session,
            StreamStateIn(aircraft_id="uav-lv-idle", path="live/uav-lv-idle", org_id="org-lv", team_id="team-1", state="idle"),
        )
    async with _sessionmakers["media"]() as session:
        urls = await service.live_urls(session, _ACTOR, "uav-lv-idle")
    assert urls is None
