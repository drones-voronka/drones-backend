import pytest

from app.modules.media import service
from app.modules.org.deps import Actor


# Капитан без команды — пустой список без запроса к БД
@pytest.mark.asyncio
async def test_list_recordings_no_team_returns_empty() -> None:
    class _BoomSession:
        async def execute(self, *_a, **_kw):
            raise AssertionError("execute не должен вызываться")

    result = await service.list_recordings(
        _BoomSession(),  # type: ignore[arg-type]
        Actor(role="operator", org_id="o", personnel_id="p", team_id=None),
    )
    assert result == []


# Орг видит весь контур, оператор — только свою команду
@pytest.mark.asyncio
async def test_list_recordings_scope(postgres_up) -> None:
    from datetime import datetime

    from sqlalchemy import delete

    from app.core.db import _sessionmakers
    from app.modules.media.models import MediaRecording

    async with _sessionmakers["media"]() as session:
        await session.execute(delete(MediaRecording).where(MediaRecording.id.in_(["rec-a", "rec-b"])))
        session.add_all([
            MediaRecording(id="rec-a", aircraft_id="uav-1", org_id="org-sc", team_id="team-1",
                           bucket="media-recordings", s3_key="k/a.mp4", started_at=datetime(2026, 6, 26, 9),
                           duration_s=10, size_bytes=1, codec="h264"),
            MediaRecording(id="rec-b", aircraft_id="uav-2", org_id="org-sc", team_id="team-2",
                           bucket="media-recordings", s3_key="k/b.mp4", started_at=datetime(2026, 6, 26, 9),
                           duration_s=10, size_bytes=1, codec="h264"),
        ])
        await session.commit()

    async with _sessionmakers["media"]() as session:
        org_view = await service.list_recordings(session, Actor(role="org", org_id="org-sc"))
        op_view = await service.list_recordings(
            session, Actor(role="operator", org_id="org-sc", personnel_id="p", team_id="team-1")
        )

    org_ids = {r.id for r in org_view}
    op_ids = {r.id for r in op_view}
    assert {"rec-a", "rec-b"} <= org_ids
    assert op_ids == {"rec-a"}
    assert all(r.url and "a.mp4" in r.url for r in op_view)
