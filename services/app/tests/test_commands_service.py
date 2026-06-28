import json

import pytest

from app.modules.commands import service
from app.modules.commands.models import CommandLog
from app.modules.commands.schemas import CommandIn
from app.modules.commands.validation import UnknownCommand


class _FakeSession:
    def __init__(self, rows: list | None = None) -> None:
        self.added: list = []
        self.committed = False
        self._rows = rows or []

    def add(self, obj) -> None:
        self.added.append(obj)

    async def commit(self) -> None:
        self.committed = True

    async def execute(self, _stmt):
        rows = self._rows

        class _Result:
            def scalars(self_inner):
                class _Scalars:
                    def all(self_s):
                        return rows

                return _Scalars()

        return _Result()

    async def get(self, _model, command_id):
        for row in self._rows:
            if row.command_id == command_id:
                return row
        return None


class _FakePublisher:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.published: list = []

    async def publish(self, routing_key: str, body: bytes) -> None:
        if self.fail:
            raise RuntimeError("шина недоступна")
        self.published.append((routing_key, body))


# Аудит и публикация
async def test_dispatch_persists_and_publishes(monkeypatch) -> None:
    pub = _FakePublisher()
    monkeypatch.setattr(service, "publisher", pub)
    session = _FakeSession()
    ack = await service.dispatch(
        session,
        CommandIn(aircraft_id="uav-1", command="goto", params={"lat": 61.0, "lon": 69.0, "alt": 100.0, "yaw": 0.0}),
    )
    assert ack.accepted is True
    assert ack.command_id.startswith("cmd-")
    assert session.committed is True
    assert len(session.added) == 1
    row = session.added[0]
    assert isinstance(row, CommandLog)
    assert row.status == "queued"
    assert row.params == {"lat": 61.0, "lon": 69.0, "alt": 100.0, "yaw": 0.0}
    assert len(pub.published) == 1
    routing_key, body = pub.published[0]
    assert routing_key == "commands.mavlink"
    payload = json.loads(body)
    assert payload["command"] == "goto"
    assert payload["aircraft_id"] == "uav-1"
    assert payload["command_id"] == ack.command_id
    assert payload["params"] == {"lat": 61.0, "lon": 69.0, "alt": 100.0, "yaw": 0.0}


# Невалидная команда
async def test_dispatch_invalid_command(monkeypatch) -> None:
    pub = _FakePublisher()
    monkeypatch.setattr(service, "publisher", pub)
    session = _FakeSession()
    with pytest.raises(UnknownCommand):
        await service.dispatch(session, CommandIn(aircraft_id="uav-1", command="explode"))
    assert session.added == []
    assert pub.published == []


# Ошибка публикации
async def test_dispatch_publish_failure(monkeypatch) -> None:
    pub = _FakePublisher(fail=True)
    monkeypatch.setattr(service, "publisher", pub)
    session = _FakeSession()
    with pytest.raises(service.PublishError):
        await service.dispatch(session, CommandIn(aircraft_id="uav-1", command="arm"))
    assert len(session.added) == 1
    assert session.committed is True


# История команд
async def test_list_commands() -> None:
    class _Row:
        command_id = "cmd-1"
        aircraft_id = "uav-1"
        command = "arm"
        params: dict = {}
        status = "queued"
        from datetime import datetime, timezone

        created_at = datetime(2026, 6, 23, tzinfo=timezone.utc)

    session = _FakeSession(rows=[_Row()])
    out = await service.list_commands(session, aircraft_id="uav-1")
    assert len(out) == 1
    assert out[0].command_id == "cmd-1"


# Команда отсутствует
async def test_get_command_missing() -> None:
    session = _FakeSession(rows=[])
    assert await service.get_command(session, "cmd-x") is None
