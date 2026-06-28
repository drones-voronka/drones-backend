import pytest

from app.modules.media import service
from app.modules.media.schemas import StreamStateIn
from app.modules.org.deps import Actor


# Активный поток виден в скоупе команды
@pytest.mark.asyncio
async def test_stream_state_and_scope(postgres_up) -> None:
    from app.core.db import _sessionmakers

    async with _sessionmakers["media"]() as session:
        await service.set_stream_state(
            session,
            StreamStateIn(aircraft_id="uav-st", path="live/uav-st", org_id="org-st", team_id="team-1", state="active"),
        )

    async with _sessionmakers["media"]() as session:
        op_view = await service.list_streams(
            session, Actor(role="operator", org_id="org-st", personnel_id="p", team_id="team-1")
        )
        other = await service.list_streams(
            session, Actor(role="operator", org_id="org-st", personnel_id="p", team_id="team-2")
        )

    assert any(s.aircraft_id == "uav-st" and s.state == "active" for s in op_view)
    assert all(s.aircraft_id != "uav-st" for s in other)
