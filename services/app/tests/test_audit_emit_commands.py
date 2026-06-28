import pytest

from app.main import app
from app.modules.commands import router as commands_router
from app.modules.commands import service
from app.modules.org.deps import Actor, require_operator


class _FakePublisher:
    async def publish(self, routing_key: str, body: bytes) -> None:
        return None


class _FakeSession:
    def add(self, _obj) -> None:
        pass

    async def commit(self) -> None:
        return None


@pytest.fixture
def wire(monkeypatch):
    calls: list = []

    async def _spy(actor, action, target_type, target_id, meta=None):
        calls.append((action, target_type, target_id, meta))

    monkeypatch.setattr(service, "publisher", _FakePublisher())
    monkeypatch.setattr(commands_router.audit_service, "record", _spy)
    app.dependency_overrides[require_operator] = lambda: Actor(
        role="operator", org_id="org-mchs", personnel_id="per-2", team_id="team-1", actor_name="Опер")
    app.dependency_overrides[commands_router.get_session] = lambda: _FakeSession()
    yield calls
    app.dependency_overrides.pop(require_operator, None)
    app.dependency_overrides.pop(commands_router.get_session, None)


# Команда эмиттит command.send
async def test_command_emits(client, wire) -> None:
    resp = await client.post(
        "/commands",
        json={"aircraft_id": "uav-1", "command": "goto",
              "params": {"lat": 61.0, "lon": 69.0, "alt": 100.0, "yaw": 0.0}},
    )
    assert resp.status_code == 200
    assert len(wire) == 1
    action, target_type, target_id, meta = wire[0]
    assert action == "command.send"
    assert target_type == "aircraft"
    assert target_id == "uav-1"
    assert meta["command"] == "goto"
    assert meta["command_id"].startswith("cmd-")
