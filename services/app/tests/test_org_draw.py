import pytest

from app.modules.org import service
from app.modules.org.deps import Actor
from app.modules.org.models import Drone, Park, ParkItem
from app.modules.org.schemas import DrawIn


class _FakeSession:
    def __init__(self, park: Park | None) -> None:
        self._park = park
        self.added: list = []
        self.committed = False

    async def get(self, _model, _id) -> Park | None:
        return self._park

    def add(self, obj) -> None:
        self.added.append(obj)

    async def commit(self) -> None:
        self.committed = True


def _park(available: bool, avail_qty: int) -> Park:
    park = Park(id="park-1", org_id="org-mchs", name="Север", available=available)
    park.items = [ParkItem(id="pit-1", park_id="park-1", model_code="orlan-10", quantity=50, available_qty=avail_qty)]
    return park


_ACTOR = Actor(role="captain", org_id="org-mchs", personnel_id="per-1", team_id="team-1")
_ACTOR_NO_TEAM = Actor(role="captain", org_id="org-mchs", personnel_id="per-1", team_id=None)


# Забор из недоступного парка → отказ
async def test_draw_unavailable_park() -> None:
    session = _FakeSession(_park(available=False, avail_qty=50))
    with pytest.raises(service.ParkUnavailable):
        await service.draw_drones(session, _ACTOR, DrawIn(park_id="park-1", model_code="orlan-10", count=5))


# Нехватка остатка → отказ
async def test_draw_insufficient_stock() -> None:
    session = _FakeSession(_park(available=True, avail_qty=3))
    with pytest.raises(service.InsufficientStock):
        await service.draw_drones(session, _ACTOR, DrawIn(park_id="park-1", model_code="orlan-10", count=5))


# Капитан без команды → отказ
async def test_draw_no_team() -> None:
    session = _FakeSession(_park(available=True, avail_qty=50))
    with pytest.raises(service.ParkUnavailable):
        await service.draw_drones(session, _ACTOR_NO_TEAM, DrawIn(park_id="park-1", model_code="orlan-10", count=1))


# Успешный забор материализует N дронов и уменьшает остаток
async def test_draw_materializes() -> None:
    park = _park(available=True, avail_qty=50)
    session = _FakeSession(park)
    drones = await service.draw_drones(
        session, _ACTOR, DrawIn(park_id="park-1", model_code="orlan-10", count=5)
    )
    assert len(drones) == 5
    assert all(isinstance(d, Drone) for d in drones)
    assert all(d.team_id == "team-1" and d.operator_id is None for d in drones)
    assert park.items[0].available_qty == 45
    assert session.committed is True
