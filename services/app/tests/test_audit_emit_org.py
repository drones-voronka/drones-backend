import pytest

from app.main import app
from app.modules.org import router as org_router
from app.modules.org.deps import Actor, require_captain, require_operator
from app.modules.org.models import Drone, Group, Park, ParkItem


class _FakeSession:
    def __init__(self, obj=None) -> None:
        self._obj = obj
        self.committed = False

    async def get(self, _model, _id):
        return self._obj

    def add(self, _obj) -> None:
        pass

    async def commit(self) -> None:
        self.committed = True

    async def refresh(self, _obj, _attrs=None) -> None:
        return None


class _FakeGroupSession:
    def __init__(self, group, drones) -> None:
        self._group = group
        self._drones = drones
        self.committed = False

    async def get(self, _model, _id):
        return self._group

    async def execute(self, _stmt):
        class _Result:
            def __init__(self, items) -> None:
                self._items = items

            def scalars(self):
                return self

            def all(self):
                return self._items

        return _Result(self._drones)

    def add(self, _obj) -> None:
        pass

    async def commit(self) -> None:
        self.committed = True

    async def refresh(self, _obj, _attrs=None) -> None:
        return None


@pytest.fixture
def spy_record(monkeypatch):
    calls: list = []

    async def _spy(actor, action, target_type, target_id, meta=None):
        calls.append((action, target_type, target_id, meta))

    monkeypatch.setattr(org_router.audit_service, "record", _spy)
    return calls


# Захват дрона эмиттит drone.claim
async def test_claim_emits(client, spy_record) -> None:
    drone = Drone(id="orlan-10-aa11bb", org_id="org-mchs", park_id="park-1",
                  model_code="orlan-10", team_id="team-1", operator_id=None, status="idle")
    app.dependency_overrides[require_operator] = lambda: Actor(
        role="operator", org_id="org-mchs", personnel_id="per-2", team_id="team-1", actor_name="Опер")
    app.dependency_overrides[org_router.get_session] = lambda: _FakeSession(drone)
    try:
        resp = await client.post("/org/drones/orlan-10-aa11bb/claim")
    finally:
        app.dependency_overrides.pop(require_operator, None)
        app.dependency_overrides.pop(org_router.get_session, None)
    assert resp.status_code == 200
    assert spy_record == [("drone.claim", "drone", "orlan-10-aa11bb", None)]


# Создание группы эмиттит group.create
async def test_create_group_emits(client, spy_record) -> None:
    actor = Actor(role="operator", org_id="org-mchs", personnel_id="per-2",
                  team_id="team-1", actor_name="Опер")
    app.dependency_overrides[require_operator] = lambda: actor
    app.dependency_overrides[org_router.get_session] = lambda: _FakeSession()
    try:
        resp = await client.post("/org/groups", json={"name": "Звено-1"})
    finally:
        app.dependency_overrides.pop(require_operator, None)
        app.dependency_overrides.pop(org_router.get_session, None)
    assert resp.status_code == 200
    assert len(spy_record) == 1
    action, target_type, target_id, meta = spy_record[0]
    assert action == "group.create"
    assert target_type == "group"
    assert target_id.startswith("grp-")
    assert meta == {"name": "Звено-1"}


# Добавление дронов в группу эмиттит group.add_drones
async def test_add_group_drones_emits(client, spy_record) -> None:
    actor = Actor(role="operator", org_id="org-mchs", personnel_id="per-2", team_id="team-1")
    group = Group(id="grp-1", operator_id="per-2", team_id="team-1", name="X")
    group.drones = []
    session = _FakeGroupSession(group, [])
    app.dependency_overrides[require_operator] = lambda: actor
    app.dependency_overrides[org_router.get_session] = lambda: session
    try:
        resp = await client.post("/org/groups/grp-1/drones", json={"drone_ids": ["d-1"]})
    finally:
        app.dependency_overrides.pop(require_operator, None)
        app.dependency_overrides.pop(org_router.get_session, None)
    assert resp.status_code == 200
    assert spy_record == [("group.add_drones", "group", "grp-1", {"drone_ids": ["d-1"]})]


# Чужая группа — 404, эмиссии нет
async def test_add_group_drones_foreign_no_emit(client, spy_record) -> None:
    actor = Actor(role="operator", org_id="org-mchs", personnel_id="per-2", team_id="team-1")
    group = Group(id="grp-1", operator_id="per-OTHER", team_id="team-1", name="X")
    session = _FakeGroupSession(group, [])
    app.dependency_overrides[require_operator] = lambda: actor
    app.dependency_overrides[org_router.get_session] = lambda: session
    try:
        resp = await client.post("/org/groups/grp-1/drones", json={"drone_ids": ["d-1"]})
    finally:
        app.dependency_overrides.pop(require_operator, None)
        app.dependency_overrides.pop(org_router.get_session, None)
    assert resp.status_code == 404
    assert spy_record == []


# Забор дронов эмиттит team.draw_drones
async def test_draw_drones_emits(client, spy_record) -> None:
    actor = Actor(role="captain", org_id="org-mchs", personnel_id="per-cap", team_id="team-1")
    park = Park(id="park-1", org_id="org-mchs", name="P", available=True)
    park.items = [
        ParkItem(id="pit-1", park_id="park-1", model_code="orlan-10", quantity=10, available_qty=10)
    ]
    app.dependency_overrides[require_captain] = lambda: actor
    app.dependency_overrides[org_router.get_session] = lambda: _FakeSession(park)
    try:
        resp = await client.post(
            "/org/teams/me/drones",
            json={"park_id": "park-1", "model_code": "orlan-10", "count": 2},
        )
    finally:
        app.dependency_overrides.pop(require_captain, None)
        app.dependency_overrides.pop(org_router.get_session, None)
    assert resp.status_code == 200
    assert spy_record == [
        ("team.draw_drones", "team", "team-1", {"model_code": "orlan-10", "count": 2})
    ]


# Недоступный парк — 404, эмиссии нет
async def test_draw_drones_unavailable_no_emit(client, spy_record) -> None:
    actor = Actor(role="captain", org_id="org-mchs", personnel_id="per-cap", team_id="team-1")
    park = Park(id="park-1", org_id="org-mchs", name="P", available=False)
    park.items = []
    app.dependency_overrides[require_captain] = lambda: actor
    app.dependency_overrides[org_router.get_session] = lambda: _FakeSession(park)
    try:
        resp = await client.post(
            "/org/teams/me/drones",
            json={"park_id": "park-1", "model_code": "orlan-10", "count": 2},
        )
    finally:
        app.dependency_overrides.pop(require_captain, None)
        app.dependency_overrides.pop(org_router.get_session, None)
    assert resp.status_code == 404
    assert spy_record == []
