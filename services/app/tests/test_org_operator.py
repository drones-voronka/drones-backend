from app.modules.org import service
from app.modules.org.deps import Actor
from app.modules.org.models import Drone, Group


class _FakeSession:
    def __init__(self, obj=None) -> None:
        self._obj = obj
        self.added: list = []
        self.committed = False

    async def get(self, _model, _id):
        return self._obj

    def add(self, obj) -> None:
        self.added.append(obj)

    async def commit(self) -> None:
        self.committed = True

    async def refresh(self, _obj, _attrs=None) -> None:
        return None


_ACTOR = Actor(role="operator", org_id="org-mchs", personnel_id="per-2", team_id="team-1")


# Закрепление дрона из своей команды
async def test_claim_team_drone() -> None:
    drone = Drone(id="orlan-10-aa11bb", org_id="org-mchs", park_id="park-1", model_code="orlan-10", team_id="team-1", operator_id=None)
    session = _FakeSession(drone)
    claimed = await service.claim_drone(session, _ACTOR, "orlan-10-aa11bb")
    assert claimed is drone
    assert drone.operator_id == "per-2"
    assert session.committed is True


# Закрепление чужого (не из своей команды) → None
async def test_claim_foreign_drone() -> None:
    drone = Drone(id="orlan-10-cc22dd", org_id="org-mchs", park_id="park-1", model_code="orlan-10", team_id="team-OTHER", operator_id=None)
    session = _FakeSession(drone)
    claimed = await service.claim_drone(session, _ACTOR, "orlan-10-cc22dd")
    assert claimed is None
    assert drone.operator_id is None


# Закрепление несуществующего → None
async def test_claim_missing_drone() -> None:
    session = _FakeSession(None)
    assert await service.claim_drone(session, _ACTOR, "нет") is None


# Создание группы привязано к оператору и его команде
async def test_create_group() -> None:
    session = _FakeSession()
    from app.modules.org.schemas import GroupIn

    group = await service.create_group(session, _ACTOR, GroupIn(name="Звено-1"))
    assert isinstance(group, Group)
    assert group.operator_id == "per-2"
    assert group.team_id == "team-1"
    assert group.id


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

    async def commit(self) -> None:
        self.committed = True

    async def refresh(self, _obj, _attrs=None) -> None:
        return None


# Команда не назначена → пустой список
async def test_list_team_drones_none_team_id() -> None:
    result = await service.list_team_drones(_FakeSession(), None)
    assert result == []


# Чужая группа отклонена
async def test_add_group_drones_foreign_group() -> None:
    group = Group(id="grp-1", operator_id="per-OTHER", team_id="team-1", name="X")
    session = _FakeGroupSession(group, [])
    result = await service.add_group_drones(session, _ACTOR, "grp-1", ["d1"])
    assert result is None


# Чужой дрон не добавлен
async def test_add_group_drones_filters_foreign_drone() -> None:
    group = Group(id="grp-1", operator_id="per-2", team_id="team-1", name="Звено-1")
    mine = Drone(id="d-mine", org_id="org-mchs", park_id="park-1", model_code="orlan-10", team_id="team-1", operator_id="per-2")
    foreign = Drone(id="d-foreign", org_id="org-mchs", park_id="park-1", model_code="orlan-10", team_id="team-1", operator_id="per-OTHER")
    session = _FakeGroupSession(group, [mine, foreign])
    result = await service.add_group_drones(session, _ACTOR, "grp-1", ["d-mine", "d-foreign"])
    assert result is group
    assert mine.group_id == "grp-1"
    assert foreign.group_id is None
