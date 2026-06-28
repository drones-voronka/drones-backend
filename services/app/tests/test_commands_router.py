import pytest

from app.main import app
from app.modules.commands import service
from app.modules.commands.router import get_session
from app.modules.org.deps import Actor, require_operator


class _FakePublisher:
    def __init__(self) -> None:
        self.published: list = []

    async def publish(self, routing_key: str, body: bytes) -> None:
        self.published.append((routing_key, body))


class _FakeSession:
    def __init__(self) -> None:
        self.added: list = []
        self.committed = False

    def add(self, obj) -> None:
        self.added.append(obj)

    async def commit(self) -> None:
        self.committed = True


@pytest.fixture
def override_session():
    session = _FakeSession()

    async def _dep():
        yield session

    app.dependency_overrides[get_session] = _dep
    app.dependency_overrides[require_operator] = lambda: Actor(
        role="operator", org_id="org-mchs", personnel_id="per-2", team_id="team-1", actor_name="Опер"
    )
    yield session
    app.dependency_overrides.pop(get_session, None)
    app.dependency_overrides.pop(require_operator, None)


# Невалидная команда → 422
async def test_post_invalid_command(client, override_session, monkeypatch) -> None:
    monkeypatch.setattr(service, "publisher", _FakePublisher())
    resp = await client.post("/commands", json={"aircraft_id": "uav-1", "command": "explode"})
    assert resp.status_code == 422
    assert override_session.added == []


# Невалидные params → 422
async def test_post_bad_params(client, override_session, monkeypatch) -> None:
    monkeypatch.setattr(service, "publisher", _FakePublisher())
    resp = await client.post("/commands", json={"aircraft_id": "uav-1", "command": "goto", "params": {"lat": 1.0}})
    assert resp.status_code == 422
    assert override_session.added == []


# Валидная команда → 200 + публикация
async def test_post_ok(client, override_session, monkeypatch) -> None:
    pub = _FakePublisher()
    monkeypatch.setattr(service, "publisher", pub)
    resp = await client.post(
        "/commands",
        json={"aircraft_id": "uav-1", "command": "goto", "params": {"lat": 61.0, "lon": 69.0, "alt": 100.0, "yaw": 0.0}},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["accepted"] is True
    assert data["command"] == "goto"
    assert data["aircraft_id"] == "uav-1"
    assert data["command_id"].startswith("cmd-")
    assert len(pub.published) == 1
    assert override_session.committed is True


# Без ключа оператора → 422 (нет заголовка)
async def test_post_requires_operator(client, monkeypatch) -> None:
    monkeypatch.setattr(service, "publisher", _FakePublisher())
    resp = await client.post(
        "/commands",
        json={"aircraft_id": "uav-1", "command": "goto",
              "params": {"lat": 61.0, "lon": 69.0, "alt": 100.0, "yaw": 0.0}},
    )
    assert resp.status_code == 422
