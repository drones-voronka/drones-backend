import pytest

from app.modules.media import service
from app.modules.media.schemas import StreamStateIn
from app.modules.org.deps import Actor

_ACTOR = Actor(role="operator", org_id="org-mchs", personnel_id="per-1", team_id="team-1", actor_name="Опер")
_ACTOR_T2 = Actor(role="operator", org_id="org-mchs", personnel_id="per-2", team_id="team-2", actor_name="Опер2")


# Регистрация активного потока
async def _seed_stream(aircraft_id: str, org_id: str, team_id: str | None) -> None:
    async with _session_factory() as session:
        await service.set_stream_state(
            session,
            StreamStateIn(aircraft_id=aircraft_id, path=f"live/{aircraft_id}", org_id=org_id, team_id=team_id, state="active"),
        )


# Борт оффлайн — снапшота нет
@pytest.mark.asyncio
async def test_take_snapshot_offline(monkeypatch, postgres_up) -> None:
    await _seed_stream("uav-off", "org-mchs", "team-1")

    async def _none(_aircraft):
        return None

    monkeypatch.setattr(service.mediamtx, "snapshot_jpeg", _none)
    async with _session_factory() as session:
        result = await service.take_snapshot(session, _ACTOR, "uav-off")
    assert result is None


# Снапшот сохраняется и отдаёт ссылку
@pytest.mark.asyncio
async def test_take_snapshot_ok(monkeypatch, postgres_up) -> None:
    await _seed_stream("uav-1", "org-mchs", "team-1")

    async def _jpeg(_aircraft):
        return b"\xff\xd8\xff\xe0jpegbytes"

    async def _put(_bucket, _key, _data, _ct):
        return None

    monkeypatch.setattr(service.mediamtx, "snapshot_jpeg", _jpeg)
    monkeypatch.setattr(service, "put_bytes", _put)
    async with _session_factory() as session:
        out = await service.take_snapshot(session, _ACTOR, "uav-1")
    assert out is not None and out.aircraft_id == "uav-1" and out.url


# Чужой скоуп — None без обращения к mediamtx
@pytest.mark.asyncio
async def test_take_snapshot_foreign_scope(monkeypatch, postgres_up) -> None:
    await _seed_stream("uav-t1", "org-mchs", "team-1")
    called = False

    async def _jpeg(_aircraft):
        nonlocal called
        called = True
        return b"\xff\xd8\xff\xe0jpegbytes"

    monkeypatch.setattr(service.mediamtx, "snapshot_jpeg", _jpeg)
    async with _session_factory() as session:
        result = await service.take_snapshot(session, _ACTOR_T2, "uav-t1")
    assert result is None
    assert called is False


# Нормализация aircraft_id потока
@pytest.mark.asyncio
async def test_set_stream_state_normalizes_path(postgres_up) -> None:
    async with _session_factory() as session:
        await service.set_stream_state(
            session,
            StreamStateIn(aircraft_id="live/uav-st", path="live/uav-st", org_id="org-mchs", team_id="team-1", state="active"),
        )

    async with _session_factory() as session:
        urls = await service.live_urls(session, _ACTOR, "uav-st")
    assert urls is not None and urls.aircraft_id == "uav-st"


# Сессия media для теста
def _session_factory():
    from app.core.db import _sessionmakers

    return _sessionmakers["media"]()
